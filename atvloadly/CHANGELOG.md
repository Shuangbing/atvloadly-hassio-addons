# Changelog

## 0.10.1-ha1

- Update ATVLoadly from v0.10.0 to v0.10.1.
- Bundle PlumeSign `v2.7.1-patch.27`, matching the upstream Dockerfile.
- Verify both Linux amd64 release archives against published SHA-256 checksums.
- Upstream release notes: https://github.com/bitxeno/atvloadly/releases/tag/v0.10.1

## 0.10.0-ha1

- Update ATVLoadly from v0.9.6 to v0.10.0.
- Bundle PlumeSign `v2.7.1-patch.26`, matching the upstream Dockerfile.
- Verify both Linux amd64 release archives against published SHA-256 checksums.
- Upstream release notes: https://github.com/bitxeno/atvloadly/releases/tag/v0.10.0

## 0.9.6-ha1

- Update ATVLoadly from v0.9.5 to v0.9.6.
- Bundle PlumeSign `v2.7.1-patch.24`, matching the upstream Dockerfile.
- Verify both Linux amd64 release archives against published SHA-256 checksums.
- Upstream release notes: https://github.com/bitxeno/atvloadly/releases/tag/v0.9.6

## 0.9.5-ha1

- Update ATVLoadly from v0.9.3 to v0.9.5.
- Bundle PlumeSign `v2.7.1-patch.23`, matching the upstream Dockerfile.
- Verify both Linux amd64 release archives against published SHA-256 checksums.
- Upstream release notes: https://github.com/bitxeno/atvloadly/releases/tag/v0.9.5

## 0.9.3-ha1

- Update ATVLoadly from v0.9.2 to v0.9.3.
- Bundle PlumeSign `v2.7.1-patch.20`, matching the upstream Dockerfile.
- Verify both Linux amd64 release archives against published SHA-256 checksums.
- Upstream release notes: https://github.com/bitxeno/atvloadly/releases/tag/v0.9.3

## 0.9.2-ha1

- Update ATVLoadly from v0.7.4 to v0.9.2.
- Bundle PlumeSign `v2.7.1-patch.19`, matching the upstream Dockerfile.
- Verify both Linux amd64 release archives against published SHA-256 checksums.
- Upstream release notes: https://github.com/bitxeno/atvloadly/releases/tag/v0.9.2

## 0.7.4-ha1

- Update ATVLoadly from v0.4.10 to v0.7.4 (tvOS 17.4+).
- Update PlumeSign from v2.2.3-patch.5 to v2.7.1-patch.4, matching upstream
  and fixing the Apple account login `-80046` error.
- Verify the ATVLoadly and PlumeSign release archives with pinned SHA-256 checksums.
- Retain the existing Home Assistant Ingress integration, LAN port configuration,
  persistent `/data` directory, and automatic process restart behavior.

### Upgrade notes

- Back up the add-on data before upgrading.
- ATVLoadly now requires a remote anisette server. Configure it in the ATVLoadly
  settings. Installation and refresh may fail temporarily when that server is
  unstable.
- Upstream release notes: https://github.com/bitxeno/atvloadly/releases/tag/v0.7.4
