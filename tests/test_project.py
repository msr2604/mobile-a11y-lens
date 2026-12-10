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
    top = re.search(r"^## (\S+) \((\d{4}-\d\d-\d\d|unreleased)\)", changelog, re.M)
    assert top is not None
    assert top.group(1) == version
    if top.group(2) != "unreleased":                     # the date is set at the release
        assert f"\ndate-released: {top.group(2)}\n" in citation
    # the examples in the README and in the command's own help name this version too
    for example in (ROOT / "README.md", ROOT / "src" / "a11y_lens" / "cli.py"):
        assert f'"a11y_lens": "{version}"' in example.read_text(encoding="utf-8"), example


def test_the_readme_says_early_what_the_results_are_not_evidence_of() -> None:
    top = (ROOT / "README.md").read_text(encoding="utf-8").split("\n## ")[0]
    assert NOTE in " ".join(top.replace("\n> ", " ").split())


def test_no_doc_or_picture_calls_a_clean_verdict_passes() -> None:
    """The verdict is "no problem found". The old word must not come back in what people
    read first: the README, its picture (shown on PyPI) and the other docs. The changelog
    is left out: it says what the word used to be."""
    docs = [ROOT / "README.md", ROOT / "SECURITY.md", ROOT / "CONTRIBUTING.md",
            *ROOT.glob("docs/**/*.md"), *ROOT.glob("docs/**/*.svg"),
            *ROOT.glob("src/a11y_lens/**/README.md")]
    assert ROOT / "docs" / "images" / "how-it-works.svg" in docs
    # "passes, check, fails", "passes · check", or the word right after "verdict"
    old = re.compile(r"\bpasses\b[^a-z]{1,12}\bcheck\b|\bverdict\b[^.\n]{0,40}\bpasses\b",
                     re.I)
    found = [f"{doc.relative_to(ROOT)}: {match.group(0)}" for doc in docs
             for match in old.finditer(doc.read_text(encoding="utf-8"))]
    assert not found, found
    picture = (ROOT / "docs" / "images" / "how-it-works.svg").read_text(encoding="utf-8")
    assert picture.count("no problem found") == 2        # the text, and its description


def test_every_link_in_the_readme_is_a_full_address() -> None:
    """PyPI shows the README too, and a link relative to the repository leads nowhere
    there."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    targets = re.findall(r"\]\(([^)\s]+)\)", readme) + re.findall(
        r"""(?:src|href)=["']([^"']+)""", readme)
    assert targets
    relative = [t for t in targets if not t.startswith("https://")]
    assert not relative, relative


def test_the_source_archive_leaves_the_tests_out() -> None:
    """The tests read tests/data, which a source archive does not pack: shipping the
    test files without it would ship tests that fail."""
    manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8").splitlines()
    assert "prune tests" in manifest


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
