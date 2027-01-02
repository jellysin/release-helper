"""Run the reusable workflow's inline programs as the workflow does, against a stand-in gh."""

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent

import yaml

from tests.stub_gh import PENDING, RAW_ERROR_BODY, TAGGED

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "release-please.yml"
RELEASE_AUTOMATION = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "release-automation.yml"
STUB = Path(__file__).with_name("stub_gh.py")
LABELS = "Mark merged release PRs whose tag names their merge commit"
DISPATCH = "Explicitly dispatch release PR checks"
MINT_STEP = "      - name: Mint the release token\n"
PATH_STEP = "      - name: Name the release token path\n"
# Reviewed immutable releases of actions/create-github-app-token. Verify the signed
# commit behind each release tag before adding a new pair to this offline check.
MINT_PINS = (
    "actions/create-github-app-token@64ab729a6294000f5aa4a4bc0b73d1f32bc45510 # v3.3.0",
    "actions/create-github-app-token@acaece7d8da19e4b5d04e168913c70a76932682e # v3.5.0",
)
INTERPRETER = "Refuse an interpreter other than the pinned one"
CHECKOUT = "      - uses: actions/checkout@"
SETUP = "      - uses: actions/setup-python@"
ACTION = "      - uses: googleapis/release-please-action@"
START = "          python3 - <<'PY'\n"
REPO = "jellysin/plugin-lastfm"
MERGE, OTHER, ANNOTATION = "a" * 40, "b" * 40, "c" * 40
BRANCH = "release-please--branches--main--components--plugin"


def source(step, workflow=WORKFLOW):
    """Return the inline program of the named step, exactly as the workflow file carries it."""
    tail = workflow.read_text(encoding="utf-8").split(f"      - name: {step}\n", 1)[1]
    return dedent(tail.split(START, 1)[1].split("          PY\n", 1)[0])


def pull(number=7, version="1.2.3", **changes):
    merged = {"title": f"chore(main): release {version}", "merged": True, "merge_commit_sha": MERGE}
    return str(number), {**merged, "head": {"ref": BRANCH}, "base": {"ref": "main"}, "labels": [PENDING], **changes}


def lightweight(sha=MERGE):
    return {"type": "commit", "sha": sha}


def forge(pulls=(), tags=None, **changes):
    state = {"repo": REPO, "pulls": dict(pulls), "tags": dict(tags or {}), "annotations": {}, "issues": []}
    return {**state, "listing": None, "fail": None, "calls": [], "writes": [], **changes}


@unittest.skipIf(os.name == "nt", "the stand-in gh is a POSIX shell script")
class StepCase(unittest.TestCase):
    step = None
    workflow = WORKFLOW

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="jellysin-workflow-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        gh = self.directory / "gh"
        gh.write_text(f'#!/bin/sh\n"{sys.executable}" "{STUB}" "$@"\n', encoding="utf-8")
        gh.chmod(0o755)

    def execute(self, state, **environment):
        """Run the step's program on standard input; the stand-in is the only command on PATH."""
        path = self.directory / "state.json"
        path.write_text(json.dumps(state), encoding="utf-8")
        environment = {
            "PATH": str(self.directory),
            "GH_STUB_STATE": str(path),
            "GITHUB_REPOSITORY": REPO,
            **environment,
        }
        done = subprocess.run(
            [sys.executable, "-"],
            input=source(self.step, self.workflow),
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        state.update(json.loads(path.read_text(encoding="utf-8")))
        return done

    def passed(self, state, **environment):
        done = self.execute(state, **environment)
        self.assertEqual((0, ""), (done.returncode, done.stderr))
        return done.stdout.splitlines()

    def failed(self, state, message, **environment):
        done = self.execute(state, **environment)
        self.assertNotEqual(0, done.returncode)
        self.assertIn(message, done.stderr)
        self.assertNotIn(RAW_ERROR_BODY, done.stdout + done.stderr.replace("stub gh", ""))
        return done


class ReleaseLabelTests(StepCase):
    step = LABELS

    def labels(self, state, number=7):
        return state["pulls"][str(number)]["labels"]

    def test_tag_on_the_merge_commit_moves_the_label_adding_before_removing(self):
        state = forge([pull()], {"v1.2.3": lightweight()})
        said = self.passed(state)
        self.assertEqual([TAGGED], self.labels(state))
        add = ["--method", "POST", f"repos/{REPO}/issues/7/labels", "--raw-field", f"labels[]={TAGGED}"]
        remove = ["--method", "DELETE", f"repos/{REPO}/issues/7/labels/autorelease%3A%20pending"]
        self.assertEqual([add, remove], state["writes"])
        self.assertEqual(["#7: v1.2.3 names its merge commit, marked tagged"], said)

    def test_annotated_tag_is_followed_to_its_commit(self):
        annotated = {"v1.2.3": {"type": "tag", "sha": ANNOTATION}}
        state = forge([pull()], annotated, annotations={ANNOTATION: lightweight()})
        self.passed(state)
        self.assertEqual([TAGGED], self.labels(state))
        state = forge([pull()], annotated, annotations={ANNOTATION: lightweight(OTHER)})
        self.passed(state)
        self.assertEqual(([PENDING], []), (self.labels(state), state["writes"]))

    def test_tag_on_another_commit_absent_or_only_similar_keeps_the_label(self):
        cases = {
            "another commit": {"v1.2.3": lightweight(OTHER)},
            "absent": {},
            "longer name": {"v1.2.30": lightweight(), "v1.2.3-rc": lightweight()},
            "other version": {"v1.2.4": lightweight()},
            "names a tree": {"v1.2.3": {"type": "tree", "sha": MERGE}},
            "nested annotation": {"v1.2.3": {"type": "tag", "sha": ANNOTATION}},
        }
        for name, tags in cases.items():
            with self.subTest(name=name):
                state = forge([pull()], tags, annotations={ANNOTATION: {"type": "tag", "sha": MERGE}})
                said = self.passed(state)
                self.assertEqual(([PENDING], []), (self.labels(state), state["writes"]))
                self.assertEqual(["#7: label stays, no version tag names its merge commit"], said)

    def test_only_merged_release_pull_requests_into_main_are_touched(self):
        cases = {
            "closed unmerged": {"merged": False},
            "no merge commit": {"merge_commit_sha": None},
            "other base": {"base": {"ref": "release"}},
            "other branch": {"head": {"ref": "feat/release-please--branches--main"}},
            "other title": {"title": "chore(main): release 1.2.3 and more"},
            "component title": {"title": "chore(main): release plugin 1.2.3"},
            "prerelease title": {"title": "chore(main): release 1.2.3-rc.1"},
        }
        for name, changes in cases.items():
            with self.subTest(name=name):
                state = forge([pull(**changes)], {"v1.2.3": lightweight(), "v1.2.3-rc.1": lightweight()})
                self.passed(state)
                self.assertEqual(([PENDING], []), (self.labels(state), state["writes"]))
        untagged = forge([pull(merge_commit_sha=None)])
        self.passed(untagged)
        self.assertEqual(([PENDING], []), (self.labels(untagged), untagged["writes"]))

    def test_each_pull_request_is_judged_alone_and_plain_issues_are_skipped(self):
        pulls = [pull(7), pull(9, "1.3.0", merge_commit_sha=OTHER), pull(11, "1.4.0")]
        state = forge(pulls, {"v1.2.3": lightweight(), "v1.3.0": lightweight()}, issues=[{"number": 5}])
        said = self.passed(state)
        self.assertEqual([[TAGGED], [PENDING], [PENDING]], [self.labels(state, number) for number in (7, 9, 11)])
        self.assertEqual(3, len(said))
        self.assertNotIn(["api", f"repos/{REPO}/pulls/5"], state["calls"])

    def test_nothing_pending_reads_one_listing_and_writes_nothing(self):
        state = forge([pull(labels=[TAGGED])], {"v1.2.3": lightweight()})
        self.assertEqual([], self.passed(state))
        self.assertEqual(1, len(state["calls"]))

    def test_full_pending_page_fails_before_any_write_and_nineteen_are_read(self):
        other = {"title": "docs: not a release"}
        full = forge([pull(number, **other) for number in range(1, 21)])
        self.failed(full, "Unexpected pending release PR listing")
        self.assertEqual(1, len(full["calls"]))
        nineteen = forge([pull(number, **other) for number in range(1, 20)])
        self.assertEqual(19, len(self.passed(nineteen)))
        self.assertEqual(20, len(nineteen["calls"]))

    def test_malformed_listings_fail_before_any_write(self):
        for listing in ({}, [{"ref": "refs/tags/v1.2.3", "object": lightweight()}] * 30):
            with self.subTest(listing=type(listing).__name__):
                state = forge([pull()], {"v1.2.3": lightweight()}, listing=listing)
                self.failed(state, "Unexpected tag listing")
                self.assertEqual([], state["writes"])
        odd = forge([pull()], {"v1.2.3": lightweight()}, issues=[{"number": "7/labels", "pull_request": {}}])
        self.failed(odd, "Unexpected pending release PR listing")
        self.assertEqual(([], 1), (odd["writes"], len(odd["calls"])))

    def test_failed_request_stops_the_step_without_echoing_the_response(self):
        state = forge([pull()], {"v1.2.3": lightweight()}, fail="every")
        self.failed(state, "Release label request failed")
        self.assertEqual(([], 1), (state["writes"], len(state["calls"])))

    def test_failed_addition_keeps_the_pull_request_pending(self):
        tags = {"v1.2.3": lightweight(), "v1.3.0": lightweight()}
        state = forge([pull(), pull(9, "1.3.0")], tags, fail="POST")
        self.failed(state, "Release label request failed")
        self.assertEqual([[PENDING], [PENDING]], [self.labels(state, number) for number in (7, 9)])
        self.assertEqual([], state["writes"])

    def test_failed_removal_stops_and_the_next_run_completes_it(self):
        state = forge([pull()], {"v1.2.3": lightweight()}, fail="DELETE")
        self.failed(state, "Release label request failed")
        self.assertEqual([PENDING, TAGGED], self.labels(state))
        state.update(fail=None, calls=[], writes=[])
        self.passed(state)
        self.assertEqual([TAGGED, TAGGED], self.labels(state))

    def test_oversized_answer_is_refused(self):
        state = forge([pull(title="chore(main): release 1.2.3" + " " * 1_000_000)], {"v1.2.3": lightweight()})
        self.failed(state, f"Release label request failed: GET repos/{REPO}/pulls/7: answer over 1000000 bytes")
        self.assertEqual([], state["writes"])

    def test_refused_label_write_names_the_request_and_its_status(self):
        state = forge([pull()], {"v1.2.3": lightweight()}, fail="POST", status=403)
        self.failed(state, f"Release label request failed: POST repos/{REPO}/issues/7/labels: HTTP 403")
        self.assertEqual([PENDING], self.labels(state))
        state.update(fail="DELETE", status=404, calls=[], writes=[])
        path = f"repos/{REPO}/issues/7/labels/autorelease%3A%20pending"
        self.failed(state, f"Release label request failed: DELETE {path}: HTTP 404")
        self.assertEqual([PENDING, TAGGED], self.labels(state))

    def test_refused_listing_names_the_path_without_its_query(self):
        state = forge([pull()], {"v1.2.3": lightweight()}, fail="every", status=500)
        done = self.failed(state, f"Release label request failed: GET repos/{REPO}/issues: HTTP 500")
        self.assertNotIn("labels=", done.stderr)

    def test_refusal_without_a_status_says_so(self):
        state = forge([pull()], {"v1.2.3": lightweight()}, fail="every", status=None)
        self.failed(state, f"Release label request failed: GET repos/{REPO}/issues: no HTTP status")

    def test_dispatches_prepare_release_for_pending_merged_pr_without_tag(self):
        state = forge([pull()], {})
        said = self.passed(state, PREPARE_RELEASE="true")
        expected_call = [
            "workflow",
            "run",
            "prepare-release.yml",
            "--repo",
            REPO,
            "--ref",
            "main",
            "-f",
            "tag=v1.2.3",
            "-f",
            f"commit={MERGE}",
        ]
        self.assertIn(expected_call, state["calls"])
        self.assertEqual(["#7: v1.2.3 untagged, dispatched prepare-release"], said)
        self.assertEqual([PENDING], self.labels(state))

    def test_does_not_dispatch_when_tag_exists(self):
        state = forge([pull()], {"v1.2.3": lightweight()})
        self.passed(state, PREPARE_RELEASE="true")
        workflow_runs = [c for c in state["calls"] if c[:2] == ["workflow", "run"]]
        self.assertEqual([], workflow_runs)
        self.assertEqual([TAGGED], self.labels(state))

    def test_does_not_dispatch_when_input_false(self):
        state = forge([pull()], {})
        said = self.passed(state, PREPARE_RELEASE="false")
        workflow_runs = [c for c in state["calls"] if c[:2] == ["workflow", "run"]]
        self.assertEqual([], workflow_runs)
        self.assertEqual(["#7: label stays, no version tag names its merge commit"], said)
        self.assertEqual([PENDING], self.labels(state))


class WorkflowShapeTests(unittest.TestCase):
    """Step order, tokens and secrets of the reusable release-please workflow."""

    def test_labels_are_judged_before_release_please_runs_and_checks_are_dispatched_after(self):
        """Labels run before release-please, and checks are explicitly dispatched after it."""
        contents = WORKFLOW.read_text(encoding="utf-8")
        positions = [contents.index(f"      - name: {LABELS}\n"), contents.index(ACTION)]
        dispatch_name = f"      - name: {DISPATCH}\n"
        self.assertEqual(1, contents.count(dispatch_name))
        dispatch_pos = contents.index(dispatch_name)
        positions.append(dispatch_pos)
        self.assertEqual(sorted(positions), positions)
        dispatch_lines = [line.strip() for line in contents[dispatch_pos:].splitlines()]
        self.assertIn("if: env.RELEASE_APP_KEY_SET != 'true'", dispatch_lines)
        self.assertEqual(3, contents.count(START))
        self.assertEqual(1, contents.count("skip-github-release: true"))

    def test_every_external_process_has_a_deadline(self):
        """Every subprocess call in the label and dispatch steps carries a 60 second timeout."""
        for step in (LABELS, DISPATCH):
            with self.subTest(step=step):
                calls = [line for line in source(step).splitlines() if "subprocess.run(" in line]
                self.assertTrue(calls)
                for call in calls:
                    self.assertIn("timeout=60)", call)

    def test_workflow_call_declares_release_app_private_key_optional_secret(self):
        """The reusable workflow declares the release App private key as optional."""
        contents = WORKFLOW.read_text(encoding="utf-8")
        workflow_call = contents.split("workflow_call:\n", 1)[1].split("permissions:\n", 1)[0]
        self.assertIn("secrets:\n", workflow_call)
        secrets_block = workflow_call.split("secrets:\n", 1)[1]
        self.assertIn("RELEASE_APP_PRIVATE_KEY:\n", secrets_block)
        key_lines = [line.strip() for line in secrets_block.split("RELEASE_APP_PRIVATE_KEY:\n", 1)[1].splitlines()]
        self.assertIn("required: false", key_lines)

    def assert_token_steps_in_order(self, contents):
        """Assert mint, path and release-please steps appear in that order; return their offsets."""
        positions = (contents.index(MINT_STEP), contents.index(PATH_STEP), contents.index(ACTION))
        self.assertLess(positions[0], positions[1])
        self.assertLess(positions[1], positions[2])
        return positions

    def test_app_token_step_precedes_release_please_with_pinned_action_and_required_parameters(self):
        """One conditional, pinned mint step precedes release-please and requests only the granted permissions."""
        contents = WORKFLOW.read_text(encoding="utf-8")
        token_step_pos, path_step_pos, release_step_pos = self.assert_token_steps_in_order(contents)

        job_section = contents.split("  release:\n", 1)[1]
        self.assertIn(MINT_STEP, job_section)
        self.assertIn(ACTION, job_section)

        step_lines = self.checked_mint_lines(contents[token_step_pos:path_step_pos])
        self.assertIn("id: app-token", step_lines)
        self.assertIn("if: env.RELEASE_APP_KEY_SET == 'true'", step_lines)
        self.assertIn("client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}", step_lines)
        self.assertIn("private-key: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}", step_lines)
        requested = sorted(line for line in step_lines if line.startswith("permission-"))
        self.assertEqual(["permission-contents: write", "permission-pull-requests: write"], requested)
        self.assertFalse(any(line.startswith("continue-on-error:") for line in step_lines))
        self.assertFalse(any(line.startswith("owner:") for line in step_lines))
        self.assertFalse(any(line.startswith("repositories:") for line in step_lines))

    def checked_mint_lines(self, section):
        """Bind the reviewed pin and its version comment to the named step alone."""
        section = section.partition("\n      - ")[0]
        steps = yaml.safe_load(section)
        self.assertEqual(1, len(steps))
        mint = steps[0]
        self.assertEqual("Mint the release token", mint["name"])
        prefix = "        uses: "
        references = [line.removeprefix(prefix) for line in section.splitlines() if line.startswith(prefix)]
        self.assertEqual(1, len(references))
        self.assertIn(references[0], MINT_PINS)
        self.assertEqual(references[0].partition(" # ")[0], mint.get("uses"))
        return [line.strip() for line in section.splitlines()]

    def test_mint_pin_accepts_reviewed_releases(self):
        """Both the installed release and its reviewed update pass."""
        for pin in MINT_PINS:
            with self.subTest(pin=pin):
                section = f"{MINT_STEP}        uses: {pin}\n"
                self.checked_mint_lines(section)
                self.checked_mint_lines(section + "      - name: Other\n        run: echo ok\n")

    def test_mint_pin_rejects_invalid_action_references(self):
        """Reject unknown commits, malformed versions and mismatched release pairs."""
        action, version = MINT_PINS[0].split(" # ")
        owner, sha = action.split("@")
        for pin in (
            f"{owner}@v3",
            f"{owner}@{sha[:-1]} # {version}",
            action,
            action.replace("actions/", "evil/") + f" # {version}",
            f"{owner}@{sha.upper()} # {version}",
            f"{owner}@{sha}a # {version}",
            f"{owner}@{'a' * 40} # {version}",
            f"{action} # {MINT_PINS[1].split(' # ')[1]}",
            f"{action} # v03.3.0",
            f"{action} # v３.3.0",
        ):
            with self.subTest(pin=pin), self.assertRaises(AssertionError):
                self.checked_mint_lines(f"{MINT_STEP}        uses: {pin}\n")

    def test_intervening_step_cannot_supply_the_mint_pin(self):
        """Another step using the reviewed action cannot validate an unpinned mint."""
        section = f"{MINT_STEP}        uses: actions/create-github-app-token@v3\n"
        with self.assertRaises(AssertionError):
            self.checked_mint_lines(section + f"      - name: Other\n        uses: {MINT_PINS[0]}\n")

    def test_path_step_announces_token_source_before_release_please(self):
        """A bounded shell step announces whether the App token or fallback is used."""
        contents = WORKFLOW.read_text(encoding="utf-8")
        token_step_pos, path_step_pos, release_step_pos = self.assert_token_steps_in_order(contents)

        path_lines = [line.strip() for line in contents[path_step_pos:release_step_pos].splitlines()]
        self.assertIn("timeout-minutes: 1", path_lines)
        self.assertIn("RELEASE_APP_TOKEN_SET: ${{ steps.app-token.outputs.token != '' }}", path_lines)
        program = dedent(contents[path_step_pos:release_step_pos].split("run: |\n", 1)[1])
        bash = shutil.which("bash", path=os.defpath)
        self.assertIsNotNone(bash, "The release step requires a system Bash")
        for token, key, status, message in (
            ("true", "true", 0, "release token: GitHub App installation token"),
            ("false", "true", 1, "::error title=release token::the app key was passed and gave no token"),
            (
                "false",
                "false",
                0,
                "release token: GITHUB_TOKEN fallback, release pull request checks do not start by themselves",
            ),
        ):
            with self.subTest(token=token, key=key):
                result = subprocess.run(
                    [bash, "--noprofile", "--norc", "-eu", "-s"],
                    input=program,
                    env={"RELEASE_APP_TOKEN_SET": token, "RELEASE_APP_KEY_PASSED": key},
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                self.assertEqual(status, result.returncode)
                self.assertEqual(f"{message}\n", result.stdout)
                self.assertEqual("", result.stderr)

    def test_release_please_uses_app_token_and_falls_back_to_github_token(self):
        """release-please takes the minted token or falls back to github.token."""
        contents = WORKFLOW.read_text(encoding="utf-8")
        release_section = contents[contents.index(ACTION) :]
        release_lines = [line.strip() for line in release_section.splitlines() if line.strip()]
        self.assertIn("token: ${{ steps.app-token.outputs.token || github.token }}", release_lines)
        self.assertNotIn("secrets.GITHUB_TOKEN", release_section)

    def test_release_automation_passes_release_app_private_key_secret(self):
        """The repository caller passes the release App private key by name."""
        contents = RELEASE_AUTOMATION.read_text(encoding="utf-8")
        self.assertIn("secrets:\n", contents)
        secrets_block = contents.split("secrets:\n", 1)[1]
        lines = [line.strip() for line in secrets_block.splitlines() if line.strip()]
        self.assertIn("RELEASE_APP_PRIVATE_KEY: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}", lines)


class InterpreterPinTests(unittest.TestCase):
    def judge(self, pinned):
        """Run the guard as the workflow does, beside the pin file its checkout step leaves."""
        with tempfile.TemporaryDirectory(prefix="jellysin-workflow-") as directory:
            if pinned is not None:
                target = Path(directory) / ".release-helper" / ".python-version"
                target.parent.mkdir()
                target.write_text(f"{pinned}\n", encoding="utf-8")
            return subprocess.run(
                [sys.executable, "-"],
                input=source(INTERPRETER),
                cwd=directory,
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )

    def test_the_pinned_interpreter_passes(self):
        done = self.judge(platform.python_version())
        self.assertEqual((0, ""), (done.returncode, done.stderr))
        self.assertEqual(f"python3 is the pinned {platform.python_version()}\n", done.stdout)

    def test_any_other_interpreter_is_refused(self):
        major, minor, patch = platform.python_version_tuple()
        # The runner image's own interpreter, the next patch release, and a prefix of the pin.
        for pinned in ("3.12.3", f"{major}.{minor}.{int(patch) + 1}", f"{major}.{minor}"):
            with self.subTest(pinned=pinned):
                done = self.judge(pinned)
                self.assertEqual(1, done.returncode)
                self.assertEqual(f"python3 is {platform.python_version()}, the pin is {pinned}\n", done.stderr)

    def test_a_missing_pin_file_is_refused(self):
        done = self.judge(None)
        self.assertNotEqual(0, done.returncode)
        self.assertIn("FileNotFoundError", done.stderr)

    def test_the_pin_is_read_from_the_workflow_commit_before_any_program_runs(self):
        contents = WORKFLOW.read_text(encoding="utf-8")
        positions = [contents.index(CHECKOUT), contents.index(SETUP)]
        positions += [contents.index(f"      - name: {INTERPRETER}\n"), contents.index(START)]
        positions.append(contents.index(f"      - name: {LABELS}\n"))
        self.assertEqual(sorted(positions), positions)
        self.assertEqual((1, 1), (contents.count(CHECKOUT), contents.count(SETUP)))
        checkout = contents[positions[0] : positions[1]].splitlines()[2:]
        self.assertEqual(
            [
                "repository: ${{ job.workflow_repository }}",
                "ref: ${{ job.workflow_sha }}",
                "sparse-checkout: .python-version",
                "sparse-checkout-cone-mode: false",
                "path: .release-helper",
                "persist-credentials: false",
            ],
            [line.strip() for line in checkout],
        )
        setup = contents[positions[1] : positions[2]].splitlines()[2:]
        self.assertEqual(["python-version-file: .release-helper/.python-version"], [line.strip() for line in setup])
