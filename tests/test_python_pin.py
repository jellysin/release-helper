"""Guard the interpreter paths and the shared tooling checkout used by Pages."""

import tempfile
import tomllib
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ROOT_DOCUMENTS = ("README.md", "CONTRIBUTING.md", "AGENTS.md", "SECURITY.md", "mkdocs.yml")
ACTIONS = ("catalog", "check", "milestone", "package", "package-source", "prepare", "publish", "server-check")
SETUP_PINS = {
    ".github/workflows/build-signed.yml": ".python-version",
    ".github/workflows/ci.yml": ".python-version",
    ".github/workflows/pages.yml": ".python-version",
    ".github/workflows/sandbox-cycle.yml": ".python-version",
    ".github/workflows/release-please.yml": ".release-helper/.python-version",
    **{f"actions/{name}/action.yml": "${{ github.action_path }}/../../.python-version" for name in ACTIONS},
}


def tracked_documents(root, minimum_docs=8):
    """Return root documents, site configuration, and every markdown page under docs/."""
    docs = sorted((root / "docs").rglob("*.md"))
    if len(docs) < minimum_docs:
        raise AssertionError(f"expected at least {minimum_docs} docs markdown files, found {len(docs)}")
    return [*(root / name for name in ROOT_DOCUMENTS), *docs]


class PythonPinTests(unittest.TestCase):
    """Verify the single .python-version pin across workflows, actions, and documentation."""

    def assert_documents_omit_pin(self, root, version, minimum_docs=8):
        """Fail if any guarded root document, mkdocs.yml, or docs markdown file repeats version."""
        for path in tracked_documents(root, minimum_docs=minimum_docs):
            relative = path.relative_to(root).as_posix()
            self.assertNotIn(version, path.read_text(encoding="utf-8"), f"{relative} repeats the pin")

    def test_pin_file_holds_one_exact_version(self):
        self.assertRegex((ROOT / ".python-version").read_text(encoding="utf-8"), r"\A\d+\.\d+\.\d+\n\Z")

    def setup_inputs(self, source):
        """Collect setup-python inputs and reject literal or misplaced pins."""
        document = yaml.safe_load((ROOT / source).read_text(encoding="utf-8"))
        jobs = [document["runs"]] if source.startswith("actions/") else document["jobs"].values()
        setups = []
        for job in jobs:
            for step in job.get("steps", []):
                inputs = step.get("with", {})
                self.assertNotIn("python-version", inputs, "literal interpreter pin")
                if step.get("uses", "").startswith("actions/setup-python@"):
                    setups.append(inputs)
                else:
                    self.assertNotIn("python-version-file", inputs, "pin outside setup-python")
        return setups

    def assert_setup_pins(self, source, setups):
        """Check each setup step against the checkout that owns its interpreter pin."""
        targets = [inputs.get("python-version-file") for inputs in setups]
        expected = [SETUP_PINS[source]] if source in SETUP_PINS else []
        self.assertEqual(targets, expected, f"{source} must read the exact pin path")

    def test_every_setup_step_reads_the_pin_file(self):
        """Require one setup per reviewed source and reject unreviewed setup steps."""
        patterns = (".github/workflows/*.yml", ".github/workflows/*.yaml", "actions/**/*.yml", "actions/**/*.yaml")
        sources = {path.relative_to(ROOT).as_posix() for pattern in patterns for path in ROOT.glob(pattern)}
        self.assertEqual(SETUP_PINS.keys() - sources, set(), "missing setup sources")
        for source in sorted(sources):
            with self.subTest(source=source):
                self.assert_setup_pins(source, self.setup_inputs(source))

    def test_planted_suffix_matches_are_refused(self):
        """Reject nonexistent paths and caller pins even when the filename matches."""
        for source, expected in SETUP_PINS.items():
            setups = self.setup_inputs(source)
            self.assert_setup_pins(source, setups)
            wrong = "${{ inputs.directory }}/.python-version" if expected == ".python-version" else ".python-version"
            for target in ("missing/.python-version", wrong):
                setups[0]["python-version-file"] = target
                with self.subTest(source=source, target=target), self.assertRaisesRegex(AssertionError, "exact pin"):
                    self.assert_setup_pins(source, setups)

    def test_documents_do_not_repeat_the_version(self):
        """Ensure root documents, mkdocs.yml, and docs/**/*.md never hardcode the exact patch pin."""
        version = (ROOT / ".python-version").read_text(encoding="utf-8").strip()
        self.assert_documents_omit_pin(ROOT, version)

    def test_planted_pin_in_docs_or_site_config_is_refused(self):
        """Refuse a planted interpreter pin in root docs, mkdocs.yml, or nested docs pages."""
        version = (ROOT / ".python-version").read_text(encoding="utf-8").strip()
        targets = (*ROOT_DOCUMENTS, "docs/get-started.md", "docs/adr/README.md")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in targets:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("Supported Python runtimes start at >=3.15.\n", encoding="utf-8")
            with self.assertRaisesRegex(AssertionError, "expected at least 8 docs markdown files"):
                self.assert_documents_omit_pin(root, version)
            self.assert_documents_omit_pin(root, version, minimum_docs=2)
            for planted in ("README.md", "mkdocs.yml", "docs/get-started.md", "docs/adr/README.md"):
                path = root / planted
                path.write_text(f"Pinned to Python {version}.\n", encoding="utf-8")
                with self.subTest(planted=planted), self.assertRaisesRegex(AssertionError, "repeats the pin"):
                    self.assert_documents_omit_pin(root, version, minimum_docs=2)
                path.write_text("Supported Python runtimes start at >=3.15.\n", encoding="utf-8")

    def test_supported_runtimes_start_at_the_tested_minor(self):
        # CI runs only the pinned interpreter, so the declared floor is that minor, not an untested older one.
        with (ROOT / "pyproject.toml").open("rb") as stream:
            project = tomllib.load(stream)
        major, minor, _ = (ROOT / ".python-version").read_text(encoding="utf-8").strip().split(".")
        self.assertEqual(project["project"]["requires-python"], f">={major}.{minor}")


class PagesPinTests(unittest.TestCase):
    """Keep the site dependency lock and checker on the reviewed shared tooling commit."""

    WORKFLOW = ROOT / ".github/workflows/pages.yml"
    TOOLING_REF = "4135ba14a0112c0fcdd3da20435e50d5b64f4728"

    def assert_checker_checkout(self, contents):
        """Match the checkout supplying build/site-check, ignoring the project checkout."""
        steps = yaml.safe_load(contents)["jobs"]["build"]["steps"]
        checkouts = [step.get("with", {}) for step in steps if step.get("uses", "").startswith("actions/checkout@")]
        sources = [
            (item.get("repository"), item.get("ref")) for item in checkouts if item.get("path") == "build/site-check"
        ]
        self.assertEqual(sources, [("jellysin/plugin-lastfm", self.TOOLING_REF)], "unexpected Pages checker checkout")

    def test_pages_uses_shared_tooling_pin(self):
        """Check the Pages workflow's actual checkout inputs."""
        self.assert_checker_checkout(self.WORKFLOW.read_text(encoding="utf-8"))

    def test_planted_checker_ref_drift_is_refused(self):
        """A different full SHA must fail even if the expected SHA appears elsewhere."""
        contents = self.WORKFLOW.read_text(encoding="utf-8")
        planted = contents.replace(self.TOOLING_REF, "a" * 40)
        with self.assertRaisesRegex(AssertionError, "unexpected Pages checker checkout"):
            self.assert_checker_checkout(f"# {self.TOOLING_REF}\n{planted}")
