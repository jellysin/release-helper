# Releases

Release automation separates version proposal, tag and draft preparation, attested
publication, and plugin repository import into independent steps. Unattended release PR
merging is not promised.

## Release preparation

`prepare` creates the two prerequisites of publication: the exact tag and one
unpublished GitHub draft release. It never publishes, and it never moves, edits, or
deletes existing tags or releases. Run it from a checkout of the target repository with
`origin/main` fetched.

For local `prepare` and `publish` runs, have your secret manager supply `GH_TOKEN`
through the environment. The helper reads it directly for authenticated release
lookups, so a saved `gh` login alone is insufficient. Keep the token out of command
lines and shell history.

Set `RELEASE_REPO` to the target repository (for example, `jellysin/plugin-lastfm`),
`RELEASE_TAG` to its version tag (for example, `v1.0.0`), and `RELEASE_COMMIT` to the
full lowercase SHA of the release PR's merge commit.

```sh
python3 /path/to/release-helper/tools.py prepare \
  --repo "$RELEASE_REPO" --tag "$RELEASE_TAG" --commit "$RELEASE_COMMIT"
```

Before reading or writing tags, including when `--skip-tagged` is set, `prepare`
verifies the target commit
([`jellysin_tooling/prepare.py`](https://github.com/jellysin/release-helper/blob/main/jellysin_tooling/prepare.py),
[`tests/test_prepare.py`](https://github.com/jellysin/release-helper/blob/main/tests/test_prepare.py)):

- The commit must be an ancestor of fetched `origin/main` and the merge commit of
  exactly one merged release PR in the repository.
- That PR must have a head ref starting with `release-please--` and carry
  `autorelease: pending` or `autorelease: tagged`.
- `--version-path` (default `version.txt`) is read from the commit itself, not from the
  working tree, and must match the version in `--tag`.
- Optional `--changelog-path CHANGELOG.md` reads that version's changelog section from
  the same commit as plain text of at most 65,536 characters; a missing or oversized
  section stops the command.

`prepare` reads remote state before its first write and refuses any conflict:

- A published, immutable, or prerelease release already carrying the tag.
- More than one draft carrying the tag.
- The tag pointing at another commit.
- A malformed tag listing or one that fills a 30-entry page, which could hide an exact
  match.

It creates only what is missing, starting with the tag. For a new draft, it validates
the creation response because the release listing can lag. It then rereads the remote
tag to confirm that it still names the approved commit. If the tag and draft already
match, it writes nothing and preserves the draft text. After a transient failure, run
the same command again to complete a missing draft or tag.

`--skip-tagged` (action input `skip-tagged: 'true'`) serves repositories where another
writer may already have created the tag on the approved commit. When the tag already
names the commit, the command exits without reading releases or writing; a tag on
another commit is still refused, and an untagged commit is prepared normally.

In `jellysin/release-helper` itself, `release-please-config.json` sets
`"skip-github-release": true` and `.github/workflows/release-automation.yml` calls
`release-please.yml` with `prepare-release: true`. For a merged release PR still labelled
`autorelease: pending`, the workflow checks the release branch, the merge commit
and the exact title format `chore(main): release 1.2.3`. If those checks pass and
the corresponding tag is absent, it dispatches
`prepare-release.yml` on `main`. An edited title that no longer matches or a tag
pointing at another commit leaves the PR pending.

Preparation runs `./actions/prepare` with `changelog-path: CHANGELOG.md` and
dispatches `release.yml` on the new tag. See
[`CONTRIBUTING.md`](https://github.com/jellysin/release-helper/blob/main/CONTRIBUTING.md).

Recipe for a plugin repository:

1. Add `.github/workflows/prepare-release.yml` with `workflow_dispatch` inputs `tag`
   and `commit`. In GitHub Actions, `prepare` accepts only this workflow path,
   dispatched manually on `main`, for a commit that is an ancestor of the workflow's
   own commit.
2. Grant the job `contents: write`, `actions: write`, and `pull-requests: read`
   (authorizing the
   [commit-associated pull request lookup](https://docs.github.com/en/rest/commits/commits#list-pull-requests-associated-with-a-commit)),
   and check out with `fetch-depth: 0`.
3. Call [`actions/prepare`](actions.md#composite-actions) with `tag`, `commit`, and the
   built-in `token`; add `changelog-path: CHANGELOG.md` to populate draft release
   notes.
4. Dispatch `release.yml` from a separate step. A tag created with `GITHUB_TOKEN`
   does not start the release workflow on its own. Set `GH_TOKEN` to
   `${{ github.token }}` and `RELEASE_TAG` to `${{ inputs.tag }}` in that step’s
   `env` block. Validate the tag before dispatch, as in the
   [preparation workflow](https://github.com/jellysin/release-helper/blob/main/.github/workflows/prepare-release.yml).

   ```sh
   gh workflow run release.yml --repo "$GITHUB_REPOSITORY" --ref "$RELEASE_TAG"
   ```

The draft creation call omits `target_commitish`: the tag exists by then, and GitHub
refuses `GITHUB_TOKEN` a named target commit whose workflow files differ from the
default branch
([create a release](https://docs.github.com/en/rest/releases/releases#create-a-release)).
If GitHub refuses tag creation itself, a maintainer pushes the tag to the approved
commit and re-runs `prepare` to create only the draft.

## Publication and recovery

An existing draft and the exact tag are prerequisites of publication. In the plugin's
tag-dispatched `.github/workflows/release.yml`, run on the exact tag ref, attest **all
four packaged artifacts** (`<plugin>.zip`, `release.json`, `checksums.txt`, and
`sbom.spdx.json`) with `actions/attest`, and call
[`actions/publish`](actions.md#composite-actions) with `directory`, `tag`, and the
built-in `token`.

To publish locally, use a clean checkout of `RELEASE_REPO` at `RELEASE_TAG` with the
attested artifacts in `dist`. Supply `GH_TOKEN` through the secure environment as in
[release preparation](#release-preparation).

```sh
python3 /path/to/release-helper/tools.py publish \
  --directory dist --repo "$RELEASE_REPO" --tag "$RELEASE_TAG"
```

### Signer workflows and cosign bundles

Optional `signer-workflow` defaults to `.github/workflows/release.yml`; allowed values
are `.github/workflows/release.yml` and `.github/workflows/build-signed.yml`, resolved
inside `<repo>` itself (`<repo>/<signer-workflow>` on `refs/tags/<tag>`). With
`.github/workflows/build-signed.yml`, the directory must also hold a Sigstore bundle
`<asset>.sigstore.json` (up to 64 KiB) for each artifact. The publisher verifies that
each bundle records its artifact's SHA-256 digest and uploads the four bundles beside
the four artifacts, producing an eight-asset release. To verify a downloaded asset,
set `ASSET` to its filename, `RELEASE_REPO` to the signing workflow's repository,
and `RELEASE_TAG` to the tag it ran on.

```sh
cosign verify-blob \
  --bundle "${ASSET}.sigstore.json" \
  --certificate-identity "https://github.com/${RELEASE_REPO}/.github/workflows/build-signed.yml@refs/tags/${RELEASE_TAG}" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  "$ASSET"
```

Releases of this repository up to `v1.4.2` carry no `.sigstore.json` bundles.

### Draft discovery and resumable uploads

The publisher discovers drafts through the authenticated
[release list](https://docs.github.com/en/rest/releases/releases#list-releases),
because GitHub's tag endpoint returns published releases only. It scans at most 1,000
entries, requires a single exact tag match, and pins all subsequent reads, uploads, and
publication to that numeric release ID. Missing, ambiguous, or changed release IDs stop
publication without selecting a replacement draft.

Draft assets are validated and downloaded through their authenticated numeric API IDs
and repository-owned API URLs; GitHub's temporary `untagged-...` browser URLs are never
downloaded. Published releases and plugin repository entries still require the
canonical browser download URL containing the exact version tag.

Publication resumes missing draft uploads without replacing existing bytes:

- GitHub may leave a zero-byte `starter` asset after an interrupted upload
  ([upload failure behavior](https://docs.github.com/en/rest/releases/assets#upload-a-release-asset)).
  Recovery deletes a `starter` asset only when its filename is expected, its size is
  zero, already uploaded assets match local bytes, and a fresh API read still shows the
  exact same draft asset.
- After a partial `build-signed.yml` publication, a fresh Release run on the same tag
  keeps `.sigstore.json` bundles already uploaded once their JSON structure, artifact
  SHA-256 digest, and `cosign verify-blob` workflow identity verify. The signed
  artifact must match uploaded bytes or still await upload; any other differing asset
  is a conflict requiring a new release version. See
  [`jellysin_tooling/release.py`](https://github.com/jellysin/release-helper/blob/main/jellysin_tooling/release.py)
  and
  [`tests/test_release.py`](https://github.com/jellysin/release-helper/blob/main/tests/test_release.py).
- Source repositories must enable GitHub immutable releases; `publish` verifies that
  the published release reports `draft: false` and `immutable: true`.

### Verified tag recovery

An already attested tag whose tag-ref run could not finish publishing can opt into
`verified-tag-recovery: 'true'` on `actions/publish` (or `--verified-tag-recovery` on
the CLI). Recovery requires a manually dispatched
`.github/workflows/recover-release.yml` on `main` in the same repository, with matching
GitHub workflow and source SHAs. The original tag commit must be an ancestor of both
the recovery workflow commit and fetched `origin/main`. Recovery verifies all four
attestations against the original tag, commit and signing workflow before writing
to GitHub. The default signer is `.github/workflows/release.yml`. If
`build-signed.yml` signed the artifacts, set the action’s `signer-workflow` input
to `.github/workflows/build-signed.yml` or pass
`--signer-workflow .github/workflows/build-signed.yml` to the CLI. It never creates new attestations, moves tags, or relaxes artifact and
immutability checks. Normal publication still requires the tag workflow ref.

## Plugin repository import

`tools.py catalog` (and [`actions/catalog`](actions.md#composite-actions)) imports only
allowlisted public plugin `.zip` releases into `manifest.json`. In `plugins.json`
(schema version 1, at most 32 plugins), each entry binds a canonical lowercase `guid`,
`repository`, and approved repository-local `signerWorkflow`
(`.github/workflows/release.yml` or `.github/workflows/build-signed.yml` inside that
`repository`).

For every new version, `catalog` requires:

- GitHub release immutability (`immutable: true`) on a public, non-draft,
  non-prerelease release with a `v<semver>` tag.
- Valid GitHub attestations on all four files (`release.json`, `checksums.txt`,
  `sbom.spdx.json`, and the plugin ZIP) bound to the repository, approved
  `signerWorkflow`, source commit SHA, exact tag ref, and a GitHub-hosted runner
  (`--deny-self-hosted-runners`).
- Complete validation of `release.json`, `checksums.txt`, flat `ZIP_STORED` archive
  members in memory (never extracted to disk), [ABI floor
  rules](packaging.md#dependency-inventory), and the expected SPDX 2.3 identity, file
  inventory, and dependency relationships before `manifest.json` is written atomically.

Later polls skip versions already in `manifest.json`. Adding a version preserves
the existing version data, but can change the order and formatting of the JSON.
Plugin repository updates land through pull requests.

Scans are bounded to 32 repositories, 1,000 releases per repository, and 20 new
versions per batch; remaining versions import on later runs after the plugin repository
PR merges. Drafts and prereleases are skipped. A published release missing
`release.json`, `checksums.txt`, or `sbom.spdx.json` is also skipped with a
`Catalog import skipped` warning naming its repository and tag, so other releases still
import. Failed or over-limit scans leave `manifest.json` untouched; fix the source
problem and rerun.

### Local fixture checks

`catalog-check` runs a local release directory (up to 32 regular files) through the
exact metadata, checksum, ZIP, and SBOM checks of `catalog` against an allowlist JSON:

```sh
python3 tools.py catalog-check \
  --fixture dist/sample \
  --allowlist tests/data/repository/plugins.json
```

From a plugin checkout, use `/path/to/release-helper/tools.py` and
`--allowlist /path/to/plugins.json`. Point `--fixture` at a single build directory,
such as `dist/tagged` from the [packaging guide](get-started.md#package-your-plugin-locally).
The parent directory contains subdirectories that the checker refuses.

A planted defect produces the same
refusal message and exit status 1 as `catalog`. Because a local fixture has no GitHub
attestation, `catalog-check` skips provenance verification and prints
`attestation NOT checked` on every run: a pass is not a provenance proof. It reads no
`manifest.json`, writes no file, and `actions/catalog` never calls it.

## Server check

`server-check` answers one question that schema checks cannot: does a real Jellyfin
server offer every entry in `manifest.json`? Jellyfin silently drops versions whose
`targetAbi` exceeds the server's version and returns an empty list without an error
when a manifest is unreadable.

```sh
python3 /path/to/release-helper/tools.py server-check --manifest manifest.json
```

The command validates `manifest.json`, starts one throwaway Jellyfin Docker container,
mounts a read-only copy of the file into the server's web directory, completes the
first-run wizard over loopback HTTP, and queries `/Packages`. It needs Docker only,
takes no GitHub token, and never modifies `manifest.json`. Each run prints the image
digest that ran and the server version reported. If any entry is withheld, it prints up
to 20 lines naming the withheld `guid`, `version`, and `targetAbi`, then exits 1.

Two built-in control entries run beside `manifest.json` on every check:

- One control entry at the ABI floor (`12.0.0.0`), which every supported server must
  offer.
- Control entries at `12.65534.0.0`, above every server, which the server must
  withhold.

A server that returns an empty package list or fails to filter by `targetAbi` fails the
control check instead of passing vacuously. An empty `manifest.json` passes with
`0 expected entries` once the controls pass.

The default container image is the reviewed `SERVER_IMAGE` constant in
[`jellysin_tooling/servercheck.py`](https://github.com/jellysin/release-helper/blob/main/jellysin_tooling/servercheck.py),
pinning tag and SHA-256 digest together (updated via Renovate). `--image` selects
another digest-pinned server (`jellyfin/jellyfin[:tag]@sha256:<digest>`), such as a
plugin's floor release; the runtime container digest is verified before requests start.

`--emit-fixture "$KIND" "$NEW_PATH"` writes a valid manifest fixture to a new file
without overwriting existing paths:

- `floor`: one entry at `12.0.0.0`, which every supported Jellyfin 12 server offers.
- `wrong-abi`: one entry at `12.65534.0.0`, which the check must refuse.

Callers verify their CI wiring in both directions: `server-check` passes on the real
`manifest.json` (or `floor`) and fails with exit status 1 and the `does not offer` line
on `wrong-abi`.

Bounds and isolation: 120 seconds until the server is ready, 20 seconds per HTTP
connection step, 60 seconds per response read, 4 MiB per response, 10 minutes for
`docker pull`, and 1,536 MiB RAM with 2 CPUs for the container. The container uses
`--tmpfs` storage with no persistent volumes, publishes port 8096 on `127.0.0.1`
loopback only, speaks plain HTTP to that loopback port and no external host, and is
stopped and removed on success, failure, and `SIGTERM`.
