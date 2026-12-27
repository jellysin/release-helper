# JellySin Release Helper reference

Quick reference for the `tools.py` command-line interface, JSON descriptors, composite
actions, and release checks. Start with [Get started](get-started.md) to try the sample
fixture or wire up a new plugin repository.

## Working directory and CLI

Commands that read Git commits, tags, or repository files (`package`, `package-source`,
`prepare`, `publish`, `check-policy`) run **from the target repository checkout**,
invoking `tools.py` from a `release-helper` checkout:

```sh
python3 /path/to/release-helper/tools.py <command> [options]
```

From a clone of `release-helper` itself, `python3 tools.py ...` runs against
`release-helper` or its committed fixtures under `tests/data/`.

| Subcommand | Required flags | Optional flags (defaults) | Purpose |
| :--- | :--- | :--- | :--- |
| `package` | `--publish-directory` | `--metadata-path` (`plugin.json`), `--version-path` (`version.txt`), `--output-directory` (`dist`), `--tag`, `--nuget-lock-path`, `--nuget-assets-path`, `--runtime-dependencies-path`, `--global-json-path` (`global.json`), `--changelog-path` | Build deterministic plugin `.zip`, `release.json`, `checksums.txt`, and `sbom.spdx.json`. |
| `package-source` | `--repo`, `--tag` | `--output-directory` (`dist`) | Build deterministic source `.tar.gz`, `release.json` (`kind: "source"`), `checksums.txt`, and `sbom.spdx.json`. |
| `prepare` | `--repo`, `--tag`, `--commit` | `--version-path` (`version.txt`), `--changelog-path`, `--skip-tagged` | Verify release PR merge commit on `origin/main` and create exact tag and one unpublished draft. |
| `publish` | `--repo`, `--tag` | `--directory` (`dist`), `--workflow` (`.github/workflows/release.yml`), `--signer-workflow` (`.github/workflows/release.yml`), `--verified-tag-recovery`, `--kind` (`plugin`) | Verify attestations (and Sigstore bundles), upload missing draft assets, and publish immutable release. |
| `catalog` | - | `--manifest` (`manifest.json`), `--allowlist` (`plugins.json`) | Verify allowlisted immutable plugin releases and update `manifest.json` atomically. |
| `catalog-check` | `--fixture` | `--allowlist` (`plugins.json`) | Run `catalog`'s metadata, checksum, ZIP, and SBOM checks offline without checking attestations or writing a manifest. |
| `validate-catalog` | - | `--manifest` (`manifest.json`), `--allowlist` (`plugins.json`) | Validate `manifest.json` and `plugins.json` schemas and approved repository prefixes offline. |
| `server-check` | `--manifest` or `--emit-fixture <kind> <path>` | `--image` (`SERVER_IMAGE`) | Verify a real digest-pinned Jellyfin 12 Docker container offers every `manifest.json` entry, or emit a `floor` or `wrong-abi` fixture. |
| `check-policy` | - | `--directory` (`.`) | Check required root documents, 40-hex Action SHA pins, Python function size limits, and `release-please-config.json`. |
| `milestone-check` | `--repo` (or `GITHUB_REPOSITORY`) | `--directory` (`.`) | Check version milestones against `.release-please-manifest.json` and gate release PRs. |

## Plugin descriptor

`plugin.json` requires `guid` (canonical lowercase UUID), `name`, `description`,
`overview`, `owner`, `category`, `targetAbi` (`12.x.y.0`, governed by
`JELLYFIN_ABI_MAJOR` in `jellysin_tooling/common.py`), `assemblyFile` (`.dll`), and
`repository` (`owner/repo`). Optional `packageFiles` lists up to 31 flat plugin-owned
files (rejecting host prefixes `System.`, `Microsoft.`, `Jellyfin.`, `Emby.`,
`MediaBrowser.`), and optional `imageUrl` names a 40-hex commit-pinned image in the
same repository. Full rules and bounds live under
[Packaging](packaging.md#plugin-descriptor) and [Limits](packaging.md#limits).

## Production dependency inventory

Pass `--nuget-lock-path`, `--nuget-assets-path` (formats 3 and 4, up to 512 packages),
and `--runtime-dependencies-path` together (with `--global-json-path`, default
`global.json`) after `dotnet restore --locked-mode`. Every direct `Jellyfin.*` lock
reference must appear in `runtimeDependencies`, `Jellyfin.Controller` must be present,
and every host-provided `Jellyfin.*` package must match the exact `x.y.z` floor in
`targetAbi`. See [Dependency inventory](packaging.md#dependency-inventory).

## GitHub Actions

Pin all composite actions (`actions/package`, `actions/package-source`,
`actions/prepare`, `actions/publish`, `actions/catalog`, `actions/server-check`,
`actions/check`, `actions/milestone`) and the shared release PR workflow
(`.github/workflows/release-please.yml`, accepting boolean input `prepare-release` and
optional secret `RELEASE_APP_PRIVATE_KEY`) to a full 40-hex commit SHA.

`.github/workflows/build-signed.yml` in this repository is an internal source-release
workflow called locally by `.github/workflows/release.yml`, not a cross-repository
consumer workflow: `actions/publish` and `actions/catalog` verify OIDC signer identities
under `<repo>/<signer-workflow>@refs/tags/<tag>`. Full input tables and caller examples
live under [GitHub Actions](actions.md).

## Milestone check

`milestone-check` (and `actions/milestone`) reads version `V` at key `"."` in
`.release-please-manifest.json` and computes `next(V) = X.(Y+1).0`. Normal branch and
PR runs allow zero open version milestones or one open milestone titled `next(V)`.
Release PR branches (`release-please--branches--*`) pass when labelled `release-ready`
or when patch `Z == 0` and milestone `V` is closed. Tag runs skip the check. See
[Milestone check](actions.md#milestone-check).

## Release preparation

`prepare` (and `actions/prepare`) verifies from a checkout of `<repo>` with
`origin/main` fetched that `--commit` is an ancestor of `origin/main`, is the merge
commit of one merged `release-please--*` PR labelled `autorelease: pending` or
`autorelease: tagged`, and records `--tag`'s version in `--version-path`. It refuses
published, immutable, prerelease, duplicate-draft, or wrong-commit tag conflicts before
any write, then creates the missing tag and unpublished draft.

`--skip-tagged` (`skip-tagged: 'true'`) exits without writing when the tag already names
`--commit`, for repositories with another tag writer. In `jellysin/release-helper`,
`release-please-config.json` sets `"skip-github-release": true` and
`release-automation.yml` passes `prepare-release: true`, dispatching
`prepare-release.yml` (without `skip-tagged`) and `release.yml`. See
[Release preparation](releases.md#release-preparation).

## Server check

`server-check` (and `actions/server-check`) mounts read-only copies of `manifest.json`
and built-in control entries (`12.0.0.0` offered, `12.65534.0.0` withheld) into a
throwaway loopback-only `jellyfin/jellyfin` container pinned by tag and SHA-256 digest.
Use `--emit-fixture floor <path>` and `--emit-fixture wrong-abi <path>` to test CI
wiring in both directions. See [Server check](releases.md#server-check).

## Plugin repository trust and recovery

`plugins.json` allowlists up to 32 plugins (matching
[`tests/data/repository/plugins.json`](https://github.com/jellysin/release-helper/blob/main/tests/data/repository/plugins.json)):

```json
{
  "plugins": [
    {
      "guid": "2034650d-a290-4a16-b195-89fb44cfb932",
      "repository": "jellysin/plugin-lastfm",
      "signerWorkflow": ".github/workflows/release.yml"
    }
  ],
  "schemaVersion": 1
}
```

`catalog` imports up to 20 new immutable plugin `.zip` releases per run after verifying
all four GitHub attestations, checksums, flat `ZIP_STORED` archives in memory, ABI floor
rules, and SPDX 2.3 inventories. `publish` pins operations to the draft's numeric
release ID, deletes zero-byte `starter` assets only after revalidation, retains
cosign-verified `.sigstore.json` bundles on retry without replacing artifact bytes, and
supports `verified-tag-recovery` from `.github/workflows/recover-release.yml` on `main`.
See [Publication and recovery](releases.md#publication-and-recovery) and
[Plugin repository import](releases.md#plugin-repository-import).
