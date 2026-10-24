# ATVLoadly Hass.io Add-ons

Home Assistant add-on repository for running
[bitxeno/atvloadly](https://github.com/bitxeno/atvloadly) on Home Assistant
OS / Home Assistant Supervised.

## Included add-on

- `atvloadly`: Apple TV sideload service with Home Assistant sidebar support
  and LAN access

## Highlights

- Uses the prebuilt upstream release binary `v0.7.4` for `linux/amd64`
- Bundles PlumeSign `v2.7.1-patch.4`, matching the upstream release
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
  [v0.7.4](https://github.com/bitxeno/atvloadly/releases/tag/v0.7.4)

## Upgrade notes

- This release targets tvOS 17.4+.
- Back up the add-on data before upgrading from `0.4.10-ha4`.
- Upstream now requires a remote anisette server. Configure it in the ATVLoadly
  settings; installation and refresh may fail temporarily when that server is
  unstable.
- See the [add-on changelog](atvloadly/CHANGELOG.md) for packaged dependency changes.
