<!-- markdownlint-disable MD013 MD033 -->

# JellySin Release Helper

Package Jellyfin 12 plugins locally with Python, then use GitHub Actions to prepare releases and verify the files before publication.

[![Release](https://img.shields.io/static/v1?label=release&message=v1.7.3&style=for-the-badge&color=3b82f6&labelColor=111a35)](https://github.com/jellysin/release-helper/releases) <!-- x-release-please-version -->
[![CI](https://github.com/jellysin/release-helper/actions/workflows/ci.yml/badge.svg?branch=main&event=push)](https://github.com/jellysin/release-helper/actions/workflows/ci.yml)
[![CodeQL](https://github.com/jellysin/release-helper/actions/workflows/codeql.yml/badge.svg?branch=main&event=push)](https://github.com/jellysin/release-helper/actions/workflows/codeql.yml)

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/readme-phone.png">
  <img src="docs/assets/readme.png" width="100%" alt="release-helper — packed, signed, released. A parcel tied with green ribbon on a workbench.">
</picture>

[Read the guide](https://jellysin.github.io/release-helper/) · [GitHub Actions](https://jellysin.github.io/release-helper/actions/) · [Release checks](https://jellysin.github.io/release-helper/releases/)

## Try it locally

Use Git and the [pinned Python version](.python-version). From a fresh clone,
package the [sample plugin](tests/data/plugin) used in CI. This runs offline
with the Python standard library and needs no GitHub credentials.

```sh
python3 tools.py package \
  --publish-directory tests/data/plugin/publish \
  --metadata-path tests/data/plugin/plugin.json \
  --version-path tests/data/plugin/version.txt \
  --output-directory dist/sample
```

Look in `dist/sample/` for the ZIP, `release.json`, `checksums.txt` and
`sbom.spdx.json`. The plugin archive contains the plugin files. The helper
runs only during the build and release process.

## Package your plugin

1. Describe the plugin and its oldest supported Jellyfin version in
   [`plugin.json`](docs/packaging.md#plugin-descriptor).
2. Build the plugin, [record its production dependencies](docs/packaging.md#dependency-inventory),
   and run `tools.py package` from your plugin checkout (see [Get started](docs/get-started.md)).
3. [Check server compatibility](docs/releases.md#server-check) before publishing.

## GitHub Actions

The [reusable workflow](.github/workflows/release-please.yml) opens a release
pull request. Merging that PR updates version files and the changelog.
Publishing is a separate step.

For a caller that uses a GitHub App, put this job under `jobs.release`.
Review the [token options and permissions](docs/actions.md#reusable-workflow)
before granting write access.

```yaml
    permissions:
      contents: write
      issues: write
      pull-requests: write
      actions: write
    uses: jellysin/release-helper/.github/workflows/release-please.yml@fdc3bacd4a87749466c1af6d25a08fdefb4c500f # v1.7.2
    secrets:
      RELEASE_APP_PRIVATE_KEY: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}
```

## Release and recovery

- [Check the next milestone](docs/actions.md#milestone-check).
- [Prepare a release from a reviewed commit](docs/releases.md#release-preparation).
- [Verify a release or recover an interrupted upload](docs/releases.md#publication-and-recovery).

## Upstream and licence

EUPL-1.2 covers this source. License text comes from the SPDX license list;
third-party Actions retain their own licenses. See CONTRIBUTING.md for validation.

[![OpenSSF Scorecard](https://img.shields.io/badge/OpenSSF-Scorecard-06b6d4?style=for-the-badge&labelColor=111a35)](https://scorecard.dev/viewer/?uri=github.com/jellysin/release-helper)
[![Codacy](https://app.codacy.com/project/badge/Grade/6f6fa8ca436c4553806af0441812403d)](https://app.codacy.com/gh/jellysin/release-helper/dashboard)
[![CodeRabbit](https://img.shields.io/badge/Reviews-CodeRabbit-8b5cf6?style=for-the-badge&logo=coderabbit&logoColor=white&labelColor=111a35)](https://coderabbit.ai)
[![Conventional Commits](https://img.shields.io/badge/Commits-Conventional-8b5cf6?style=for-the-badge&logo=conventionalcommits&logoColor=white&labelColor=111a35)](CONTRIBUTING.md)
[![License](https://img.shields.io/badge/License-EUPL--1.2-3b82f6?style=for-the-badge&labelColor=111a35)](LICENSE)

## Standards & Governance

<!-- praetor:readme-governance:start -->
[![HISS Adopted][praetor-hiss-badge]][praetor-hiss-agents]

Praetor manages this repository's declared governance policy. This managed
block records adoption state; it is not a verification certificate.

**Verification**: `make verify-all` runs the repository's configured
verification cascade.

**HISS Audit**: `praetorctl audit` enforces policy, generated-surface
integrity, and the debt ratchet.

**Context Sync**: `praetorctl compile-context --verify` verifies every
generated agent context against `AGENTS.md`.

**Debt Baseline**: `.standards-baseline.json` anchors the debt ratchet at
0 recorded infractions; audit forbids growth.

[praetor-hiss-badge]: https://img.shields.io/badge/Standards-HISS%20Adopted-blue
[praetor-hiss-agents]: https://github.com/jellysin/release-helper/blob/HEAD/AGENTS.md
<!-- praetor:readme-governance:end -->
