# Get started

All code in `jellysin/release-helper` runs at build and release time. Installed
Jellyfin plugins never load or import it. Python's standard library handles packaging,
policy checks, and plugin repository validation; GitHub CLI (`gh`) verifies signed
provenance and performs repository-scoped API writes.

## What a plugin repository needs

A plugin repository supplies three build inputs:

- `plugin.json` at the repository root (or passed with `--metadata-path`).
- `version.txt` containing a three-part stable SemVer version such as `1.0.0` (or
  passed with `--version-path`).
- A directory of deterministic build outputs containing the main plugin `.dll` and any
  extra plugin-owned files listed in `packageFiles`.

To pass `actions/check` and publish through `actions/publish`, a repository also keeps:

- `LICENSE`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `SECURITY.md`, and
  `renovate.json` at the repository root.
- Full 40-character commit SHA pins on every external GitHub Action, with no
  `pull_request_target` trigger.
- GitHub immutable releases enabled in repository settings before publishing.

Production commands need no `pip` install. Supported Python runtimes start at `>=3.15`
([`pyproject.toml`](https://github.com/jellysin/release-helper/blob/main/pyproject.toml)),
and CI and composite actions read the exact interpreter version from
[`.python-version`](https://github.com/jellysin/release-helper/blob/main/.python-version).

## Define plugin.json and version.txt

`plugin.json` records the plugin identity, ABI floor, main assembly, and GitHub
repository:

```json
{
  "assemblyFile": "JellySin.Plugin.Lastfm.dll",
  "category": "Music",
  "description": "Music integration",
  "guid": "2034650d-a290-4a16-b195-89fb44cfb932",
  "name": "JellySin Last.fm",
  "overview": "Scrobbling and discovery",
  "owner": "JellySin",
  "repository": "jellysin/plugin-lastfm",
  "targetAbi": "12.0.0.0"
}
```

`version.txt` holds the matching three-part version without a `v` prefix:

```text
1.0.0
```

`targetAbi` names the oldest Jellyfin 12 server the plugin supports (`12.x.y.0`).
Optional `packageFiles` lists extra flat filenames in the publish directory, and
optional `imageUrl` names a commit-pinned image in the same repository. For .NET
production builds, run `dotnet restore --locked-mode` first and pass the lock, assets,
and runtime dependency files together. See [Packaging](packaging.md#plugin-descriptor)
and [Dependency inventory](packaging.md#dependency-inventory) for every field and bound.

## Package locally

Run [`tools.py`](https://github.com/jellysin/release-helper/blob/main/tools.py) from a
checkout of `release-helper` without installing third-party Python packages.

For a local or CI packaging check without a release tag, omit `--tag`:

```sh
python tools.py package \
  --publish-directory artifacts/plugin \
  --metadata-path plugin.json \
  --version-path version.txt \
  --output-directory dist
```

For a tagged release build, check out the exact tag on a clean working tree and pass
`--tag` (and optional `--changelog-path CHANGELOG.md` for release-please notes):

```sh
python tools.py package \
  --publish-directory artifacts/plugin \
  --tag v1.0.0 \
  --changelog-path CHANGELOG.md
```

The command writes four files to `dist/` (`<repo>-<version>.zip`, `release.json`,
`checksums.txt`, and `sbom.spdx.json`). To run the plugin repository's metadata,
checksum, ZIP, and SBOM checks against `dist/` locally without attestations, run:

```sh
python tools.py catalog-check --fixture dist --allowlist plugins.json
```

`catalog-check` reads no `manifest.json`, writes no file, and prints
`attestation NOT checked` on every run.

## Use the action at a full commit

In GitHub Actions, pin every composite action and reusable workflow to a reviewed
40-character commit SHA and add a version comment so Renovate can propose updates.
Actions execute from their own downloaded directory; callers never copy scripts or
check out a mutable tooling branch.

```yaml
      - name: Package plugin artifacts
        id: package
        uses: jellysin/release-helper/actions/package@fdc3bacd4a87749466c1af6d25a08fdefb4c500f # v1.7.2
        with:
          publish-directory: artifacts/plugin
          changelog-path: CHANGELOG.md
```

The step exposes `steps.package.outputs.archive` (absolute path to the plugin ZIP) and
`steps.package.outputs.directory` (absolute artifact directory).

Next steps:

- [Packaging](packaging.md#package-output): archive determinism, SPDX fields, limits,
  and .NET dependency inventories.
- [GitHub Actions](actions.md#composite-actions): inputs for all composite actions,
  milestone gating, and the shared `release-please.yml` workflow.
- [Releases](releases.md): tag and draft preparation, attested publication, plugin
  repository import, and the real-server Docker check.
