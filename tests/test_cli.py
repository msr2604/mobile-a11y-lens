"""The `a11y-lens` command: list, shot and walk, with a stand-in model."""

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from journey_core.errors import ConfigError
from journey_core.llm import LLM, AnthropicAPILLM, ClaudeCodeLLM, LLMError, Request
from journey_core.screen import Observation, screen_to_dict
from journey_core.testing import PNG, FakeLLM, el

from a11y_lens import cli
from a11y_lens.cli import (
    BAD_INPUT,
    FAILED,
    NO_ANSWER,
    NO_MODEL,
    NOT_AVAILABLE,
    NOTE,
    OK,
    gate,
    main,
    shot_picks,
)
from a11y_lens.module import CHECK, HINT, MINOR, MODEL_FAILED, UNKNOWN, Finding, Result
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
    # layout reports what code finds with no model: "partly", as colours and reader are
    assert {c["key"]: c["without_model"] for c in listed}["layout"] is True
    assert main(["list"]) == OK
    row = next(line for line in capsys.readouterr().out.splitlines()
               if line.startswith("layout"))
    assert row.split()[1] == "partly"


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
    assert keys["verdict"] == "no problem found"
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
    assert verdicts["keys"] == "no problem found"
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
    assert out["results"]["keys"]["verdict"] == "no problem found"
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


class TimesOut(Models):
    """A model that never answers."""

    def answer(self, request: Request) -> dict[str, Any]:
        raise LLMError("timed out")


BOX, BELOW, WIDE = (20, 100, 380, 240), (20, 300, 380, 440), (900, 0, 1400, 100)


def small_screen(*labels: str) -> Observation:
    return Observation(png=b"", elements=tuple(
        el(i, label, bounds=box) for i, (label, box) in enumerate(zip(labels, (BOX, BELOW),
                                                                      strict=False))),
        foreground="com.example", size=(400, 800))


def one_tap_run(root: Path, shown: Observation, meta: dict[str, Any] | None = None) -> str:
    run = make_run(root, [{"journey_id": "a", "screen": "Home", "kind": "tap", "target": 0,
                           "action": "tap"}], screens={1: shown}, meta=meta)
    return str(run.root)


def test_a_model_failure_in_the_replay_keeps_what_code_read_and_its_exit_code(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`walk` with the reader, and the model times out on the step it listens for."""
    tail = ["--journey", "a", "--ended", "completed", "--check", "reader"]
    nameless = one_tap_run(tmp_path / "one", small_screen("Search", ""))
    code, out = run_json(capsys, ["walk", nameless, *tail], TimesOut())
    reader = out["results"]["reader"]
    assert reader["verdict"] == "fails"                  # the button with no name
    assert [(f["kind"], f["by_model"]) for f in reader["findings"]] == [
        ("unlabeled", False)]
    assert reader["facts"][MODEL_FAILED] == 1
    assert code == FAILED                                # what the code findings call for
    # nothing wrong that code can read: not a clean result, the model did not answer
    clean = one_tap_run(tmp_path / "two", small_screen("Search", "Settings"))
    code, out = run_json(capsys, ["walk", clean, *tail], TimesOut())
    assert out["results"]["reader"]["verdict"] == "not checked"
    assert out["results"]["reader"]["facts"][MODEL_FAILED] == 1
    assert code == NO_ANSWER


def test_no_model_keeps_what_code_found_with_the_largest_text(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    off = Observation(png=b"", elements=(el(0, "Wide", bounds=WIDE),),
                      foreground="com.example", size=(1080, 2400))
    tree.write_text(json.dumps(screen_to_dict(off)))
    models = Models()
    shot = ["shot", str(picture), "--screen", str(tree), "--check", "layout", "--no-model"]
    code, out = run_json(capsys, shot, models)
    layout = out["results"]["layout"]
    assert (layout["verdict"], code, models.made) == ("fails", FAILED, [])
    assert [(f["kind"], f["by_model"]) for f in layout["findings"]] == [("off_screen", False)]
    # the same on a walk made with the largest text
    large = {"run_id": "r", "platform": "android", "extra": {"walk": "large-text"}}
    walk = ["walk", one_tap_run(tmp_path / "run", off, large), "--journey", "a", "--ended",
            "completed", "--check", "layout", "--no-model"]
    code, out = run_json(capsys, walk, models)
    layout = out["results"]["layout"]
    assert (layout["verdict"], code) == ("fails", FAILED)
    assert [f["kind"] for f in layout["findings"]] == ["off_screen"]
    assert "no model looked" in layout["summary"]
    # code found nothing: the check still needs a model, and says so
    tree.write_text(json.dumps(screen_to_dict(screen("Search"))))
    code, out = run_json(capsys, shot, models)
    assert (out["results"]["layout"]["verdict"], code) == ("not checked", NO_ANSWER)
    assert out["results"]["layout"]["summary"] == NO_MODEL


def off_screen_files(tmp_path: Path) -> tuple[Path, Path, Observation]:
    picture, tree = files(tmp_path)
    off = Observation(png=b"", elements=(el(0, "Wide", bounds=WIDE),),
                      foreground="com.example", size=(1080, 2400))
    tree.write_text(json.dumps(screen_to_dict(off)))
    return picture, tree, off


def test_a_model_failure_keeps_what_code_found_with_the_largest_text(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A model that fails must not give a cleaner answer than no model: the text past
    the screen's edge fails either way, on a screenshot and on a walk."""
    picture, tree, off = off_screen_files(tmp_path)
    shot = ["shot", str(picture), "--screen", str(tree), "--check", "layout"]
    large = {"run_id": "r", "platform": "android", "extra": {"walk": "large-text"}}
    walk = ["walk", one_tap_run(tmp_path / "run", off, large), "--journey", "a", "--ended",
            "completed", "--check", "layout"]
    for argv in (shot, walk):
        code, out = run_json(capsys, argv, TimesOut())
        layout = out["results"]["layout"]
        assert (layout["verdict"], code) == ("fails", FAILED), argv[0]
        assert [(f["kind"], f["by_model"]) for f in layout["findings"]] == [
            ("off_screen", False)]
        assert layout["facts"][MODEL_FAILED] == 1
        assert "the model could not answer" in layout["summary"]
    # code found nothing and the model did not answer: "not checked", never a clean result
    tree.write_text(json.dumps(screen_to_dict(screen("Search"))))
    clean = ["walk", one_tap_run(tmp_path / "clean", screen("Search"), large), "--journey",
             "a", "--ended", "completed", "--check", "layout"]
    for argv in (shot, clean):
        code, out = run_json(capsys, argv, TimesOut())
        assert (out["results"]["layout"]["verdict"], code) == ("not checked", NO_ANSWER)


def test_a_model_failure_on_want_keeps_what_the_reader_read(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    tree.write_text(json.dumps(screen_to_dict(small_screen("Search", ""))))
    argv = ["shot", str(picture), "--screen", str(tree), "--check", "reader",
            "--want", "Settings"]
    code, out = run_json(capsys, argv, TimesOut())
    reader = out["results"]["reader"]
    assert (reader["verdict"], code) == ("fails", FAILED)        # the button with no name
    assert [f["by_model"] for f in reader["findings"]] == [False]
    assert reader["facts"][MODEL_FAILED] == 1
    assert "the model could not answer" in reader["summary"]
    # nothing wrong that code can read, and no answer for --want: not checked
    tree.write_text(json.dumps(screen_to_dict(small_screen("Search", "Settings"))))
    code, out = run_json(capsys, argv, TimesOut())
    assert (out["results"]["reader"]["verdict"], code) == ("not checked", NO_ANSWER)


@pytest.mark.parametrize("saved", ["{}", '{"elements": []}'])
def test_a_screen_file_with_nothing_on_it_is_not_checked(
        saved: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    tree.write_text(saved)
    code, out = run_json(capsys, ["shot", str(picture), "--screen", str(tree), "--no-model"])
    reader = out["results"]["reader"]
    assert reader["verdict"] == "not checked"
    assert "empty" in reader["summary"]
    assert code == NO_ANSWER                             # nothing was judged: never exit 0


def test_strict_does_not_take_an_unanswered_step_for_a_finding(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Exit 1 is for findings. A step the model could not answer is exit 3, also with
    --strict."""
    run = make_run(tmp_path / "run", [
        {"journey_id": "a", "screen": "Home", "kind": "tap", "target": 0, "action": "tap"},
        {"journey_id": "a", "screen": "Home", "kind": "tap", "target": 1, "action": "tap"}],
        screens={1: small_screen("Search", "Settings"), 2: small_screen("Search", "Settings")})

    class FailsOnTheSecondStep(Models):
        def answer(self, request: Request) -> dict[str, Any]:
            if len(self.llm.requests) > 1:
                raise LLMError("timed out")
            return {"pick": 1, "sure": True, "trouble": ""}

    argv = ["walk", str(run.root), "--journey", "a", "--ended", "completed", "--check",
            "reader"]
    for strict in ([], ["--strict"]):
        code, out = run_json(capsys, [*argv, *strict], FailsOnTheSecondStep())
        reader = out["results"]["reader"]
        assert (reader["verdict"], reader["findings"]) == ("check", [])
        assert reader["facts"][MODEL_FAILED] == 1
        assert code == NO_ANSWER, strict
    # the gate itself: only the unanswered part asked for the look, or a finding did too
    hint = Finding("tight_target", HINT, "Home", "40 by 40")
    minor = Finding("vague_label", MINOR, "Home", "named “7”")
    assert gate(Result(CHECK, "s", (), {MODEL_FAILED: 1}), model_fails=False) == UNKNOWN
    assert gate(Result(CHECK, "s", (hint,), {MODEL_FAILED: 1}), model_fails=False) == UNKNOWN
    assert gate(Result(CHECK, "s", (minor,), {MODEL_FAILED: 1}), model_fails=False) == CHECK


# ---- the model cannot be used at all -------------------------------------------------------
def never_run(*args: Any, **kwargs: Any) -> "subprocess.CompletedProcess[str]":
    raise AssertionError(f"no command was expected to run: {args}")


def signed_out(*args: Any, **kwargs: Any) -> "subprocess.CompletedProcess[str]":
    return subprocess.CompletedProcess(args, 0, stdout='{"loggedIn": false}', stderr="")


def no_claude(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[Any, list[str], str]:
    for name in ("PATH", "HOME"):                        # nowhere a `claude` could be found
        monkeypatch.setenv(name, str(tmp_path))
    monkeypatch.delenv("JOURNEY_CLAUDE", raising=False)
    return (lambda model, effort: ClaudeCodeLLM(model, effort, runner=never_run)), [], \
        "was not found"


def not_signed_in(monkeypatch: pytest.MonkeyPatch, tmp_path: Path
                  ) -> tuple[Any, list[str], str]:
    return (lambda model, effort: ClaudeCodeLLM(model, effort, exe="claude",
                                                runner=signed_out)), [], "not signed in"


def api_without_its_library(monkeypatch: pytest.MonkeyPatch, tmp_path: Path
                            ) -> tuple[Any, list[str], str]:
    monkeypatch.setitem(sys.modules, "anthropic", None)  # importing it fails
    return None, ["--backend", "api"], "needs the Anthropic SDK"


def api_without_a_key(monkeypatch: pytest.MonkeyPatch, tmp_path: Path
                      ) -> tuple[Any, list[str], str]:
    keyless = SimpleNamespace(api_key=None, auth_token=None)     # the library's client
    return (lambda model, effort: AnthropicAPILLM(model, effort, client=keyless)), [], \
        "ANTHROPIC_API_KEY"


def api_key_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path
                    ) -> tuple[Any, list[str], str]:
    class Refused(Models):                               # as the adapter says it, at a call
        def answer(self, request: Request) -> dict[str, Any]:
            raise ConfigError("the Anthropic API key was refused")

    return Refused(), [], "key was refused"


@pytest.mark.parametrize("cause", [no_claude, not_signed_in, api_without_its_library,
                                   api_without_a_key, api_key_refused])
def test_a_model_that_cannot_be_used_is_said_once_and_code_still_judges(
        cause: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """No `claude`, not signed in, no SDK, no key, a refused key: the reader, keys and
    contrast checks need no model, so their results are printed all the same."""
    monkeypatch.delenv("JOURNEY_BACKEND", raising=False)
    picture, tree = files(tmp_path)
    make_llm, flags, why = cause(monkeypatch, tmp_path)
    argv = ["shot", str(picture), "--screen", str(tree), "--json", *flags]
    # a button with no name: what code read calls for exit 1
    tree.write_text(json.dumps(screen_to_dict(small_screen("Search", ""))))
    code = main(argv, make_llm)
    said = capsys.readouterr()
    results = json.loads(said.out)["results"]
    assert set(results) == {"reader", "keys", "colours", "words"}
    assert (results["reader"]["verdict"], code) == ("fails", FAILED)
    assert results["words"]["verdict"] == "not checked"
    assert results["words"]["summary"].startswith(NOT_AVAILABLE)
    assert said.err.count("the model is not available") == 1
    assert why in said.err
    # nothing wrong that code can read: exit 3, some checks could not be answered
    tree.write_text(json.dumps(screen_to_dict(small_screen("Search", "Settings"))))
    code = main(argv, make_llm)
    said = capsys.readouterr()
    results = json.loads(said.out)["results"]
    assert results["reader"]["verdict"] == "no problem found"
    assert results["words"]["verdict"] == "not checked"
    assert code == NO_ANSWER
    assert said.err.count("the model is not available") == 1


def test_every_answer_says_what_it_is_and_is_not_evidence_of(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, tree = files(tmp_path)
    argv = ["shot", str(picture), "--screen", str(tree), "--check", "keys"]
    _code, out = run_json(capsys, argv)
    assert out["note"] == NOTE
    assert "It is not a statement that an app conforms to WCAG or any law." in NOTE
    assert main(argv, Models()) == OK
    printed = capsys.readouterr().out
    assert printed.rstrip().endswith(NOTE)               # the last thing a person reads
    # a clean check is "no problem found": the word "passes" is never printed
    assert "1 no problem found" in printed
    assert "passes" not in printed


def test_the_backend_is_a_flag_and_a_wrong_one_is_refused(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("JOURNEY_BACKEND", raising=False)
    args = cli.parser().parse_args(["shot", "home.png", "--backend", "api"])
    assert args.backend == "api"
    # a stand-in for Anthropic's library, with a key: the adapter is made, nothing is sent
    keyed = SimpleNamespace(Anthropic=lambda: SimpleNamespace(api_key="k", auth_token=None))
    monkeypatch.setitem(sys.modules, "anthropic", keyed)
    assert type(cli.by_backend("api")("m", "low")).__name__ == "AnthropicAPILLM"
    assert type(cli.by_backend("plan")("m", "low")).__name__ == "ClaudeCodeLLM"
    monkeypatch.setenv("JOURNEY_BACKEND", "local")
    picture, tree = files(tmp_path)
    shot = ["shot", str(picture), "--screen", str(tree)]
    assert cli.main([*shot, "--check", "words"]) == cli.BAD_INPUT    # it would ask a model
    assert "plan, api" in capsys.readouterr().err
    # the backend is read only when a model is going to be made
    assert cli.main(["list"]) == OK
    assert cli.main([*shot, "--no-model"]) == OK
    assert cli.main([*shot, "--check", "keys"]) == OK
    assert capsys.readouterr().err == ""


DUMP = """<?xml version='1.0' encoding='UTF-8'?>
<hierarchy rotation="0">
 <node index="0" text="" class="android.widget.FrameLayout" package="org.example.app"
       clickable="false" enabled="true" bounds="[0,0][1080,2400]">
  <node index="0" text="Saved places" class="android.widget.Button" package="org.example.app"
        clickable="true" enabled="true" focusable="true" bounds="[0,200][1080,400]"/>
  <node index="1" text="" class="android.widget.ImageButton" package="org.example.app"
        clickable="true" enabled="true" focusable="true" bounds="[0,400][200,600]"/>
 </node>
</hierarchy>"""


def test_a_screenshot_and_a_plain_android_dump_are_enough(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, dump = tmp_path / "home.png", tmp_path / "home.xml"
    picture.write_bytes(PNG)
    dump.write_text(DUMP, encoding="utf-8")
    code = main(["shot", str(picture), "--screen", str(dump), "--no-model",
                 "--check", "reader", "--json"])
    out = json.loads(capsys.readouterr().out)
    reader = out["results"]["reader"]
    assert reader["verdict"] == "fails"                      # the button with no name
    assert any(f["kind"].startswith("unlabeled") for f in reader["findings"])
    assert code == FAILED


def test_a_screen_file_that_is_neither_kind_is_said_plainly(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    picture, bad = tmp_path / "home.png", tmp_path / "home.xml"
    picture.write_bytes(PNG)
    bad.write_text("<hierarchy/>", encoding="utf-8")
    assert main(["shot", str(picture), "--screen", str(bad), "--no-model"]) == BAD_INPUT
    assert "uiautomator dump" in capsys.readouterr().err
