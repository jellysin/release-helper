# Status

## Current state

`jellysin/release-helper` is in active stable `1.7.x` releases (current version in
[`version.txt`](https://github.com/jellysin/release-helper/blob/main/version.txt)). Per
[`SECURITY.md`](https://github.com/jellysin/release-helper/blob/main/SECURITY.md), the
current stable tooling release is supported, and consumers adopt fixes by updating
full-SHA action and workflow pins.

Platform and verification baseline:

- **Jellyfin ABI major:** Jellyfin 12 (`JELLYFIN_ABI_MAJOR = 12` in
  [`jellysin_tooling/common.py`](https://github.com/jellysin/release-helper/blob/main/jellysin_tooling/common.py)).
  CI runs `server-check` with the `floor` fixture against digest-pinned Jellyfin 12.0,
  12.1, 12.2, 12.3, and 12.4 containers and verifies refusal on the `wrong-abi`
  fixture.
- **Runtime footprint:** Build-time and release-time only. Installed Jellyfin plugins
  never import or bundle this repository. Production Python modules use the Python
  standard library only (`requires-python >= 3.15` in
  [`pyproject.toml`](https://github.com/jellysin/release-helper/blob/main/pyproject.toml),
  with the exact CI interpreter pinned in
  [`.python-version`](https://github.com/jellysin/release-helper/blob/main/.python-version)).
- **External tools:** GitHub CLI (`gh`) for provenance verification and GitHub API
  calls, `cosign` for Sigstore bundle verification on `build-signed.yml` releases, and
  Docker for `server-check`.
- **Own release history:** Published releases of this repository are immutable source
  releases attested and cosign-signed by `build-signed.yml`. Releases up to `v1.4.2`
  carry no `.sigstore.json` bundles. Tags `v1.0.0` through `v1.0.3` predate published
  GitHub releases, and tags `v1.4.0`, `v1.4.1`, and `v1.7.1` remain unpublished drafts
  superseded by `v1.4.2` and `v1.7.2`.

## Release sandbox

**Do not install sandbox releases or add the sandbox catalog to Jellyfin.** The
[release sandbox](https://github.com/jellysin/release-helper-sandbox) publishes test data
so maintainers can check the release process on GitHub.

To install a plugin on your Jellyfin server, follow the
[JellySin installation guide](https://jellysin.github.io/repo/get-started/).

Each cycle tests one commit from Release Helper’s main branch. It opens and merges a
release pull request, creates a tag, publishes a test package with a provenance attestation and checks that
the catalog lists it. The [cycle report](https://github.com/jellysin/release-helper/actions/workflows/sandbox-cycle.yml)
flags a failed run or a commit that went untested for two hours.

[Follow a test release](https://github.com/jellysin/release-helper-sandbox/blob/main/docs/sandbox.md)
or [set up your own plugin build](get-started.md).

## Limits

Operational and scope boundaries enforced by the tooling:

- **Jellyfin 12 floor rule:** Only `12.x.y.0` `targetAbi` values are accepted, and all
  declared host-provided `Jellyfin.*` packages must match the exact `x.y.z` floor
  version.
- **Explicit release authorization:** `release-please.yml` never creates tags, drafts,
  or published releases, and unattended release PR merging is not promised. Tagging
  (`prepare`) and publication (`publish`) run as separate steps.
- **GitHub.com workflow context:** `release-please.yml` reads `.python-version` from
  `job.workflow_repository` at `job.workflow_sha`. Callers need read access to the
  helper repository, and GitHub Enterprise Server does not provide those two job
  values.
- **Fallback PR check approval:** When `RELEASE_APP_PRIVATE_KEY` is absent,
  `release-please.yml` falls back to `GITHUB_TOKEN` and dispatches `ci.yml` only.
  Checks from other `pull_request` workflows (such as CodeQL) wait until a user with
  write access clicks **Approve workflows to run**.
- **Production NuGet scope:** Dependency inventories cover the locked .NET production
  restore graph (up to 512 packages, NuGet assets formats 3 and 4). .NET SDK internals,
  the installed Jellyfin server's own full dependency tree, and frontend development
  tools are outside that inventory.
- **Provenance vs. code review:** Valid attestations prove that artifacts came from an
  allowlisted repository, workflow, commit, tag, and GitHub-hosted runner; they do not
  prove source code is harmless. Workflow, dependency, and allowlist changes require
  security review.
- **Immutability:** Uploaded release bytes and listed `manifest.json` versions are
  never replaced. Any fix or changed artifact requires a new SemVer version.

Numeric bounds for package sizes, file counts, catalog batches, and network deadlines
are listed under [Packaging limits](packaging.md#limits) and [Releases](releases.md).

## Roadmap and releases

Planned feature work is batched onto the next minor milestone `next(V) = X.(Y+1).0` and
checked in CI by [`actions/milestone`](actions.md#milestone-check):

- [Milestones](https://github.com/jellysin/release-helper/milestones)
- [GitHub Releases](https://github.com/jellysin/release-helper/releases)
- [Changelog](https://github.com/jellysin/release-helper/blob/main/CHANGELOG.md)
- [Contributing and release contract](https://github.com/jellysin/release-helper/blob/main/CONTRIBUTING.md)
- [Security policy](https://github.com/jellysin/release-helper/blob/main/SECURITY.md)
