"""Fixes from the 0.1.0 review: model failures, which checks run, states of a screen,
one severity in both modes, counts, and long journeys in `words`."""

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from journey_core.errors import LLMError, PlanLimitError
from journey_core.llm import Request
from journey_core.screen import screen_to_dict
from journey_core.testing import PNG, FakeLLM

from a11y_lens.cli import FAILED, NO_ANSWER, OK, PLAN_LIMIT, main, walk_picks
from a11y_lens.module import FAILS, HINT, SERIOUS, Finding, Shot, Step, Tools, Walked, plural
from a11y_lens.modules import READER, for_walk
from a11y_lens.screenreader.module import problems
from a11y_lens.words.review import _parts, review
from test_cli import Models, files, run_json
from test_reading import make_run, screen
from test_screenreader import HOME, listener


class Failing(Models):
    """A model that fails every question with `error`."""

    def __init__(self, error: Exception) -> None:
        super().__init__()
        self.error = error
        self.llm = FakeLLM(self.fail)

    def fail(self, request: Request) -> Exception:
        return self.error


# ---- a model that fails -----------------------------------------------------------------
def test_a_model_that_cannot_answer_ends_only_its_check_and_exits_3(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    code = main(["shot", str(picture), "--screen", str(tree), "--check", "keys,words",
                 "--json"], Failing(LLMError("timed out")))
    captured = capsys.readouterr()
    out = json.loads(captured.out)
    assert code == NO_ANSWER
    assert out["results"]["keys"]["verdict"] == "no problem found"         # printed all the same
    assert out["results"]["words"]["verdict"] == "not checked"
    assert "timed out" in out["results"]["words"]["summary"]
    assert "could not answer" in captured.err


def test_after_a_plan_limit_no_other_check_asks_the_model(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    models = Failing(PlanLimitError("limit reached"))
    code, out = run_json(capsys, ["shot", str(picture), "--screen", str(tree),
                                  "--check", "words,colours,keys"], models)
    assert code == NO_ANSWER
    assert len(models.llm.requests) == 1                 # colours never asked
    assert out["results"]["colours"]["summary"] == PLAN_LIMIT
    assert out["results"]["keys"]["verdict"] == "no problem found"  # needs no model: still runs


def test_a_failing_check_still_exits_1_when_another_got_no_answer(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    tree.write_text(json.dumps(screen_to_dict(screen("Search", ""))))   # a nameless button
    code, _ = run_json(capsys, ["shot", str(picture), "--screen", str(tree),
                                "--check", "reader,words"], Failing(LLMError("down")))
    assert code == FAILED


# ---- which checks run -------------------------------------------------------------------
def test_language_and_want_without_their_check_are_said_on_stderr(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    code = main(["shot", str(picture), "--screen", str(tree), "--check", "keys",
                 "--language", "fr", "--want", "search"], Models())
    err = capsys.readouterr().err
    assert code == OK
    assert "--language is used only by localization" in err
    assert "--want is used only by reader" in err


def walk_run(tmp_path: Path, kind: str | None) -> Path:
    extra = {"extra": {"walk": kind}} if kind else {}
    run = make_run(tmp_path / "run", [
        {"journey_id": "search", "screen": "Home", "kind": "tap", "target": 0}],
        screens={1: screen("Search")}, meta={"platform": "android", **extra})
    run.walk_ended.write_text(json.dumps({"journeys": {"search": {"status": "completed"}}}))
    return run.root


def test_a_walk_is_judged_as_the_kind_of_walk_its_run_says_it_is(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = walk_run(tmp_path, "dark")
    code, out = run_json(capsys, ["walk", str(root), "--journey", "search", "--no-model"])
    assert code in (OK, NO_ANSWER)
    assert out["input"]["walk"] == "dark"
    assert list(out["results"]) == ["colours:dark"]          # only what judges dark screens
    code, out = run_json(capsys, ["walk", str(root), "--journey", "search",
                                  "--check", "keys,colours", "--no-model"])
    for key in ("keys", "colours"):                         # light checks on a dark run
        assert out["results"][key]["verdict"] == "not checked"
        assert "this run is a dark mode walk" in out["results"][key]["summary"]


def test_all_on_a_light_run_is_the_light_checks_only(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = walk_run(tmp_path, None)                         # records no walk: the light one
    _, out = run_json(capsys, ["walk", str(root), "--journey", "search", "--check", "all",
                               "--no-model"])
    assert set(out["results"]) == {p.key for p in for_walk("light")}
    assert not {"motion", "by-ear", "colours:dark", "layout"} & set(out["results"])


def test_a_language_run_is_judged_by_localization_in_that_language() -> None:
    assert [p.key for p in walk_picks("", "language=fr")] == ["localization:fr"]
    assert [p.key for p in walk_picks("", "large-text")] == ["layout"]
    assert [p.key for p in walk_picks("", "by-ear")] == ["by-ear"]


# ---- one severity in both modes ---------------------------------------------------------
def test_a_nameless_control_fails_on_a_walk_as_it_does_on_one_screenshot() -> None:
    # HOME has a button with no name that this journey does not use (taps 1 and 5)
    walked = Walked("save", "Read a saved article", goal="open the saved list",
                    ended="completed", steps=(
                        Step("Home", screen=HOME, kind="tap", target=1),
                        Step("Home", screen=HOME, kind="tap", target=5)))
    result = READER.judge(Tools(llm=listener([1, 4], [])), walked)       # type: ignore[misc]
    assert result.verdict == FAILS
    assert [f.severity for f in result.findings if f.kind == "unlabeled_image"] == [SERIOUS]
    shot = READER.judge_shot(Tools(), Shot(png=PNG, screen=HOME))        # type: ignore[misc]
    assert shot.verdict == FAILS
    assert [f.severity for f in shot.findings if f.kind == "unlabeled_image"] == [SERIOUS]


def test_summaries_count_hints_apart_and_say_one_thing_in_the_singular() -> None:
    assert plural(1, "screen") == "1 screen"
    assert plural(2, "screen") == "2 screens"
    hint = Finding("tight_target", HINT, "home", "")
    serious = Finding("unlabeled", SERIOUS, "home", "")
    assert problems([hint, hint]) == "0 problems and 2 hints"
    assert problems([serious, hint]) == "1 problem and 1 hint"
    assert problems([serious]) == "1 problem"


# ---- words in parts ---------------------------------------------------------------------
def test_a_long_journey_s_words_are_asked_about_in_parts(
        monkeypatch: pytest.MonkeyPatch) -> None:
    blocks = [f"== s{i} ==\n- " + "x" * 30 for i in range(10)]
    parts = _parts(blocks, limit=100)
    assert all(sum(len(b) for b in part) <= 100 for part in parts)
    assert [b for part in parts for b in part] == blocks       # nothing lost or reordered
    assert _parts(["y" * 500], limit=100) == [["y" * 100]]     # one huge screen is cut

    asked: list[Request] = []

    def answer(request: Request) -> dict[str, Any]:
        asked.append(request)
        return {"summary": "fine", "findings": []}

    monkeypatch.setattr(sys.modules["a11y_lens.words.review"], "PART_CHARS", 200)
    found = review(FakeLLM(answer), [(f"s{i}", [f"text number {i} " * 5]) for i in range(10)])
    assert len(asked) > 1
    assert found.verdict == "no problem found"
