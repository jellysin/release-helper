# GitHub Actions

Consume composite actions and the shared release PR workflow
([`.github/workflows/release-please.yml`](#githubworkflowsrelease-pleaseyml)) from
`jellysin/release-helper` at a reviewed 40-character commit SHA. Every composite action
reads the Python version from the helper's own
[`.python-version`](https://github.com/jellysin/release-helper/blob/main/.python-version)
inside its downloaded action directory; callers do not copy scripts or check out a
mutable tooling branch.

## Composite actions

### actions/package

[`actions/package/action.yml`](https://github.com/jellysin/release-helper/blob/main/actions/package/action.yml)
builds a deterministic flat plugin ZIP, `release.json`, `checksums.txt`, and
`sbom.spdx.json` (see [Packaging](packaging.md#plugin-descriptor)).

| Input | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `publish-directory` | yes | - | Directory containing plugin-owned build outputs. |
| `metadata-path` | no | `plugin.json` | Plugin descriptor path. |
| `version-path` | no | `version.txt` | Three-part stable SemVer file. |
| `output-directory` | no | `dist` | Release artifact output directory. |
| `tag` | no | `''` | Exact checked-out release tag; omit only for CI checks. |
| `nuget-lock-path` | no | `''` | Production NuGet lock file; pass all three dependency inputs together. |
| `nuget-assets-path` | no | `''` | Production `project.assets.json` from locked restore. |
| `runtime-dependencies-path` | no | `''` | Declaration of host-provided runtime NuGet packages. |
| `global-json-path` | no | `global.json` | Exact .NET SDK pin used for the dependency inventory. |
| `changelog-path` | no | `''` | Release-please changelog file for `release.json.changelog`. |

Outputs: `archive` (absolute path to the plugin ZIP) and `directory` (absolute release
artifact directory).

### actions/package-source

[`actions/package-source/action.yml`](https://github.com/jellysin/release-helper/blob/main/actions/package-source/action.yml)
builds a deterministic source `.tar.gz`, `release.json` (`kind: "source"`),
`checksums.txt`, and `sbom.spdx.json`.

| Input | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `tag` | yes | - | Exact checked-out release tag. |
| `output-directory` | no | `dist` | Release artifact output directory. |
| `repo` | no | `''` | `owner/repo` (a single leading dot on `repo` is allowed); defaults to `GITHUB_REPOSITORY`. |

Outputs: `archive` (absolute path to `<name>-<version>.tar.gz`, with owner and any
single leading dot removed, such as `jellysin/.github` producing
`github-<version>.tar.gz`) and `directory` (absolute release artifact directory).

### actions/prepare

[`actions/prepare/action.yml`](https://github.com/jellysin/release-helper/blob/main/actions/prepare/action.yml)
creates the exact tag on an approved `main` commit and one unpublished draft without
publishing (see [Release preparation](releases.md#release-preparation)).

| Input | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `tag` | yes | - | Release tag (`v` followed by the version recorded at `commit`). |
| `commit` | yes | - | Full 40-hex SHA of the approved release PR merge commit on `main` (`fetch-depth: 0` required). |
| `token` | yes | - | Calling repository's `GITHUB_TOKEN` (`contents: write` and `pull-requests: read`). |
| `version-path` | no | `version.txt` | Repository path of the version file read at `commit`. |
| `changelog-path` | no | `''` | Release-please changelog path read at `commit` for the draft body. |
| `skip-tagged` | no | `'false'` | `'true'` or `'false'`; `'true'` writes nothing when the tag already names `commit`. |

### actions/publish

[`actions/publish/action.yml`](https://github.com/jellysin/release-helper/blob/main/actions/publish/action.yml)
installs `cosign` v3.1.4, verifies attestations (and `.sigstore.json` bundles when
signed by `build-signed.yml`), reconciles missing draft uploads without replacing
existing bytes, and publishes an immutable release (see
[Publication and recovery](releases.md#publication-and-recovery)).

| Input | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `directory` | no | `dist` | Directory built by `package` or `package-source` and attested by the caller. |
| `tag` | yes | - | Exact tag used as the workflow dispatch ref. |
| `token` | yes | - | Calling repository's built-in `GITHUB_TOKEN`. |
| `verified-tag-recovery` | no | `'false'` | `'true'` or `'false'`; recover an already attested tag from `recover-release.yml` on `main`. |
| `signer-workflow` | no | `.github/workflows/release.yml` | Approved workflow in the releasing repository that attested the artifacts (`.github/workflows/release.yml` or `.github/workflows/build-signed.yml`). |
| `kind` | no | `plugin` | Release kind: `plugin` or `source`. |

### actions/catalog

[`actions/catalog/action.yml`](https://github.com/jellysin/release-helper/blob/main/actions/catalog/action.yml)
verifies allowlisted public release attestations and reconciles immutable entries into
a Jellyfin plugin repository manifest (see
[Plugin repository import](releases.md#plugin-repository-import)).

| Input | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `manifest` | no | `manifest.json` | Existing plugin repository manifest file. |
| `allowlist` | no | `plugins.json` | Reviewed list of plugin GUIDs, repositories, and signer workflows. |
| `token` | yes | - | Plugin repository's `GITHUB_TOKEN`, used for authenticated API reads only. |

### actions/server-check

[`actions/server-check/action.yml`](https://github.com/jellysin/release-helper/blob/main/actions/server-check/action.yml)
loads a plugin repository manifest into a digest-pinned Jellyfin 12 container and fails
if the server withholds any entry (see [Server check](releases.md#server-check)).

| Input | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `manifest` | yes | - | Plugin repository manifest file (read-only; never modified). |
| `image` | no | `''` | Digest-pinned `jellyfin/jellyfin` image; empty selects `SERVER_IMAGE`. |

### actions/check

[`actions/check/action.yml`](https://github.com/jellysin/release-helper/blob/main/actions/check/action.yml)
runs `tools.py check-policy` and optionally `tools.py validate-catalog`.

| Input | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `directory` | no | `.` | Repository directory to check. |
| `catalog` | no | `'false'` | `'true'` or `'false'` (any other value fails); validates `manifest.json` and `plugins.json`. |

`check-policy` enforces:

- Required root files: `LICENSE`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md`,
  `SECURITY.md`, and `renovate.json`, plus valid JSON across root `*.json` files.
- Full 40-hex commit SHA pins on every external `uses:` action in `.github/workflows/`
  and `actions/`, and no `pull_request_target` workflow trigger.
- Python function limits of at most 120 lines and 60 statements in `jellysin_tooling/`
  and top-level `tools/*.py`.
- `release-please-config.json` validation against the vendored `release-please` 17.6.0
  schema and `.release-please-manifest.json`. When `last-release-sha` is set and a
  workflow uses `actions/prepare`, check out with `fetch-depth: 0` so tag ancestry can
  be verified; repositories without `actions/prepare` skip tag comparison.

### actions/milestone

[`actions/milestone/action.yml`](https://github.com/jellysin/release-helper/blob/main/actions/milestone/action.yml)
runs `tools.py milestone-check`. The calling job needs `issues: read` and
`pull-requests: read` permissions.

| Input | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `directory` | no | `.` | Repository directory holding `.release-please-manifest.json`. |
| `token` | no | `${{ github.token }}` | Calling repository's `GITHUB_TOKEN`. |

## Milestone check

`milestone-check` verifies that repository milestones match the release-please manifest
and prevents milestone drift:

```sh
python3 tools.py milestone-check --directory . --repo jellysin/release-helper
```

Manifest version `V` is the stable `x.y.z` version at key `"."` in
`.release-please-manifest.json`. The expected next milestone is `next(V) = X.(Y+1).0`.
Milestone titles matching `^v?(\d+)\.(\d+)\.(\d+)(?=\s|$)` (such as `1.6.0` or
`0.6.0 - Open follow-ups`) are evaluated as version milestones; non-version milestones
such as `Ongoing - ...` are ignored. Milestone API listings are bounded to fewer than
100 entries per page (a full page of 100 is refused as unbounded).

Tag runs (`GITHUB_REF_TYPE=tag`, such as the verify job of `release.yml`) skip the
check with a notice because the release is already merged.

In normal mode (pushes and non-release pull requests):

- At most one open version milestone may exist, and its version must equal `next(V)`.
  Any other version or multiple open version milestones are refused.
- Zero open version milestones passes with a notice line.

In release mode (branches starting with `release-please--branches--`):

- Open version milestones may only be titled `V` or `next(V)` without duplicates; any
  other open version milestone is refused for drift.
- Exactly one open release pull request targeting `main` must exist.
- The check passes if the pull request carries the `release-ready` label, or if `V` has
  patch `Z == 0`, milestone `V` is not open, and a closed milestone titled `V` exists.
- Otherwise the check waits: close milestone `V` or add label `release-ready`, then
  re-run CI (`gh workflow run ci.yml --ref <branch>`).

## Reusable workflow

### .github/workflows/release-please.yml

[`.github/workflows/release-please.yml`](https://github.com/jellysin/release-helper/blob/main/.github/workflows/release-please.yml)
collects Conventional Commits on `main` into release pull requests with proposed
versions and changelogs.

| Input or secret | Kind | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `prepare-release` | input (`boolean`) | no | `false` | Dispatch `prepare-release.yml` on `main` for a merged pending release PR whose tag does not exist yet. |
| `RELEASE_APP_PRIVATE_KEY` | secret | no | - | Private key of the release GitHub App; falls back to `GITHUB_TOKEN` when absent. |

Key rules of the workflow:

- **No direct release creation:** It sets `skip-github-release: true`. Merges to `main`
  prepare release PRs only and never create tags, drafts, or published releases.
  Merging a release PR updates tracked files only. The workflow exposes no publication
  inputs or tag output and never dispatches a publication workflow.
- **Token paths:** When `RELEASE_APP_PRIVATE_KEY` is provided, the job mints an
  installation token via `actions/create-github-app-token` using
  `vars.RELEASE_APP_CLIENT_ID` and `secrets.RELEASE_APP_PRIVATE_KEY` (`contents: write`
  and `pull-requests: write`), so `pull_request` events start caller CI automatically.
  The run log announces which token path ran.
- **`GITHUB_TOKEN` fallback:** Without `RELEASE_APP_PRIVATE_KEY`, release-please uses
  `GITHUB_TOKEN`. The caller repository must enable **Allow GitHub Actions to create
  and approve pull requests** (Settings > Actions > General), or pass the App key. The
  workflow dispatches the caller's `ci.yml` on the release PR branch (as 1.6.2 did), so
  `ci.yml` needs a `workflow_dispatch` trigger. The release PR's own `pull_request`
  runs (`opened`, `synchronize`, `reopened`) still start in an approval-required state,
  and the dispatch covers `ci.yml` only: required checks from other workflows (such as
  CodeQL) and checks a ruleset takes only from `pull_request` runs report once a user
  with write access clicks **Approve workflows to run**.
- **Caller permissions:** A called workflow cannot raise caller permissions, so the
  calling job grants all four scopes the release job requests:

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

- **Pinned Python interpreter:** Inline scripts run on the exact interpreter named in
  `.python-version`, sparse-checked out from `job.workflow_repository` at
  `job.workflow_sha`, and refuse any other `python3`
  ([`tests/test_release_pr_workflow.py`](https://github.com/jellysin/release-helper/blob/main/tests/test_release_pr_workflow.py)).
  The caller's token must be able to read the helper repository; GitHub Enterprise
  Server does not populate `job.workflow_repository` or `job.workflow_sha`.
- **Label transition:** Release-please stops while a merged release PR still carries
  `autorelease: pending`, and `skip-github-release` never moves that label. The first
  step marks a merged release PR `autorelease: tagged` once tag `v<version>` from its
  title names its merge commit. A tag on another commit leaves the PR pending and
  never dispatches preparation. If the tag is absent, the PR also stays pending,
  and the step dispatches `prepare-release.yml` only when `prepare-release: true`.
  The step reads at most 19 pending PRs (a full page of 20 fails), enforces a
  60-second timeout and 1,000,000 byte cap per API call, and adds
  `autorelease: tagged` before removing `autorelease: pending`.

### Internal workflow: .github/workflows/build-signed.yml

[`.github/workflows/build-signed.yml`](https://github.com/jellysin/release-helper/blob/main/.github/workflows/build-signed.yml)
is an internal workflow of `jellysin/release-helper`, called locally (`uses:
./.github/workflows/build-signed.yml`) by [`.github/workflows/release.yml`](https://github.com/jellysin/release-helper/blob/main/.github/workflows/release.yml)
to build (`make dist` -> `dist/*.tar.gz`), attest (`actions/attest` and
`actions/attest-sbom`), and cosign-sign (`<asset>.sigstore.json`) this repository's own
source releases.

Do not call `jellysin/release-helper/.github/workflows/build-signed.yml@<sha>` from
another repository:

- `actions/publish` and `actions/catalog` verify attestations and Sigstore certificates
  against `<repo>/<signer-workflow>` and
  `https://github.com/<repo>/<signer-workflow>@refs/tags/<tag>` inside the releasing
  repository. A cross-repository `workflow_call` mints an OIDC identity in
  `jellysin/release-helper` instead of `<caller-repo>`, which both commands refuse.
- `plugins.json` and `actions/catalog` import plugin `.zip` releases only, whereas this
  repository's `build-signed.yml` builds source `.tar.gz` archives.

A repository that sets `signer-workflow: .github/workflows/build-signed.yml` (or
`signerWorkflow` in `plugins.json`) must define and call
`./.github/workflows/build-signed.yml` in its own repository on the tag ref.
