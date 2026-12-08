"""A walked journey read back from a run folder."""

import json
from pathlib import Path
from typing import Any

import pytest
from journey_core.errors import ConfigError
from journey_core.screen import Observation, screen_to_dict
from journey_core.testing import PNG, el
from journey_core.workspace import RunSpace

from a11y_lens.module import LIGHT
from a11y_lens.reading import (
    direction,
    ended_of,
    journey_ids,
    platform_of,
    read_walked,
    submitted,
    typed,
)


def screen(*labels: str, focusable: bool = True) -> Observation:
    return Observation(png=b"", elements=tuple(el(i, label, focusable=focusable)
                                               for i, label in enumerate(labels)),
                       foreground="com.example", size=(1080, 2400))


def make_run(root: Path, steps: list[dict[str, Any]],
             screens: dict[int, Observation] | None = None,
             probes: dict[int, dict[str, Any]] | None = None,
             meta: dict[str, Any] | None = None) -> RunSpace:
    """A run folder as a walk leaves it: steps.jsonl, shots/ and run.json."""
    run = RunSpace(root)
    run.shots.mkdir(parents=True)
    lines = []
    for seq, step in enumerate(steps, 1):
        shot, tree = f"shots/{seq:04d}.png", f"shots/{seq:04d}.json"
        (root / shot).write_bytes(PNG)
        found = (screens or {}).get(seq)
        if found is not None:
            (root / tree).write_text(json.dumps(screen_to_dict(found)), encoding="utf-8")
        probe = (probes or {}).get(seq)
        if probe is not None:
            (root / f"shots/{seq:04d}.probe.json").write_text(json.dumps(probe))
        lines.append(json.dumps({"seq": seq, "shot": shot, "done": True,
                                 "tree": tree if found is not None else "",
                                 "probe": f"shots/{seq:04d}.probe.json" if probe else "",
                                 **step}))
    run.steps.write_text("\n".join(lines) + "\n", encoding="utf-8")
    run.meta.write_text(json.dumps(meta or {"run_id": root.name, "platform": "android"}))
    return run


def test_a_journeys_steps_become_a_walked_journey(tmp_path: Path) -> None:
    run = make_run(tmp_path / "run", [
        {"journey_id": "search", "screen": "Home", "kind": "tap", "target": 0,
         "action": 'tap "Search"'},
        {"journey_id": "search", "screen": "Search", "kind": "type", "target": 0,
         "action": 'type "moon" in "Search" and search', "text": "moon", "submit": True},
        {"journey_id": "other", "screen": "Settings", "kind": "back"},
    ], screens={1: screen("Search"), 2: screen("Search box")})
    run.walk_ended.write_text(json.dumps({"journeys": {"search": {
        "status": "completed", "outcome": "results for moon"}}}))
    walked = read_walked(run, "search")
    assert (walked.id, walked.name, walked.ended, walked.outcome) == (
        "search", "search", "completed", "results for moon")
    assert walked.walk == LIGHT
    assert walked.finished
    assert [s.name for s in walked.steps] == ["Home", "Search"]       # only this journey's
    first, second = walked.steps
    assert first.screen is not None
    assert first.screen.elements[0].label == "Search"
    assert first.picture is not None
    assert first.picture() == PNG
    assert (first.kind, first.target, first.action) == ("tap", 0, 'tap "Search"')
    assert (second.text, second.submit) == ("moon", True)
    assert journey_ids(run) == ["search", "other"]


def test_how_a_journey_ended_and_its_name_come_from_the_list_beside_the_runs(
        tmp_path: Path) -> None:
    app = tmp_path / "app"
    run = make_run(app / "runs" / "r1", [{"journey_id": "search", "screen": "Home"}])
    (app / "book.json").write_text(json.dumps({"journeys": [
        {"id": "search", "name": "Search for an article", "goal": "find the moon",
         "status": "blocked", "outcome": "a sign-in wall", "stopped_by": "sign_in"}]}))
    walked = read_walked(run, "search")
    assert (walked.name, walked.goal) == ("Search for an article", "find the moon")
    assert (walked.ended, walked.outcome, walked.stopped_by) == (
        "blocked", "a sign-in wall", "sign_in")


def test_a_walk_that_says_nothing_of_how_it_ended_must_be_told(tmp_path: Path) -> None:
    run = make_run(tmp_path / "run", [{"journey_id": "search", "screen": "Home"}])
    assert ended_of(run, "search") is None
    with pytest.raises(ConfigError, match="--ended"):
        read_walked(run, "search")
    assert read_walked(run, "search", ended={"status": "completed"}).finished


def test_a_journey_the_run_did_not_walk_is_refused_with_the_ones_it_did(
        tmp_path: Path) -> None:
    run = make_run(tmp_path / "run", [{"journey_id": "search", "screen": "Home"}])
    with pytest.raises(ConfigError, match="it walked: search"):
        read_walked(run, "settings", ended={"status": "completed"})
    with pytest.raises(ConfigError, match="not a folder"):
        read_walked(RunSpace(tmp_path / "nowhere"), "search")


def test_a_step_that_was_not_watched_takes_what_was_found_on_its_kind_of_screen(
        tmp_path: Path) -> None:
    seen = {"moved": [{"what": "a banner"}]}
    run = make_run(tmp_path / "run", [
        {"journey_id": "a", "screen": "Home"},
        {"journey_id": "b", "screen": "Home"},
        {"journey_id": "b", "screen": "Other"},
    ], screens={1: screen("Search"), 2: screen("Search"), 3: screen("Back", "Save")},
        probes={1: seen})
    walked = read_walked(run, "b", ended={"status": "completed"})
    assert walked.steps[0].probed == seen          # watched in journey a, same kind of screen
    assert walked.steps[1].probed == {}


def test_the_platform_and_the_theme_are_read_from_the_run(tmp_path: Path) -> None:
    run = make_run(tmp_path / "run", [{"journey_id": "a", "screen": "Home"}],
                   meta={"platform": "ios", "extra": {"theme": {"wanted": "dark",
                                                                 "seen": "light"}}})
    walked = read_walked(run, "a", walk="dark", ended={"status": "completed"})
    assert platform_of(run) == "ios"
    assert (walked.walk, walked.wrong_theme) == ("dark", "light")


def test_old_runs_say_what_was_typed_and_where_it_scrolled_only_in_words() -> None:
    assert typed({"kind": "type", "action": 'type "moon" in "Search"'}) == "moon"
    assert typed({"kind": "type", "action": f'type "{"x" * 40}" in "Search"'}) == ""
    assert submitted({"kind": "type", "action": 'type "moon" in "Search" and search'})
    assert direction({"kind": "scroll", "action": "scroll down"}) == "down"
    assert direction({"kind": "tap", "action": "tap"}) == ""
