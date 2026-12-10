"""Fixes from the third review: a model failure on one screen keeps what code measured,
a run no check judges is not a pass, the reader's audit needs no model, wrapped small text
is not large, the model's picks are advice, --strict keeps a check's own verdict, a step's
screenshot stays in the run folder, and smaller fixes."""

import json
from pathlib import Path
from typing import Any

import pytest
from journey_core.llm import LLMError, Request
from journey_core.screen import Observation, screen_to_dict
from journey_core.testing import FakeLLM, el

from a11y_lens import cli
from a11y_lens.cli import BAD_INPUT, FAILED, NO_ANSWER, OK, gate, main, shot_picks
from a11y_lens.colors import COLOURS
from a11y_lens.colors.contrast import covered, lines, measure
from a11y_lens.localization import leftovers, maybe_placeholders
from a11y_lens.module import (
    CHECK,
    HINT,
    MINOR,
    MODEL_FAILED,
    PASSES,
    Finding,
    Result,
    Step,
    Tools,
    Walked,
)
from a11y_lens.reading import read_walked
from a11y_lens.screenreader import READER
from test_cli import Models, run_json
from test_colors import picture
from test_reading import make_run

FAINT = (150, 150, 150)          # on white: 2.9 to 1, under 4.5 and under 3.0
BOX = (20, 100, 380, 140)


class TimesOut(Models):
    """A model that never answers."""

    def answer(self, request: Request) -> dict[str, Any]:
        raise LLMError("timed out")


def faint_screen() -> Observation:
    return Observation(png=b"", elements=(el(0, "Some words", clickable=False, bounds=BOX),),
                       foreground="com.example", size=(400, 800))


def faint_run(tmp_path: Path, meta: dict[str, Any] | None = None) -> Path:
    run = make_run(tmp_path / "run", [{"journey_id": "a", "screen": "Home", "kind": "tap",
                                       "target": 0, "action": "tap"}],
                   screens={1: faint_screen()}, meta=meta)
    (run.root / "shots/0001.png").write_bytes(picture((255, 255, 255), [(BOX, FAINT)]))
    return run.root


# ---- 1. a model failure on one screen keeps what code measured -----------------------------
def test_a_model_time_out_keeps_the_measured_contrast(tmp_path: Path,
                                                      capsys: pytest.CaptureFixture[str]) -> None:
    pytest.importorskip("PIL.Image")
    argv = ["walk", str(faint_run(tmp_path)), "--journey", "a", "--ended", "completed",
            "--check", "colours"]
    code, out = run_json(capsys, argv, TimesOut())
    colours = out["results"]["colours"]
    assert [f["kind"] for f in colours["findings"]] == ["contrast"]
    assert colours["facts"][MODEL_FAILED] == 1
    assert "could not answer for 1 screen" in colours["summary"]
    assert code == FAILED


def test_a_model_failure_with_nothing_failing_is_not_a_clean_pass(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pytest.importorskip("PIL.Image")
    root = faint_run(tmp_path)
    (root / "shots/0001.png").write_bytes(picture((255, 255, 255), [(BOX, (30, 30, 30))]))
    code, _ = run_json(capsys, ["walk", str(root), "--journey", "a", "--ended", "completed",
                                "--check", "colours"], TimesOut())
    assert code == NO_ANSWER


def test_layout_counts_a_screen_the_model_failed_on(tmp_path: Path,
                                                    capsys: pytest.CaptureFixture[str]) -> None:
    root = faint_run(tmp_path, {"run_id": "r", "platform": "android",
                                "extra": {"walk": "large-text"}})
    code, out = run_json(capsys, ["walk", str(root), "--journey", "a", "--ended",
                                  "completed", "--check", "layout"], TimesOut())
    assert out["results"]["layout"]["facts"][MODEL_FAILED] == 1
    assert code == NO_ANSWER


# ---- 2. a walk no check knows -------------------------------------------------------------
def test_a_walk_no_check_judges_is_not_a_pass(tmp_path: Path,
                                              capsys: pytest.CaptureFixture[str]) -> None:
    root = faint_run(tmp_path, {"run_id": "r", "platform": "android",
                                "extra": {"walk": "high-contrast"}})
    code = main(["walk", str(root), "--journey", "a", "--ended", "completed"], Models())
    assert code == NO_ANSWER
    assert "no check judges a high-contrast walk" in capsys.readouterr().err


# ---- 3. the reader's audit needs no model ---------------------------------------------------
def test_the_reader_finds_a_nameless_button_on_a_walk_without_a_model(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    nameless = Observation(png=b"", elements=(el(0, "", clickable=True, bounds=BOX),),
                           foreground="com.example", size=(400, 800))
    run = make_run(tmp_path / "run", [{"journey_id": "a", "screen": "Home", "kind": "tap",
                                       "target": 0, "action": "tap"}],
                   screens={1: nameless})
    models = Models()
    code, out = run_json(capsys, ["walk", str(run.root), "--journey", "a", "--ended",
                                  "completed", "--check", "reader", "--no-model"], models)
    reader = out["results"]["reader"]
    assert (reader["verdict"], code, models.made) == ("fails", FAILED, [])
    assert "no model listened" in reader["summary"]


def test_the_reader_without_a_model_and_nothing_wrong_is_not_a_pass() -> None:
    named = Observation(png=b"", elements=(el(0, "Search", clickable=True, bounds=BOX),),
                        foreground="com.example", size=(400, 800))
    walked = Walked(id="a", name="a", ended="completed",
                    steps=(Step(name="Home", screen=named, kind="tap", target=0),))
    assert READER.judge is not None
    result = READER.judge(Tools(), walked)
    assert result.verdict in ("not checked", CHECK)
    assert result.verdict != PASSES


# ---- 4. wrapped small text is not large ----------------------------------------------------
def test_small_text_wrapped_onto_two_lines_needs_the_normal_ratio() -> None:
    pytest.importorskip("PIL.Image")
    two = [((20, 100, 140, 114), FAINT), ((20, 120, 140, 134), FAINT)]    # 14 px lines
    png = picture((255, 255, 255), two)
    text = "Delivery options for your order"
    found = measure(png, [el(0, text, clickable=False, bounds=(20, 98, 140, 136))],
                    points_per_pixel=1.0)
    assert [(m.needed, m.passes) for m in found] == [(4.5, False)]
    assert lines(text, 34, 120) > 1
    assert lines("Nearly", 28, 360) == 1


# ---- 5 and 6. the model's picks are advice; --strict keeps a check's own verdict -----------
def test_misled_is_the_listeners_and_does_not_fail_a_strict_run() -> None:
    misled = Finding("misled", MINOR, "step 1", "chose “Back”", by_model=True)
    assert gate(Result(CHECK, "hard", (misled,)), model_fails=False) == PASSES
    assert gate(Result(CHECK, "hard", (misled,)), model_fails=True) == CHECK


def test_a_check_verdict_with_only_hints_stays_a_check() -> None:
    hint = Finding("tight_target", HINT, "Home", "40 by 40")
    assert gate(Result(CHECK, "one step not checked", (hint,)), model_fails=False) == CHECK


def test_a_reader_walk_marks_misled_as_the_models() -> None:
    screen = Observation(png=b"", elements=(el(0, "Search", clickable=True, bounds=BOX),
                                            el(1, "Find", clickable=True,
                                               bounds=(20, 200, 380, 240))),
                         foreground="com.example", size=(400, 800))
    walked = Walked(id="a", name="a", goal="search", ended="completed",
                    steps=(Step(name="Home", screen=screen, kind="tap", target=0),))
    llm = FakeLLM(lambda request: {"pick": 2, "sure": True, "trouble": ""})
    assert READER.judge is not None
    result = READER.judge(Tools(llm=llm), walked)
    misled = [f for f in result.findings if f.kind == "misled"]
    assert misled
    assert all(f.by_model for f in misled)


# ---- 7. a step's screenshot stays in the run folder ----------------------------------------
@pytest.mark.parametrize("shot", ["../../outside.png", "/etc/hosts"])
def test_a_screenshot_outside_the_run_folder_is_not_read(tmp_path: Path, shot: str) -> None:
    (tmp_path / "outside.png").write_bytes(b"secret")
    run = make_run(tmp_path / "a" / "run", [{"journey_id": "a", "screen": "Home",
                                             "kind": "tap", "target": 0, "shot": shot}])
    step = read_walked(run, "a", ended={"status": "completed"}).steps[0]
    assert step.picture is None


# ---- 8. placeholders ----------------------------------------------------------------------
def test_a_placeholder_in_content_is_not_certain() -> None:
    content = ["Use {id} in the address", "Set ${HOME} first", 'Call printf("%d")',
               "Type `%s` here"]
    assert leftovers(content) == []
    assert maybe_placeholders(content) == ["Use {id} in the address", "Set ${HOME} first"]
    assert leftovers(["%d items", "Bonjour %1$s"]) == [("placeholder", "%d items"),
                                                       ("placeholder", "Bonjour %1$s")]


# ---- 9 and 10. shot options ----------------------------------------------------------------
def test_two_languages_for_one_shot_are_refused(tmp_path: Path,
                                                capsys: pytest.CaptureFixture[str]) -> None:
    png = tmp_path / "home.png"
    png.write_bytes(picture((255, 255, 255), [(BOX, FAINT)]))
    code = main(["shot", str(png), "--check", "localization:fr", "--language", "de"], Models())
    assert code == BAD_INPUT
    assert "two languages" in capsys.readouterr().err


def test_a_shot_runs_each_check_once() -> None:
    keys = [p.key for p in shot_picks("all")]
    assert keys.count("colours") == 1
    assert "colours:dark" not in keys
    assert [p.key for p in shot_picks("colours:dark")] == ["colours:dark"]


# ---- also: a card is not a cover, a crash keeps the rest, the version ---------------------
def test_a_tappable_card_over_faint_text_does_not_hide_it() -> None:
    text = el(0, "Faint", clickable=False, bounds=(20, 100, 200, 120))
    card = el(1, "", clickable=True, bounds=(0, 80, 400, 300))
    card = type(card)(**{**{f: getattr(card, f) for f in card.__dataclass_fields__},
                         "child_text": ["Faint"]})
    assert not covered(text, [card])
    sheet = el(1, "", clickable=False, bounds=(0, 80, 400, 800))
    assert covered(text, [sheet])


def test_a_crash_in_one_check_keeps_the_others(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                               capsys: pytest.CaptureFixture[str]) -> None:
    pytest.importorskip("PIL.Image")
    png = tmp_path / "home.png"
    png.write_bytes(picture((255, 255, 255), [(BOX, FAINT)]))
    tree = tmp_path / "home.json"
    tree.write_text(json.dumps(screen_to_dict(faint_screen())))

    def boom(*_: Any) -> Result:
        raise RuntimeError("bug")

    monkeypatch.setattr(cli, "_one_shot", lambda p, tools, shot: (
        boom() if p.module.key == "keys" else p.module.judge_shot(tools, shot)))
    code = main(["shot", str(png), "--screen", str(tree), "--check", "colours,keys",
                 "--no-model", "--json"], Models())
    captured = capsys.readouterr()
    results = json.loads(captured.out)["results"]
    assert results["colours"]["verdict"] == "fails"
    assert results["keys"]["verdict"] == "not checked"
    assert code == BAD_INPUT
    assert "keys (RuntimeError: bug)" in captured.err


def test_the_readme_example_names_this_version() -> None:
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    assert '"a11y_lens": "0.1.0"' not in readme
    assert COLOURS.key == "colours"
    assert OK == 0
