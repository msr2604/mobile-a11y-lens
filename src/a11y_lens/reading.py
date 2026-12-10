"""One walked journey read back from a run folder, as a check's input (`Walked`).

A walk leaves a run folder behind (`journey_core.workspace.RunSpace`):

    <run>/steps.jsonl          one line per move: the screen's name, the move, its files
    <run>/shots/0001.png       each step's screenshot
    <run>/shots/0001.json      each step's elements (`journey_core.screen.screen_to_dict`)
    <run>/shots/0001.probe.json   what the walk's probes found there, when they ran
    <run>/run.json             the run itself: its platform, the theme it asked for
    <run>/walk.json            in a walk made for checks: how each journey ended

How a journey ended is read from `walk.json`, or else from the journey list two folders up
(`<app>/book.json`, the run being `<app>/runs/<run>`). When neither says, the caller must.

What this does not do, on purpose:

- It reads each step as the walk itself saw it. Pictures captured along the route another
  way (dark mode, larger text, another language: `shots/0001.dark.png`) are not read, so
  point it at the run folder of a walk made that way instead.
- It reads one walk. The light walk of the same journey (`Walked.reference`, which a few
  checks compare with) is not looked for, so those checks judge without it and say so.

Takes in:   a run folder and a journey id
Gives back: a `Walked`, the journeys a run walked, the platform and the kind of walk
Depends on: a11y_lens.module; journey_core.record, .workspace, .screen, .errors
"""

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from journey_core.errors import ConfigError
from journey_core.record import read_probe, read_steps, read_tree
from journey_core.screen import Observation, kind_of
from journey_core.workspace import AppSpace, RunSpace

from a11y_lens.module import LIGHT, Step, Walked

# Runs made before a step kept what it typed say it only in the step's words:
# `type "Jupiter" in "Search Wikipedia" and search`. Those words cut a long text short, so
# a text that fills them to the limit is not trusted.
TYPED = re.compile(r'type "(.*)" in ')
WORDS_LIMIT = 40
ENDS = ("completed", "unverified", "blocked", "partial", "not_found")


def journey_ids(run: RunSpace) -> list[str]:
    """The journeys a run walked, in the order it first walked them."""
    return list(dict.fromkeys(str(s["journey_id"]) for s in read_steps(run)
                              if s.get("journey_id")))


def platform_of(run: RunSpace) -> str:
    """The platform the run was walked on, as the run recorded it ("" when it did not)."""
    return str(_json(run.meta).get("platform", ""))


def walk_of(run: RunSpace) -> str:
    """The kind of walk the run is, as it recorded it: "dark", "large-text", "motion",
    "by-ear", "language=fr". An ordinary walk records none: it is the light one."""
    extra = _json(run.meta).get("extra")
    kind = extra.get("walk") if isinstance(extra, dict) else None
    return kind if isinstance(kind, str) and kind else LIGHT


def ended_of(run: RunSpace, journey_id: str) -> dict[str, Any] | None:
    """How the walk of one journey ended: its status, outcome and what stopped it. From the
    run's own `walk.json`, else from the journey list of the app the run belongs to. None
    when neither says."""
    own = _json(run.walk_ended).get("journeys", {})
    if isinstance(own, dict) and isinstance(own.get(journey_id), dict):
        return dict(own[journey_id])
    listed = _listed(run).get(journey_id)
    return listed if listed is not None and listed.get("status") else None


def read_walked(run: RunSpace, journey_id: str, walk: str = LIGHT,
                options: Mapping[str, str] | None = None,
                ended: Mapping[str, Any] | None = None) -> Walked:
    """One journey of a run as a check's input. `walk`: the kind of walk the run is ("light",
    "dark", "large-text"...), `options` what it was made with ({"language": "fr"}).
    `ended`: how it ended, when the run's own records do not say (`ended_of`).

    Raises ConfigError when the run has no steps for this journey, or nothing says how its
    walk ended."""
    if not run.root.is_dir():
        raise ConfigError(f"{run.root} is not a folder")
    steps = [s for s in read_steps(run) if s.get("journey_id") == journey_id]
    if not steps:
        known = ", ".join(journey_ids(run)) or "none"
        raise ConfigError(f"{run.root.name} has no steps of journey {journey_id!r}; "
                          f"it walked: {known}")
    how = dict(ended) if ended is not None else ended_of(run, journey_id)
    if how is None:
        raise ConfigError(f"how journey {journey_id!r} ended is not recorded in "
                          f"{run.root} (no walk.json, no book.json beside it): "
                          "say it with --ended, for example --ended completed")
    about = _listed(run).get(journey_id, {})
    probed = _probed(run)
    wanted, seen = _theme(run)
    return Walked(
        id=journey_id, name=str(about.get("name") or journey_id),
        goal=str(about.get("goal", "")), done_when=str(about.get("done_when", "")),
        steps=tuple(_step(run, s, probed) for s in steps),
        ended=str(how.get("status", "")),
        outcome=str(how.get("check") or how.get("outcome", "")),
        stopped_by=str(how.get("stopped_by", "")), walk=walk, options=dict(options or {}),
        theme=wanted, theme_seen=seen)


def _step(run: RunSpace, s: dict[str, Any], probed: dict[str, dict[str, Any]]) -> Step:
    """One step as the walk saw it, with what it did."""
    screen = read_tree(run, str(s.get("tree", "")))
    shot = inside(run.root, str(s.get("shot") or ""))
    return Step(
        name=str(s.get("screen", "")), screen=screen,
        picture=shot.read_bytes if shot is not None and shot.is_file() else None,
        kind=str(s.get("kind", "")), target=whole(s.get("target"), -1),
        action=str(s.get("action", "")), done=bool(s.get("done")),
        text=typed(s), submit=submitted(s), direction=direction(s),
        replayed=bool(s.get("replayed")), probed=_probes(run, s, screen, probed))


def inside(root: Path, file: str) -> Path | None:
    """`file` in the run folder, or None for a path that leads out of it (`../`, an absolute
    path, a link): a screenshot named in a step log is never read from elsewhere, nor sent
    to the model."""
    if not file:
        return None
    path = (root / file).resolve()
    return path if path.is_relative_to(root.resolve()) else None


def whole(value: Any, default: int) -> int:
    """`value` as a whole number, or `default` when it is missing, null or not a number
    (a damaged line is read as far as it can be, never a crash)."""
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value)
    return default


def typed(step: Mapping[str, Any]) -> str:
    """What a step typed: kept with the step, or, in a run from before that, read from its
    words when they did not cut it short."""
    if "text" in step or step.get("kind") != "type":
        return str(step.get("text", ""))
    found = TYPED.match(str(step.get("action", "")))
    text = found.group(1) if found else ""
    return text if len(text) < WORDS_LIMIT else ""


def submitted(step: Mapping[str, Any]) -> bool:
    """Whether a step that typed also pressed Enter."""
    if "submit" in step:
        return bool(step["submit"])
    return step.get("kind") == "type" and str(step.get("action", "")).endswith(" and search")


def direction(step: Mapping[str, Any]) -> str:
    """Which way a step scrolled ("" for a step that did not scroll)."""
    if "direction" in step or step.get("kind") != "scroll":
        return str(step.get("direction", ""))
    return str(step.get("action", "")).rsplit(" ", 1)[-1]


def _probes(run: RunSpace, s: Mapping[str, Any], screen: Observation | None,
            probed: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """What the walk's probes found at this step. A step that was watched keeps its own
    record; one that was not takes what was found the first time its kind of screen was
    watched, which may be in an earlier journey of the same run."""
    own = read_probe(run, str(s.get("probe", "")))
    if own or screen is None:
        return own
    return probed.get(kind_of(screen.elements), {})


def _probed(run: RunSpace) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for s in read_steps(run):
        data = read_probe(run, str(s.get("probe", "")))
        tree = read_tree(run, str(s.get("tree", ""))) if data else None
        if tree is not None:
            found.setdefault(kind_of(tree.elements), data)
    return found


def _theme(run: RunSpace) -> tuple[str, str]:
    """The theme a walk asked for and the one it saw, as the run recorded them."""
    extra = _json(run.meta).get("extra")
    theme = extra.get("theme") if isinstance(extra, dict) else None
    if not isinstance(theme, dict):
        return "", ""
    return str(theme.get("wanted", "")), str(theme.get("seen", ""))


def _listed(run: RunSpace) -> dict[str, dict[str, Any]]:
    """The journeys in the list of the app this run belongs to, by id ({} when there is
    no list beside it)."""
    book = AppSpace(run.root.parent.parent).book
    journeys = _json(book).get("journeys", [])
    if not isinstance(journeys, list):
        return {}
    return {str(j["id"]): j for j in journeys if isinstance(j, dict) and j.get("id")}


def _json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}
