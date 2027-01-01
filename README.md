# ATVLoadly Hass.io Add-ons

Home Assistant add-on repository for running
[bitxeno/atvloadly](https://github.com/bitxeno/atvloadly) on Home Assistant
OS / Home Assistant Supervised.

## Included add-on

- `atvloadly`: Apple TV sideload service with Home Assistant sidebar support
  and LAN access

## Highlights

- Uses the prebuilt upstream release binary `v0.10.1` for `linux/amd64`
- Bundles PlumeSign `v2.7.1-patch.27`, matching the upstream release
- Runs on `host_network` so Bonjour / mDNS discovery can work properly
- Exposes ATVLoadly on the LAN, default port `5533`
- Keeps Home Assistant sidebar access through Ingress
- Rewrites code-split asset URLs so the SPA also works behind Ingress
- Automatically restarts the service after an unexpected process exit

## Add repository to Home Assistant

Use this GitHub repository URL in `Settings -> Add-ons -> Add-on Store ->
Repositories`:

```text
https://github.com/Shuangbing/atvloadly-hassio-addons
```

Then install the `ATVLoadly` add-on from the store.

## Upstream

- Upstream project: [bitxeno/atvloadly](https://github.com/bitxeno/atvloadly)
- Upstream release used by this add-on:
  [v0.10.1](https://github.com/bitxeno/atvloadly/releases/tag/v0.10.1)

## Upgrade notes

- This release targets tvOS 17.4+.
- Back up the add-on data before upgrading from `0.4.10-ha4`.
- Upstream now requires a remote anisette server. Configure it in the ATVLoadly
  settings; installation and refresh may fail temporarily when that server is
  unstable.
- See the [add-on changelog](atvloadly/CHANGELOG.md) for packaged dependency changes.

## Automatic upstream updates

The `Update ATVLoadly` GitHub Actions workflow checks the latest upstream stable
release every day at **00:00 Asia/Tokyo** (`0 15 * * *` in UTC). It can also be
started manually from the repository's Actions tab.

When a newer version is available, it verifies both Linux amd64 release archives
against their published SHA-256 checksums, follows the PlumeSign version in that
ATVLoadly release's Dockerfile, and updates the add-on version (`<version>-ha1`),
checksums, READMEs, and changelog. The bot commits and pushes directly to the default
branch using the built-in `GITHUB_TOKEN` with `contents: write`; no extra secret is
required. It does **not** create a GitHub Release or a Git tag.

Equal/older versions produce no commit. Drafts, prereleases, missing assets,
checksum failures, and unrecognized upstream dependency layouts do not modify
the add-on. An error fails the workflow instead of pushing a partial update.
Branch rules must permit the bot's direct push; the workflow never force-pushes.

[GitHub may delay scheduled runs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).
In a public repository, GitHub also disables scheduled workflows after 60 days
without repository activity; re-enable the workflow in Actions if that happens.

To test the updater locally without changing files:

```sh
python3 -m unittest discover -s tests -v
python3 scripts/update_atvloadly.py --dry-run
```
