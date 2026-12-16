"""Fixes from the second review: a crash is never "a check failed", --no-model still
measures, a model's judgement is advice unless asked for, nothing judged is not a pass,
and contrast and layout edge cases."""

import json
from pathlib import Path
from typing import Any

import pytest
from journey_core.llm import Request
from journey_core.screen import Observation, screen_to_dict
from journey_core.testing import FakeLLM, el

from a11y_lens import cli
from a11y_lens.cli import BAD_INPUT, FAILED, NO_ANSWER, OK, main
from a11y_lens.colors import COLOURS
from a11y_lens.colors.contrast import MAX_BOXES, UNREADABLE, measure
from a11y_lens.colors.module import findings_of
from a11y_lens.colors.pixels import ink_height
from a11y_lens.colors.review import ColourReview, Seen
from a11y_lens.module import Finding, Step, Tools, Walked
from a11y_lens.reading import read_walked, whole
from test_cli import Models, run_json
from test_colors import picture
from test_reading import make_run

BROKEN = b"\x89PNG\r\n\x1a\n" + b"\0" * 16   # a PNG's first bytes, then nothing
FAINT = (150, 150, 150)          # on white: 2.9 to 1, under 4.5
DARK = (30, 30, 30)


class Says(Models):
    """A model that answers every question with `answer`."""

    def __init__(self, answer: dict[str, Any]) -> None:
        super().__init__()
        self.llm = FakeLLM(lambda request: answer)

    def answer(self, request: Request) -> dict[str, Any]:   # pragma: no cover - unused
        return {}


def shot_files(tmp_path: Path, ink: tuple[int, int, int]) -> tuple[Path, Path]:
    box = (20, 100, 380, 140)
    png, tree = tmp_path / "home.png", tmp_path / "home.json"
    png.write_bytes(picture((255, 255, 255), [(box, ink)]))
    seen = Observation(png=b"", elements=(el(0, "Some words", clickable=False, bounds=box),),
                       foreground="com.example", size=(400, 800))
    tree.write_text(json.dumps(screen_to_dict(seen)))
    return png, tree


SERIOUS_LOOK = {"findings": [{"kind": "colour_only", "where": "the status dot",
                              "what": "on and off differ only by red and green",
                              "who": ["red-weak"], "severity": "serious"}],
                "summary": "one problem"}


# ---- a crash is not a failed check ------------------------------------------------------
def test_a_null_target_is_read_as_no_target(tmp_path: Path) -> None:
    run = make_run(tmp_path / "run", [{"journey_id": "a", "screen": "Home", "kind": "tap",
                                       "target": None, "action": "tap"}])
    assert read_walked(run, "a", ended={"status": "completed"}).steps[0].target == -1
    assert [whole(v, -1) for v in ("3", "-2", True, 1.5, "x", 7)] == [3, -2, -1, -1, -1, 7]


@pytest.mark.parametrize("error", [OSError("cannot read shots/0001.png"),
                                   KeyError("tree"), TypeError("bad line")])
def test_a_crash_exits_2_never_1(monkeypatch: pytest.MonkeyPatch, error: Exception,
                                 capsys: pytest.CaptureFixture[str]) -> None:
    def boom(*_: Any) -> int:
        raise error

    monkeypatch.setattr(cli, "_walk", boom)
    assert main(["walk", "run", "--journey", "a"]) == BAD_INPUT
    assert "a11y-lens:" in capsys.readouterr().err


# ---- --no-model still measures -----------------------------------------------------------
def test_no_model_still_measures_contrast(tmp_path: Path,
                                          capsys: pytest.CaptureFixture[str]) -> None:
    png, tree = shot_files(tmp_path, FAINT)
    models = Models()
    code, out = run_json(capsys, ["shot", str(png), "--screen", str(tree), "--check",
                                  "colours", "--no-model"], models)
    assert models.made == []
    colours = out["results"]["colours"]
    assert (code, colours["verdict"]) == (FAILED, "fails")
    assert [f["kind"] for f in colours["findings"]] == ["contrast"]
    assert "no model was asked" in colours["summary"]


def test_nothing_judged_is_not_a_pass(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    png, _ = shot_files(tmp_path, DARK)
    code, out = run_json(capsys, ["shot", str(png), "--check", "colours", "--no-model"])
    assert out["results"]["colours"]["verdict"] == "not checked"
    assert code == NO_ANSWER


def test_a_screenshot_that_cannot_be_read_is_not_judged(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    png, tree = shot_files(tmp_path, FAINT)
    png.write_bytes(BROKEN)
    code, out = run_json(capsys, ["shot", str(png), "--screen", str(tree), "--check",
                                  "colours"])
    assert out["results"]["colours"]["verdict"] == "not checked"
    assert UNREADABLE in out["results"]["colours"]["summary"]
    assert code == NO_ANSWER


# ---- the model's judgement is advice unless asked for -------------------------------------
def test_a_serious_finding_from_the_model_fails_only_with_model_fails(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    png, tree = shot_files(tmp_path, DARK)
    argv = ["shot", str(png), "--screen", str(tree), "--check", "colours"]
    code, out = run_json(capsys, argv, Says(SERIOUS_LOOK))
    colours = out["results"]["colours"]
    assert colours["verdict"] == "fails"                  # the result says what was seen
    assert [f["by_model"] for f in colours["findings"]] == [True]
    assert code == OK                                     # but it does not fail the run
    code, _ = run_json(capsys, [*argv, "--model-fails"], Says(SERIOUS_LOOK))
    assert code == FAILED
    main(argv, Says(SERIOUS_LOOK))
    assert "colour_only (model)" in capsys.readouterr().out


def test_a_measured_failure_fails_whatever_the_model_says(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    png, tree = shot_files(tmp_path, FAINT)
    code, _ = run_json(capsys, ["shot", str(png), "--screen", str(tree), "--check",
                                "colours"], Says({"findings": [], "summary": "fine"}))
    assert code == FAILED


def test_want_without_the_reader_starts_no_model(tmp_path: Path,
                                                 capsys: pytest.CaptureFixture[str]) -> None:
    png, tree = shot_files(tmp_path, DARK)
    models = Models()
    run_json(capsys, ["shot", str(png), "--screen", str(tree), "--check", "keys",
                      "--want", "settings"], models)
    assert models.made == []


# ---- contrast ----------------------------------------------------------------------------
def test_a_tappable_row_over_the_text_does_not_hide_it() -> None:
    png = picture((255, 255, 255), [((20, 100, 380, 140), FAINT)])
    text = el(0, "Row title", clickable=False, bounds=(20, 100, 380, 140))
    row = el(1, "", clickable=True, bounds=(0, 90, 400, 150))
    [found] = measure(png, [text, row], points_per_pixel=1.0)
    assert (found.hidden, found.passes) == (False, False)


def test_an_icon_beside_the_text_does_not_make_it_large() -> None:
    image = pytest.importorskip("PIL.Image")
    draw = pytest.importorskip("PIL.ImageDraw")
    box = image.new("RGB", (200, 60), (255, 255, 255))
    pen = draw.Draw(box)
    for x in range(60, 190, 10):
        pen.rectangle((x, 25, x + 5, 34), fill=(0, 0, 0))     # the letters: 10 rows
    pen.rectangle((5, 5, 45, 54), fill=(200, 30, 30))     # a red icon: 50 rows
    assert ink_height(box, (255, 255, 255)) == 50
    assert ink_height(box, (255, 255, 255), (0, 0, 0)) == 10


def test_what_could_not_be_measured_is_said() -> None:
    notes: list[str] = []
    assert measure(BROKEN, [el(0, "x", bounds=(0, 0, 100, 40))], notes=notes) == []
    assert notes[0].startswith(UNREADABLE)
    many = [el(i, f"t{i}", clickable=False, bounds=(0, 0, 400, 20))
            for i in range(MAX_BOXES + 5)]
    notes = []
    measure(picture((255, 255, 255), []), many, notes=notes)
    assert notes == [f"only the first {MAX_BOXES} of {MAX_BOXES + 5} texts were measured"]


def test_two_screens_of_one_name_are_counted_as_two() -> None:
    png = picture((255, 255, 255), [((20, 100, 380, 140), FAINT)])

    def article(words: str) -> Step:
        seen = Observation(png=b"", elements=(el(0, words, clickable=False,
                                                 bounds=(20, 100, 380, 140)),),
                           foreground="com.example", size=(400, 800))
        return Step(name="Article", screen=seen, picture=lambda: png)

    walked = Walked("a", "Read", ended="completed",
                    steps=(article("First story"), article("Second story")))
    result = COLOURS.judge(Tools(None), walked) if COLOURS.judge else None
    assert result is not None
    assert result.summary.startswith("2 of 2 screens fail")


def test_a_finding_is_code_unless_a_model_made_it() -> None:
    assert Finding("contrast", "serious", "home", "x").to_dict()["by_model"] is False
    found = ColourReview("check", "s", seen=[Seen("vanishes", "map", "land and sea merge",
                                                   ("red-weak",), "minor")])
    assert [f.by_model for f in findings_of(found, "Map")] == [True]
