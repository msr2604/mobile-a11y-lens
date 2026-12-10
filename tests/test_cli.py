"""The `a11y-lens` command: list, shot and walk, with a stand-in model."""

import json
from pathlib import Path
from typing import Any

import pytest
from journey_core.llm import LLM, Request
from journey_core.screen import Observation, screen_to_dict
from journey_core.testing import PNG, FakeLLM, el

from a11y_lens.cli import BAD_INPUT, FAILED, NO_ANSWER, NO_MODEL, OK, main, shot_picks
from a11y_lens.modules import ALL
from test_reading import make_run, screen


class Models:
    """Stands in for the Claude Code model: counts how often one was made."""

    def __init__(self) -> None:
        self.made: list[tuple[str, str]] = []
        self.llm = FakeLLM(self.answer)

    def answer(self, request: Request) -> dict[str, Any]:
        raise AssertionError(f"no model call was expected: {request.prompt[:60]}")

    def __call__(self, model: str, effort: str) -> LLM:
        self.made.append((model, effort))
        return self.llm


def files(tmp_path: Path) -> tuple[Path, Path]:
    picture, tree = tmp_path / "home.png", tmp_path / "home.json"
    picture.write_bytes(PNG)
    tree.write_text(json.dumps(screen_to_dict(screen("Search", "Settings"))))
    return picture, tree


def run_json(capsys: pytest.CaptureFixture[str], argv: list[str],
             models: Models | None = None) -> tuple[int, dict[str, Any]]:
    code = main([*argv, "--json"], models or Models())
    return code, json.loads(capsys.readouterr().out)


def test_list_names_every_check_who_it_helps_and_whether_it_needs_a_model(
        capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["list"]) == OK
    out = capsys.readouterr().out
    for m in ALL:
        assert m.key in out
        assert m.who in out
    assert main(["list", "--json"]) == OK
    listed = json.loads(capsys.readouterr().out)
    assert [c["key"] for c in listed] == [m.key for m in ALL]
    assert {c["key"]: c["uses_model"] for c in listed}["keys"] is False


def test_a_screenshot_is_judged_and_answers_in_the_results_shape(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    models = Models()
    code, out = run_json(capsys, ["shot", str(picture), "--screen", str(tree),
                                  "--check", "keys"], models)
    assert code == OK
    assert out["input"] == {"kind": "shot", "picture": str(picture), "screen": str(tree),
                            "platform": "android"}
    keys = out["results"]["keys"]
    assert set(keys) == {"module", "label", "walk", "version", "verdict", "summary",
                         "findings", "facts", "cost_usd"}
    assert keys["verdict"] == "passes"
    assert models.made == []                       # keys needs no model: none was started


def test_a_failing_check_ends_with_exit_code_one_and_lists_its_findings(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    mixed = Observation(png=b"", elements=(el(0, "Search", focusable=True),
                                           el(1, "Settings", focusable=False)),
                        foreground="com.example", size=(1080, 2400))
    tree.write_text(json.dumps(screen_to_dict(mixed)))
    assert main(["shot", str(picture), "--screen", str(tree), "--check", "keys"],
                Models()) == FAILED
    out = capsys.readouterr().out
    assert "CHECK" in out
    assert "fails" in out
    assert "“Settings” does not say it can take focus" in out


def test_no_model_asks_no_model_and_says_which_checks_needed_one(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    models = Models()
    code, out = run_json(capsys, ["shot", str(picture), "--screen", str(tree),
                                  "--no-model"], models)
    assert code == OK
    assert models.made == []
    verdicts = {k: r["verdict"] for k, r in out["results"].items()}
    assert verdicts["keys"] == "passes"
    assert verdicts["reader"] != "not checked"     # its audit of one screen is code
    assert {k for k, v in verdicts.items() if v == "not checked"} == {"colours", "words"}
    assert out["results"]["words"]["summary"] == NO_MODEL


def test_a_check_that_needs_a_model_gets_claude_with_the_model_and_effort_asked_for(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    models = Models()
    _code, out = run_json(capsys, ["shot", str(picture), "--screen", str(tree),
                                  "--check", "reader", "--model", "m", "--effort", "low"],
                         models)
    assert models.made == [("m", "low")]
    assert out["results"]["reader"]["facts"]["stops"]     # what is read out, by code


def test_a_screenshot_is_judged_by_the_checks_that_judge_screenshots() -> None:
    # layout judges a screenshot taken with the text at its largest: only when named
    assert [p.key for p in shot_picks("")] == ["reader", "keys", "colours", "words"]
    assert [p.key for p in shot_picks("", "fr")][-1] == "localization:fr"
    assert [p.key for p in shot_picks("layout")] == ["layout"]
    assert [p.key for p in shot_picks("localization,keys", "fr")] == ["localization:fr", "keys"]


def test_a_check_that_judges_only_journeys_says_so_on_a_screenshot(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, _tree = files(tmp_path)
    code, out = run_json(capsys, ["shot", str(picture), "--check", "motion"])
    assert code == NO_ANSWER                                # nothing was judged
    assert out["results"]["motion"]["verdict"] == "not checked"
    assert "walked journeys" in out["results"]["motion"]["summary"]


@pytest.mark.parametrize("argv", [
    ["shot", "missing.png"],
    ["shot", "{picture}", "--check", "nothing-like-it"],
    ["shot", "{picture}", "--screen", "{picture}"],              # not JSON
    ["shot", "{picture}", "--want", "tabs", "--no-model"],
    ["walk", "{tmp}", "--journey", "search"],                    # no steps.jsonl
])
def test_wrong_input_is_said_plainly_with_exit_code_two(
        argv: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, _ = files(tmp_path)
    argv = [a.format(picture=picture, tmp=tmp_path) for a in argv]
    assert main(argv, Models()) == BAD_INPUT
    assert capsys.readouterr().err.startswith("a11y-lens: ")


def test_a_walked_journey_is_judged_from_its_run_folder(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run = make_run(tmp_path / "run", [
        {"journey_id": "search", "screen": "Home", "kind": "tap", "target": 0},
        {"journey_id": "search", "screen": "Results", "kind": "back"},
    ], screens={1: screen("Search"), 2: screen("Back")},
        meta={"platform": "ios"})
    run.walk_ended.write_text(json.dumps({"journeys": {"search": {"status": "completed"}}}))
    code, out = run_json(capsys, ["walk", str(run.root), "--journey", "search",
                                  "--check", "keys,colours", "--no-model"])
    assert code == OK
    assert out["input"] == {"kind": "walk", "run": str(run.root), "journey": "search",
                            "walk": "light", "platform": "ios"}
    assert out["results"]["keys"]["verdict"] == "passes"
    assert out["results"]["colours"]["verdict"] == "not checked"


def test_a_walk_whose_end_is_not_recorded_must_be_told_how_it_ended(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run = make_run(tmp_path / "run", [
        {"journey_id": "search", "screen": "Home", "kind": "tap", "target": 0}],
        screens={1: screen("Search")})
    argv = ["walk", str(run.root), "--journey", "search", "--check", "keys"]
    assert main(argv, Models()) == BAD_INPUT
    assert "--ended" in capsys.readouterr().err
    assert main([*argv, "--ended", "completed"], Models()) == OK
    assert "keys" in capsys.readouterr().out


def test_strict_also_fails_on_a_check_that_asks_for_a_look(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    tree.write_text(json.dumps(screen_to_dict(screen("Open", "Open"))))
    argv = ["shot", str(picture), "--screen", str(tree), "--check", "reader", "--no-model"]
    code, out = run_json(capsys, argv)
    assert out["results"]["reader"]["verdict"] == "check"     # two of one name: a look
    assert code == OK
    assert run_json(capsys, [*argv, "--strict"])[0] == FAILED
