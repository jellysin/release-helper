# Get started

All code in `jellysin/release-helper` runs at build and release time. Installed
Jellyfin plugins never load or import it. Python's standard library (`>=3.15` in
[`pyproject.toml`](https://github.com/jellysin/release-helper/blob/main/pyproject.toml),
pinned in
[`.python-version`](https://github.com/jellysin/release-helper/blob/main/.python-version)
for CI and composite actions) handles packaging, policy checks, and catalog validation;
GitHub CLI (`gh`) verifies signed provenance and performs repository-scoped API writes.

## Try the sample fixture

From a clone of `release-helper`, package the committed sample plugin and run the
offline plugin repository check against its sample allowlist:

```sh
python3 tools.py package \
  --publish-directory tests/data/plugin/publish \
  --metadata-path tests/data/plugin/plugin.json \
  --version-path tests/data/plugin/version.txt \
  --output-directory dist/sample

python3 tools.py catalog-check \
  --fixture dist/sample \
  --allowlist tests/data/repository/plugins.json
```

`package` writes `plugin-lastfm-1.0.0.zip`, `release.json`, `checksums.txt`, and
`sbom.spdx.json` to `dist/sample/`. `catalog-check` runs the plugin repository's
metadata, checksum, ZIP, and SPDX 2.3 checks without touching `manifest.json` and
prints `attestation NOT checked` on every run.

## What a plugin repository needs

A plugin repository keeps three build inputs at its root (or passes custom paths):

- `plugin.json` recording the plugin identity, `12.x.y.0` ABI floor, main `.dll`, and
  `owner/repo`:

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

- `version.txt` holding a three-part stable SemVer version without a `v` prefix (`1.0.0`).
- A directory of deterministic build outputs containing `assemblyFile` and any extra
  files listed in `packageFiles`. For .NET production builds, run
  `dotnet restore --locked-mode` first and supply the lock, assets, and runtime
  dependency files together (see [Packaging](packaging.md#plugin-descriptor) and
  [Dependency inventory](packaging.md#dependency-inventory)).

To pass `actions/check` and publish through `actions/publish`, the repository also keeps
`LICENSE`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `SECURITY.md`, and
`renovate.json` at its root, full 40-character SHA pins on all external GitHub Actions
(with no `pull_request_target` trigger), and GitHub immutable releases enabled.

## Package your plugin locally

`tools.py package` reads `HEAD`, release tags, and working-tree status from `git` in the
current working directory. Run it **from your plugin repository root**, pointing
`python3` at your `release-helper` checkout:

```sh
python3 /path/to/release-helper/tools.py package \
  --publish-directory artifacts/plugin \
  --output-directory dist/preview
```

For a tagged release build, check out the exact tag on a clean working tree and pass
`--tag` (add `--changelog-path CHANGELOG.md` once a release-please `CHANGELOG.md` has a
section for that version):

```sh
python3 /path/to/release-helper/tools.py package \
  --publish-directory artifacts/plugin \
  --output-directory dist/tagged \
  --tag v1.0.0
```

The tagged build uses a separate directory because the helper refuses to overwrite
artifacts from a different commit. Keep build output out of version control.

To run `catalog-check` on `dist/tagged/`, pass an allowlist JSON matching
[`tests/data/repository/plugins.json`](https://github.com/jellysin/release-helper/blob/main/tests/data/repository/plugins.json)
(`schemaVersion: 1` with your plugin's `guid`, `repository`, and `signerWorkflow`):

```sh
python3 /path/to/release-helper/tools.py catalog-check \
  --fixture dist/tagged \
  --allowlist /path/to/plugins.json
```

## Use the action at a full commit

In GitHub Actions, pin every composite action and the shared `release-please.yml`
workflow to a reviewed 40-character commit SHA with a version comment for Renovate:

```yaml
      - name: Package plugin artifacts
        id: package
        uses: jellysin/release-helper/actions/package@fdc3bacd4a87749466c1af6d25a08fdefb4c500f # v1.7.2
        with:
          publish-directory: artifacts/plugin
```

Add `changelog-path: CHANGELOG.md` once the repository keeps a release-please changelog,
and `tag: ${{ github.ref_name }}` on tag-dispatched release builds. The step outputs
`steps.package.outputs.archive` and `steps.package.outputs.directory`.

Next steps:

- [Packaging](packaging.md#package-output): archive determinism, SPDX fields, limits,
  and .NET dependency inventories.
- [GitHub Actions](actions.md#composite-actions): inputs for all composite actions,
  milestone gating, and `release-please.yml`.
- [Releases](releases.md): tag and draft preparation, attested publication, plugin
  repository import, and the real-server Docker check.
