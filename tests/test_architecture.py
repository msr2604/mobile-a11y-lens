"""The package's parts and the one-way rules between them.

- `module`: the contract every check follows. It uses nothing else in this package.
- the seven checks (`colors`, `keys`, `layout`, `localization`, `motion`, `screenreader`,
  `words`): each uses the contract and nothing else here. No check knows another, so any
  one can be lifted out with `module.py` and the parts of `journey_core` it names.
- `modules`: the one list of every check, and how one is picked by name.
- edges: `reading` (a walked journey from a run folder), `cli` (the `a11y-lens` command),
  the package's `__init__` and `__main__`.

Apart from `journey_core`, everything here is the standard library. Pillow is optional and
is only ever loaded by name (`importlib`), so a missing Pillow is a check that says so,
never an import that fails.
"""

import ast
import sys
from pathlib import Path

from a11y_lens.modules import ALL

ROOT = Path(__file__).resolve().parents[1] / "src" / "a11y_lens"
PACKAGE, CORE = "a11y_lens", "journey_core"

CHECKS = {"colors", "keys", "layout", "localization", "motion", "screenreader", "words"}

# What each part may use inside this package.
ALLOWED: dict[str, set[str]] = {
    "module": set(),
    **{check: {"module"} for check in CHECKS},
    "modules": CHECKS | {"module"},
    "reading": {"module"},
    "cli": {"__init__", "module", "modules", "reading"},
    "__init__": set(),
    "__main__": {"cli"},
}

# What each part may use of journey_core. A check sees what a screen is, the platform's
# profile and the model interface: never a phone, a journey list or a run folder.
CORE_ALLOWED: dict[str, set[str]] = {
    "module": {"heard", "screen", "platform", "llm"},
    **{check: {"screen", "platform", "llm"} for check in CHECKS},
    "screenreader": {"heard", "screen", "platform", "llm"},
    "modules": {"errors"},
    "reading": {"errors", "record", "screen", "workspace"},
    "cli": {"errors", "heard", "llm", "platform", "screen", "workspace"},
    "__init__": set(),
    "__main__": set(),
}


def _part(path: Path) -> str:
    return path.relative_to(ROOT).with_suffix("").parts[0]


def _imports(path: Path) -> list[str]:
    """Every module a file imports, by its full name ("a11y_lens.module", "json")."""
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            bits = node.module.split(".")
            if len(bits) == 1 and bits[0] in (PACKAGE, CORE):   # `from a11y_lens import x`
                names += [f"{node.module}.{a.name}" for a in node.names]
            else:
                names.append(node.module)
    return names


def _uses(path: Path, package: str) -> set[str]:
    """The parts of `package` a file uses."""
    used = set()
    for name in _imports(path):
        bits = name.split(".")
        if bits[0] != package:
            continue
        here = ROOT if package == PACKAGE else None
        part = bits[1] if len(bits) > 1 else "__init__"
        if here is not None and not ((here / part).is_dir() or (here / f"{part}.py").exists()):
            part = "__init__"                   # a name from the package's __init__
        used.add(part)
    return used


def test_every_part_has_a_rule() -> None:
    parts = {_part(p) for p in ROOT.rglob("*.py")}
    assert parts == set(ALLOWED) == set(CORE_ALLOWED), sorted(parts ^ set(ALLOWED))


def test_parts_use_only_what_they_are_allowed() -> None:
    wrong = []
    for path in sorted(ROOT.rglob("*.py")):
        me = _part(path)
        extra = _uses(path, PACKAGE) - ALLOWED[me] - {me}
        extra_core = _uses(path, CORE) - CORE_ALLOWED[me]
        if extra or extra_core:
            wrong.append(f"{path.relative_to(ROOT)} uses {sorted(extra)} "
                         f"and of journey_core {sorted(extra_core)}")
    assert not wrong, "\n".join(wrong)


def test_every_check_stands_alone() -> None:
    """Any check can be lifted out with the contract, the screen types (and what a real
    screen reader said on a screen), the platform profiles and (where it uses a model) the
    model interface; none knows another check,
    the list of checks, a run folder or the command line."""
    for check in sorted(CHECKS):
        files = list((ROOT / check).rglob("*.py"))
        used = set().union(*(_uses(p, PACKAGE) for p in files)) - {check}
        assert used <= {"module"}, (check, used)
        core = set().union(*(_uses(p, CORE) for p in files))
        assert core <= {"heard", "screen", "llm", "platform"}, (check, core)
    assert _uses(ROOT / "module.py", PACKAGE) == set()
    assert _uses(ROOT / "module.py", CORE) <= {"heard", "screen", "llm", "platform"}


def test_the_package_needs_nothing_outside_the_standard_library_and_journey_core() -> None:
    outside = set()
    for path in ROOT.rglob("*.py"):
        for name in _imports(path):
            top = name.split(".")[0]
            if top not in (PACKAGE, CORE) and top not in sys.stdlib_module_names:
                outside.add(f"{path.relative_to(ROOT)}: {top}")
    assert not outside, sorted(outside)


def test_pillow_is_only_ever_loaded_by_name() -> None:
    """`importlib.import_module("PIL.Image")` inside a function, so the package imports
    without Pillow and the colours check says what it could not measure."""
    for path in ROOT.rglob("*.py"):
        assert not any(n.split(".")[0] == "PIL" for n in _imports(path)), path


def test_no_part_starts_another_program() -> None:
    """The model is started by journey_core (the `claude` command); nothing here starts a
    program of its own, touches a phone or opens a network connection."""
    banned = {"subprocess", "pty", "multiprocessing", "socket", "urllib", "http"}
    for path in ROOT.rglob("*.py"):
        used = {n.split(".")[0] for n in _imports(path)} & banned
        assert not used, (path.relative_to(ROOT), used)


def test_every_folder_says_what_it_takes_gives_and_depends_on() -> None:
    folders = sorted(p for p in ROOT.iterdir() if (p / "__init__.py").exists())
    assert {f.name for f in folders} == CHECKS
    for folder in folders:
        text = (folder / "README.md").read_text(encoding="utf-8")
        for row in ("**Takes in**", "**Gives back**", "**Depends on**"):
            assert row in text, f"{folder.name}/README.md lacks {row}"


def test_every_check_is_on_the_list() -> None:
    homes = {m.judge.__module__.split(".")[1] for m in ALL if m.judge is not None}
    assert homes == CHECKS
