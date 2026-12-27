"""The exact interpreter is pinned once; every setup step reads that file."""

import re
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOT_DOCUMENTS = ("README.md", "CONTRIBUTING.md", "AGENTS.md", "SECURITY.md", "mkdocs.yml")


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

    def test_every_setup_step_reads_the_pin_file(self):
        paths = sorted((ROOT / ".github" / "workflows").glob("*.yml")) + sorted((ROOT / "actions").rglob("*.yml"))
        setups = 0
        for path in paths:
            contents = path.read_text(encoding="utf-8")
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertIsNone(re.search(r"(?m)^\s*python-version\s*:", contents), "literal interpreter pin")
                uses = len(re.findall(r"(?m)^\s*-\s*uses:\s*actions/setup-python@", contents))
                files = re.findall(r"(?m)^\s*python-version-file:\s*(.+?)\s*$", contents)
                self.assertEqual(len(files), uses)
                for target in files:
                    self.assertTrue(target.endswith(".python-version"), target)
                setups += uses
        # A renamed action or moved folder must not turn this into a vacuous pass.
        self.assertEqual(setups, 13)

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
