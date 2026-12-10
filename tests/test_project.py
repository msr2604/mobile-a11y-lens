"""The project's own files agree with each other: one version everywhere, and every link
in the docs to a file of this repository points at a file that exists."""

import re
from pathlib import Path

import a11y_lens
from a11y_lens.cli import NOTE

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/msr2604/mobile-a11y-lens"


def test_the_version_is_the_same_everywhere() -> None:
    version = a11y_lens.__version__
    citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert f"\nversion: {version}\n" in citation
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    top = re.search(r"^## (\S+) \((\d{4}-\d\d-\d\d)\)", changelog, re.M)
    assert top is not None
    assert top.group(1) == version
    assert f"\ndate-released: {top.group(2)}\n" in citation


def test_the_readme_says_early_what_the_results_are_not_evidence_of() -> None:
    top = (ROOT / "README.md").read_text(encoding="utf-8").split("\n## ")[0]
    assert NOTE in " ".join(top.replace("\n> ", " ").split())


def test_links_into_the_repository_point_at_files_that_exist() -> None:
    docs = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "docs" / "SIMILAR.md",
            *ROOT.glob("src/a11y_lens/*/README.md")]
    pattern = re.compile(re.escape(REPO) + r"/(?:blob|tree)/main/([^)\s#]+)"
                         r"|raw\.githubusercontent\.com/msr2604/mobile-a11y-lens/main/([^)\s]+)")
    missing = []
    for doc in docs:
        for match in pattern.finditer(doc.read_text(encoding="utf-8")):
            target = match.group(1) or match.group(2)
            if not (ROOT / target).exists():
                missing.append(f"{doc.name}: {target}")
    assert not missing, missing


def test_every_folder_readme_names_only_files_that_exist() -> None:
    package = ROOT / "src" / "a11y_lens"
    for readme in package.glob("*/README.md"):
        for name in re.findall(r"`([\w/]+\.py)`", readme.read_text(encoding="utf-8")):
            assert (readme.parent / name).exists() or (package / name).exists(), (readme, name)
