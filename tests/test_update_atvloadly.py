import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("updater", ROOT / "scripts/update_atvloadly.py")
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "atvloadly").mkdir()
        (self.root / "atvloadly/Dockerfile").write_text(
            "ENV ATVLOADLY_VERSION=v0.7.4\nENV ATVLOADLY_SHA256=old-atv\n"
            "ENV PLUMESIGN_VERSION=v2.7.1-patch.4\nENV PLUMESIGN_SHA256=old-plume\n"
        )
        (self.root / "atvloadly/config.yaml").write_text("version: 0.7.4-ha3\narch:\n  - amd64\n")
        for name in ("README.md", "atvloadly/README.md"):
            (self.root / name).write_text(
                "Uses `v0.7.4` and `v2.7.1-patch.4`.\n"
                "[v0.7.4](https://github.com/bitxeno/atvloadly/releases/tag/v0.7.4)\n"
            )
        (self.root / "atvloadly/CHANGELOG.md").write_text("# Changelog\n\n## 0.7.4-ha3\n\n- Old entry.\n")
        self.latest = {"tag_name": "v0.9.2", "draft": False, "prerelease": False}
        self.api = patch.object(updater, "github_json", side_effect=self.api_response).start()
        self.addCleanup(patch.stopall)
        self.verify = patch.object(updater, "verify_asset", return_value="a" * 64).start()

    def api_response(self, path):
        if path.endswith("/releases/latest"):
            return self.latest
        if "/contents/Dockerfile?ref=" in path:
            docker = (
                "wget https://github.com/bitxeno/PlumeImpactor/releases/download/"
                "v2.7.1-patch.19/plumesign-linux-${PKG_ARCH}.tar.gz"
            )
            return {"encoding": "base64", "content": base64.b64encode(docker.encode()).decode()}
        if path.endswith("/releases/tags/v2.7.1-patch.19"):
            return {"tag_name": "v2.7.1-patch.19", "draft": False}
        raise AssertionError(path)

    def snapshot(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_update_changes_all_five_files(self):
        before = self.snapshot()
        self.assertEqual(updater.update(self.root), "v0.9.2")
        after = self.snapshot()
        self.assertEqual(len([p for p in before if before[p] != after[p]]), 5)
        self.assertIn("ENV ATVLOADLY_VERSION=v0.9.2", after["atvloadly/Dockerfile"].decode())
        self.assertIn("ENV PLUMESIGN_VERSION=v2.7.1-patch.19", after["atvloadly/Dockerfile"].decode())
        self.assertIn("ENV ATVLOADLY_SHA256=" + "a" * 64, after["atvloadly/Dockerfile"].decode())
        self.assertIn("version: 0.9.2-ha1", after["atvloadly/config.yaml"].decode())
        self.assertIn("arch:\n  - amd64", after["atvloadly/config.yaml"].decode())
        for name in ("README.md", "atvloadly/README.md"):
            self.assertNotIn("v0.7.4", after[name].decode())
            self.assertIn("`v0.9.2`", after[name].decode())
            self.assertIn("`v2.7.1-patch.19`", after[name].decode())
        log = after["atvloadly/CHANGELOG.md"].decode()
        self.assertTrue(log.startswith("# Changelog\n\n## 0.9.2-ha1\n"))
        self.assertTrue(log.endswith("## 0.7.4-ha3\n\n- Old entry.\n"))

    def test_same_version_is_a_no_op_and_preserves_ha_revision(self):
        self.latest["tag_name"] = "v0.7.4"
        before = self.snapshot()
        self.assertIsNone(updater.update(self.root))
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.api.call_count, 1)
        self.verify.assert_not_called()

    def test_never_downgrades(self):
        self.latest["tag_name"] = "v0.6.10"
        before = self.snapshot()
        self.assertIsNone(updater.update(self.root))
        self.assertEqual(self.snapshot(), before)

    def test_numeric_not_lexicographic_comparison(self):
        self.latest["tag_name"] = "v0.10.0"
        self.assertEqual(updater.update(self.root), "v0.10.0")

    def test_prerelease_and_draft_are_rejected(self):
        for key in ("prerelease", "draft"):
            with self.subTest(key=key):
                self.latest = {"tag_name": "v0.9.2", key: True}
                before = self.snapshot()
                with self.assertRaises(ValueError):
                    updater.update(self.root)
                self.assertEqual(self.snapshot(), before)

    def test_invalid_tags_are_rejected(self):
        for tag in ("v0.9.2-rc1", "v0.9.2\nchanged=true", "0.9.2", "v0.9"):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                updater.stable_version(tag)

    def test_dry_run_never_writes(self):
        before = self.snapshot()
        self.assertEqual(updater.update(self.root, dry_run=True), "v0.9.2")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.verify.call_count, 2)

    def test_failed_verification_never_writes(self):
        self.verify.side_effect = ["a" * 64, ValueError("bad checksum")]
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "bad checksum"):
            updater.update(self.root)
        self.assertEqual(self.snapshot(), before)

    def test_unknown_dependency_layout_never_writes(self):
        self.api.side_effect = [self.latest, {"encoding": "base64", "content": ""}]
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "PlumeSign version"):
            updater.update(self.root)
        self.assertEqual(self.snapshot(), before)

    def test_duplicate_env_never_writes(self):
        path = self.root / "atvloadly/Dockerfile"
        path.write_text(path.read_text() + "ENV ATVLOADLY_VERSION=v0.7.4\n")
        before = self.snapshot()
        with self.assertRaises(ValueError):
            updater.update(self.root)
        self.assertEqual(self.snapshot(), before)

    def test_repeat_run_is_idempotent(self):
        updater.update(self.root)
        before = self.snapshot()
        self.assertIsNone(updater.update(self.root))
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.verify.call_count, 2)


class AssetTests(unittest.TestCase):
    def setUp(self):
        self.name = "atvloadly-linux-amd64.tar.gz"
        header = bytearray(64)
        header[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<H", header, 18, 62)
        self.header = bytes(header)

    def make_release(self, data):
        return {"tag_name": "v0.9.2", "assets": [{
            "name": self.name,
            "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
            "browser_download_url": f"https://github.com/bitxeno/atvloadly/releases/download/v0.9.2/{self.name}",
        }]}

    def make_archive(self, name=None, data=None, symlink=False):
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode="w:gz") as archive:
            info = tarfile.TarInfo(name or self.name.removesuffix(".tar.gz"))
            body = self.header if data is None else data
            info.size = len(body)
            info.mode = 0o644  # PlumeSign packages need not have the executable bit.
            if symlink:
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
            archive.addfile(info, io.BytesIO(body))
        return output.getvalue()

    def test_verifies_checksum_and_elf_without_extracting(self):
        data = self.make_archive()
        with patch.object(updater, "open_url", return_value=io.BytesIO(data)) as request:
            digest = updater.verify_asset(self.make_release(data), updater.ATV_REPO, self.name)
        self.assertEqual(digest, hashlib.sha256(data).hexdigest())
        self.assertNotIn("api", request.call_args.kwargs)

    def test_bad_checksum_rejected(self):
        data = self.make_archive()
        release = self.make_release(data)
        release["assets"][0]["digest"] = "sha256:" + "0" * 64
        with patch.object(updater, "open_url", return_value=io.BytesIO(data)):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                updater.verify_asset(release, updater.ATV_REPO, self.name)

    def test_missing_digest_asset_or_unexpected_url_rejected(self):
        for kind in ("digest", "asset", "url"):
            with self.subTest(kind=kind), patch.object(updater, "open_url") as request:
                release = self.make_release(b"")
                if kind == "digest":
                    release["assets"][0]["digest"] = None
                elif kind == "asset":
                    release["assets"] = []
                else:
                    release["assets"][0]["browser_download_url"] = "https://example.com/binary"
                with self.assertRaises(ValueError):
                    updater.verify_asset(release, updater.ATV_REPO, self.name)
                request.assert_not_called()

    def test_wrong_binary_or_architecture_or_symlink_rejected(self):
        for data in (self.make_archive(name="wrong"), self.make_archive(data=b"not ELF"),
                     self.make_archive(symlink=True)):
            with self.subTest(data=data[:10]), patch.object(updater, "open_url", return_value=io.BytesIO(data)):
                with self.assertRaises(ValueError):
                    updater.verify_asset(self.make_release(data), updater.ATV_REPO, self.name)


if __name__ == "__main__":
    unittest.main()
