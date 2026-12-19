#!/usr/bin/env python3
"""Follow upstream stable releases; only the workflow commits and pushes files."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request


ATV_REPO = "bitxeno/atvloadly"
PLUME_REPO = "bitxeno/PlumeImpactor"


def stable_version(tag):
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise ValueError(f"Expected a stable vMAJOR.MINOR.PATCH tag, got {tag!r}")
    return tuple(map(int, tag[1:].split(".")))


def open_url(url, api=False):
    headers = {"User-Agent": "atvloadly-hassio-updater"}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    for attempt in range(3):
        try:
            return urllib.request.urlopen(request, timeout=120)
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except urllib.error.URLError:
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def github_json(path):
    with open_url(f"https://api.github.com/repos/{path}", api=True) as response:
        return json.load(response)


def get_env(text, name):
    matches = re.findall(rf"^ENV {re.escape(name)}=(\S+)$", text, re.MULTILINE)
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one ENV {name}")
    return matches[0]


def replace_one(text, pattern, value):
    updated, count = re.subn(pattern, lambda match: value, text, flags=re.MULTILINE)
    if count != 1:
        raise ValueError(f"Expected exactly one match for {pattern!r}, found {count}")
    return updated


def set_env(text, name, value):
    return replace_one(text, rf"^ENV {re.escape(name)}=\S+$", f"ENV {name}={value}")


def upstream_plumesign(tag):
    ref = urllib.parse.quote(tag, safe="")
    content = github_json(f"{ATV_REPO}/contents/Dockerfile?ref={ref}")
    if content.get("encoding") != "base64":
        raise ValueError("Unexpected upstream Dockerfile encoding")
    dockerfile = base64.b64decode(content["content"]).decode()
    versions = set(re.findall(
        r"https://github\.com/bitxeno/PlumeImpactor/releases/download/"
        r"(v\d+\.\d+\.\d+(?:[-.][A-Za-z0-9]+)*)/plumesign-linux-",
        dockerfile,
    ))
    if len(versions) != 1:
        raise ValueError("Could not determine the upstream PlumeSign version")
    return versions.pop()


def verify_asset(release, repository, name):
    assets = [asset for asset in release["assets"] if asset["name"] == name]
    if len(assets) != 1:
        raise ValueError(f"Missing or ambiguous release asset: {name}")
    asset = assets[0]
    digest = asset.get("digest") or ""
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError(f"Missing published SHA-256 for {name}")
    url = (
        f"https://github.com/{repository}/releases/download/"
        f"{release['tag_name']}/{name}"
    )
    if asset["browser_download_url"] != url:
        raise ValueError(f"Unexpected download URL for {name}")
    # Never send the GitHub API token to release downloads or their redirects.
    with tempfile.TemporaryDirectory(prefix="atvloadly-update-") as directory:
        archive_path = Path(directory) / name
        checksum = hashlib.sha256()
        with open_url(url) as response, archive_path.open("wb") as destination:
            while chunk := response.read(1024 * 1024):
                destination.write(chunk)
                checksum.update(chunk)
        if checksum.hexdigest() != digest.removeprefix("sha256:"):
            raise ValueError(f"SHA-256 mismatch for {name}")
        with tarfile.open(archive_path, "r:gz") as archive:
            binary = name.removesuffix(".tar.gz")
            members = [
                member for member in archive.getmembers()
                if Path(member.name).name == binary
            ]
            if len(members) != 1 or not members[0].isfile():
                raise ValueError(f"Missing or ambiguous binary in {name}")
            with archive.extractfile(members[0]) as source:
                header = source.read(64)
            if (len(header) < 64 or header[:6] != b"\x7fELF\x02\x01"
                    or struct.unpack_from("<H", header, 18)[0] != 62):
                raise ValueError(f"Expected a Linux x86-64 ELF binary in {name}")
    print(f"Verified {name}: {digest}")
    return checksum.hexdigest()


def update(root, dry_run=False):
    docker_path = root / "atvloadly/Dockerfile"
    dockerfile = docker_path.read_text()
    current = get_env(dockerfile, "ATVLOADLY_VERSION")
    release = github_json(f"{ATV_REPO}/releases/latest")
    if release.get("draft") or release.get("prerelease"):
        raise ValueError("Expected a published stable release, not a draft or prerelease")
    tag = release["tag_name"]
    if stable_version(tag) <= stable_version(current):
        print(f"No update: packaged {current}, upstream {tag}")
        return None

    plume_current = get_env(dockerfile, "PLUMESIGN_VERSION")
    plume_tag = upstream_plumesign(tag)
    plume_release = github_json(f"{PLUME_REPO}/releases/tags/{plume_tag}")
    if plume_release["tag_name"] != plume_tag or plume_release.get("draft"):
        raise ValueError("Unexpected PlumeSign release")
    # Finish all network and integrity checks before changing any tracked file.
    atv_sha = verify_asset(release, ATV_REPO, "atvloadly-linux-amd64.tar.gz")
    plume_sha = verify_asset(plume_release, PLUME_REPO, "plumesign-linux-x86_64.tar.gz")
    for name, value in {
        "ATVLOADLY_VERSION": tag,
        "ATVLOADLY_SHA256": atv_sha,
        "PLUMESIGN_VERSION": plume_tag,
        "PLUMESIGN_SHA256": plume_sha,
    }.items():
        dockerfile = set_env(dockerfile, name, value)

    addon_version = f"{tag[1:]}-ha1"
    config_path = root / "atvloadly/config.yaml"
    config = replace_one(config_path.read_text(), r"^version: .+$", f"version: {addon_version}")
    changes = {docker_path: dockerfile, config_path: config}
    for relative in ("README.md", "atvloadly/README.md"):
        path = root / relative
        text = path.read_text()
        if f"`{current}`" not in text or f"`{plume_current}`" not in text:
            raise ValueError(f"Version documentation is out of sync in {relative}")
        changes[path] = (text.replace(f"`{current}`", f"`{tag}`")
                        .replace(f"[{current}]", f"[{tag}]")
                        .replace(f"/releases/tag/{current}", f"/releases/tag/{tag}")
                        .replace(f"`{plume_current}`", f"`{plume_tag}`"))

    changelog_path = root / "atvloadly/CHANGELOG.md"
    changelog = changelog_path.read_text()
    if not changelog.startswith("# Changelog\n"):
        raise ValueError("Unexpected changelog format")
    if re.search(rf"^## {re.escape(addon_version)}$", changelog, re.MULTILINE):
        raise ValueError(f"Changelog already contains {addon_version}")
    entry = (
        f"## {addon_version}\n\n"
        f"- Update ATVLoadly from {current} to {tag}.\n"
        f"- Bundle PlumeSign `{plume_tag}`, matching the upstream Dockerfile.\n"
        "- Verify both Linux amd64 release archives against published SHA-256 checksums.\n"
        f"- Upstream release notes: https://github.com/{ATV_REPO}/releases/tag/{tag}\n"
    )
    changes[changelog_path] = "# Changelog\n\n" + entry + "\n" + changelog.partition("\n")[2].lstrip("\n")
    for path, text in changes.items():
        if not dry_run:
            path.write_text(text)
        print(f"{'Would update' if dry_run else 'Updated'} {path.relative_to(root)}")
    print(f"ATVLoadly {current} -> {tag}; add-on {addon_version}; PlumeSign {plume_tag}")
    return tag


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--dry-run", action="store_true", help="Verify and preview without editing files")
    args = parser.parse_args()
    tag = update(args.root.resolve(), dry_run=args.dry_run)
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a") as destination:
            destination.write(f"changed={str(bool(tag) and not args.dry_run).lower()}\n")
            if tag:
                destination.write(f"version={tag}\n")


if __name__ == "__main__":
    main()
