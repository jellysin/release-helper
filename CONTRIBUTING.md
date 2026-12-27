# Contributing

Develop on a feature branch from main and submit a pull request with a Conventional
Commit title. Squash merging keeps release notes attributable to reviewed changes.
Required checks are strict: a pull request merges only when its branch contains the
current base.

## Validate locally

Use the Python version pinned in `.python-version`; CI and the composite actions read
that file. The reusable workflow reads it from its own commit and refuses any other
`python3` before its standard-library programs run. Production code supports Python
3.15 and newer, the minor CI tests, and needs no pip installation. Development dependencies are pinned and
hash checked. `make bootstrap` installs them into `.venv` with `--require-hashes`; `make verify-all`
uses that environment and fails, naming `make bootstrap`, when `.venv` is missing or older than
`requirements-dev.txt`. The commands it runs, with `.venv/bin/python` as `python`:

```sh
make bootstrap
python -m ruff check .
python -m ruff format --check .
python -m coverage run -m unittest discover -s tests
python -m coverage report
python tools.py check-policy
actionlint
```

`make verify-all` runs these commands and the governance checks (agent context, text
register, audit, and an offline run of the release-context audit). The release pull request
runs that audit online with live workflow run health: the governance job holds a job-scoped
`actions: read` permission and passes `GH_TOKEN` to its audit step only.
`release-audit-replay` runs `tests/release_audit_replay.py`, which plants missing release
evidence in a temporary worktree and checks the exit code and finding of the offline audit
in both the default and the release context. The governance targets run the Praetor engine
that `PRAETOR_REF` in `.github/workflows/ci.yml` pins; `.config/lefthook/engine.sh` installs it with Go on
first use, and the Git hooks call the same launcher.

The tests need `actionlint` on `PATH` and fail without it. `.github/actionlint.yaml`
holds the one workflow-lint exception: `actionlint` 1.7.12 does not know the documented
`job.workflow_repository` and `job.workflow_sha` values (rhysd/actionlint#707).
`tests/test_workflow_lint_exceptions.py` fails after 2027-01-09 and as soon as
`actionlint` accepts `release-please.yml` without the entry; remove the file then.

Coverage must reach 85%, including branches. Tests use two plugin identities and
temporary directories; they do not publish releases. Record unavailable validation.

The unit tests of `server-check` run against a stand-in server and a stand-in container
runtime and start no container. The proof on a real Jellyfin server is two steps of the
`CI` job: the `floor` fixture must pass, and the `wrong-abi` fixture must fail with
exit status 1 and its `does not offer` line. A change of `SERVER_IMAGE` is reviewed
like a dependency update, tag and digest together; those two steps run it before merge.

`pyproject.toml` declares supported runtimes (`>=3.15`, the minor of the pin; tests/test_python_pin.py holds the two equal); `.python-version` pins the
exact CI interpreter. Renovate's [PEP 621 manager](https://docs.renovatebot.com/modules/manager/pep621/#dependency-types)
identifies the former as `requires-python`. Its scoped
[`widen` strategy](https://docs.renovatebot.com/modules/versioning/pep440/#rangesconstraints)
keeps that compatibility range rather than pinning it to a single Python patch.
Exact CI interpreter and dependency updates remain enabled and require PR review.
Raise the supported minimum deliberately when production code requires it.

`JELLYFIN_ABI_MAJOR` in `jellysin_tooling/common.py` is the only place that names the
supported Jellyfin major. A new major changes that constant, the fixtures and the
documentation in one pull request; no validator carries its own copy. The floor rule
(server references equal to the release in `targetAbi`) has one implementation,
`inventory.require_floor`; a plugin that needs a looser rule asks for a named option
of that check and keeps no private variant.

## Release contract

Release-please collects conventional commits in release PRs and maintains proposed
versions and changelogs. The shared workflow sets `skip-github-release: true` and
opens release PRs with the release GitHub App token (README, release PR preparation),
so their CI starts from `pull_request` events without a dispatch.
A main merge can open or update a release PR. The release-please step cannot create a
tag, draft or published release. When `prepare-release` is enabled, the workflow can
dispatch `prepare-release.yml` for an untagged merged release PR. Merging the release
PR updates version files and changelogs. The reusable workflow has no publication
inputs or tag output.

Release cadence batches features on the open milestone next(V), where V is the manifest
version. The release PR waits until that milestone is closed (or carries the label
`release-ready` for a patch or an exception). After the release merges and tags, the
next milestone is titled next(V), keeping one minor per milestone rather than per feature.

A merged release PR keeps its `autorelease: pending` label until its version tag
exists, and release-please opens no further release PR while it does. The first step
of the reusable workflow moves the label to `autorelease: tagged` when the tag
`v<version>` names the PR's merge commit; never move it by hand for a tag that sits
elsewhere. The step's program is tested from the workflow file itself
(`tests/test_release_pr_workflow.py`); a change to it needs the case it refuses.

Publication is a separate, explicitly authorized operation. Tags use stable
three-part SemVer. Consumers pin Actions or reusable workflows to a full commit SHA
and annotate released versions for Renovate. The shared PR workflow does not
create those tags or dispatch publication workflows.

Preparation is the step between: `prepare`, dispatched manually from
`prepare-release.yml` on `main`, creates the exact tag on an approved main commit and
one unpublished draft. It checks tag, commit, version file and remote state before the
first write, creates only what is missing, and leaves an existing draft untouched. It
requires job-scoped `contents: write` and `pull-requests: read` permissions to create
the tag and draft and check the commit's merged release PR. Dispatching `release.yml`
also requires job-scoped `actions: write`. Preparation takes the created draft from
the answer of its own write, since the release listing can
lag behind a creation by seconds. A
published or immutable release with the tag, or the tag on another commit, is a
conflict that needs a new version. Every write of the command has a test that proves
the refusal happens first; a new write needs the same proof.

This repository publishes its own immutable source releases through the same split
contract. `release-please-config.json` sets `skip-github-release: true`, and
`release-automation.yml` calls `release-please.yml` with `prepare-release: true`.
When a release PR merges to `main`, `release-automation.yml` sees the untagged
`autorelease: pending` merge commit and dispatches `prepare-release.yml` on `main`
(a maintainer can also dispatch `prepare-release.yml` manually with `tag` and
`commit`). `prepare-release.yml` runs `./actions/prepare` with
`changelog-path: CHANGELOG.md` to create the exact tag and one unpublished draft,
then dispatches `release.yml` on the new tag ref. `release.yml` runs `ci.yml`, calls
`build-signed.yml` (`make dist`, GitHub attestations, and `cosign` `.sigstore.json`
bundles), and publishes through `./actions/publish` with `kind: source` and
`signer-workflow: .github/workflows/build-signed.yml`. `--skip-tagged`
(`skip-tagged: 'true'`) remains available on `prepare` for repositories where another
writer may already have created the tag on the approved commit. Tags `v1.0.0` to
`v1.0.3` mark the commits that recorded those versions; no release was published for
them.

When publication is authorized, the publisher requires `release.yml` to run **on
the exact tag ref** with an existing draft. Checking out a tag from a main-triggered
workflow does not change the OIDC source identity. Publication validates the exact
tag commit, attests every artifact, verifies existing bytes, uploads missing draft
assets, rechecks the complete draft, then publishes. Retry on the same tag. A
fresh Release run after partial publication keeps already uploaded signature bundles
once their structure, artifact digest and cosign verification against the exact signer
workflow and tag pass. Their signed artifacts must be byte-identical to uploaded
artifacts or still await upload. Other mismatches need a new version; an incomplete
published release is never repaired. See
[`release.reconcile_assets`](jellysin_tooling/release.py) and the retry cases in
[`tests/test_release.py`](tests/test_release.py).
Only expected zero-byte `starter` assets in a freshly revalidated draft may be
deleted during failed-upload recovery. A changed or uploaded asset stops recovery.

If an original tag already has verified attestations but its publisher cannot
finish, a reviewed `recover-release.yml` may opt into `verified-tag-recovery`.
Dispatch that workflow from `main`; retain the actual GitHub context variables and
check out the exact original tag with full history and fetched `origin/main`.
Its source must be an ancestor of both the workflow's immutable commit and
`origin/main`. Rebuild reproducibly and verify the original artifact attestations;
do not re-attest recovery builds or change the tag. Grant only repository-scoped
contents writes for publication, with no attestation or OIDC write permissions.
The publisher independently enforces this context, all original provenance checks,
and numeric release identity. A vanished draft requires investigation, not a
replacement selected by tag.

The release App token opens release PRs only; every other step uses the calling
repository's GITHUB_TOKEN. Plugin repository updates run in `jellysin/repo`, which opens its own PR.
No cross-repository write token, runtime package, or installed plugin dependency
is required.

Workflow defaults are read-only. Writes belong to the narrow jobs that need them.
Do not fabricate checks or weaken protection.

## Security release procedure

Reports arrive privately through the route in [SECURITY.md](SECURITY.md). The fix is
prepared in private and published as a new patch version, and then the advisory is
published. Advisories and CVE requests are maintainer acts in the GitHub interface; no
workflow writes them.

1. Accept the reported draft advisory, or
   [create a draft repository advisory](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/fix-reported-vulnerabilities/create-repository-advisory)
   for a finding of your own. Add reviewers as advisory collaborators.
2. Develop and review the fix in the advisory's
   [temporary private fork](https://docs.github.com/en/code-security/tutorials/fix-reported-vulnerabilities/collaborate-in-a-fork).
   Status checks and CI integrations do not run there, so run `make verify-all`
   locally and record the result in the advisory. The fix comes with the case it
   refuses, as every change here does.
3. Do not use the advisory's merge button: GitHub does not enforce branch protection
   for that merge. Push the reviewed commits to a branch of this repository and open a
   pull request with a `fix:` title. It merges like any other change: strict required
   checks, a signed squash merge at CLEAN. The fix is public from this point on, so
   finish the next two steps without a pause.
4. Release the patch version through the [Release contract](#release-contract). Give
   the release PR the `release-ready` label so that it does not wait for the milestone.
   Merging the release PR triggers `release-automation.yml`, `prepare-release.yml`,
   and `release.yml` (or dispatch `prepare-release.yml` manually on `main` if needed).
   A published asset is never replaced; a fix that needs another change gets another
   version.
5. In the advisory, set the affected range (`< X.Y.Z`) and the patched version `X.Y.Z`,
   name the fixed commit SHA, and either
   [request a CVE or publish](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/fix-reported-vulnerabilities/publish-repository-advisory).
   Publishing deletes the temporary private fork.
6. Consumers pin the reusable workflow and actions to a full commit SHA. They receive
   the fixed commit as a Renovate update and can compare it with the SHA in the
   advisory before they merge it.
