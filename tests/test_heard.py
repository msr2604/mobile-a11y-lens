"""The reader check with what the real TalkBack said (`journey-walker listen --out`)."""

import json
from pathlib import Path

import pytest
from journey_core.heard import CAME_BACK, NO_NEW_STOP, NOTHING_HEARD, Heard, Stop
from journey_core.testing import PNG

from a11y_lens.cli import FAILED, main
from a11y_lens.screenreader.heard import judge_heard, not_heard, says_nothing
from test_cli import DUMP


def heard(*texts: str, ended: str = CAME_BACK) -> Heard:
    return Heard("TalkBack 17.0.0", "android", tuple(Stop(t) for t in texts), ended)


@pytest.mark.parametrize(("text", "empty"), [
    ("Button", True), ("Unlabeled, Button", True), ("Image", True), ("Off, Switch", True),
    ("Saved places, Button", False), ("Search Wikipedia", False),
])
def test_what_says_only_the_kind_of_thing_says_nothing(text: str, empty: bool) -> None:
    assert says_nothing(text) is empty


def test_a_name_the_simulation_expected_and_talkback_never_said_is_a_hint() -> None:
    found, sentence, facts = judge_heard(heard("Saved places, Button"),
                                         ["Saved places, button", "Settings, button",
                                          "unlabeled, button"], "home")
    assert [f.kind for f in found] == ["not_heard"]
    assert found[0].severity == "hint"
    assert "Settings" in found[0].detail
    assert facts["expected_not_heard"] == ["Settings"]
    assert "TalkBack 17.0.0 itself stops on 1 item" in sentence


def test_only_a_whole_listen_can_say_a_name_was_never_said() -> None:
    assert not_heard(heard("A", ended=NO_NEW_STOP), ["B"]) == ["B"]       # the rule itself
    found, sentence, _ = judge_heard(heard("A", ended=NO_NEW_STOP), ["B"], "home")
    assert found == []                                    # but a part listen cannot say it
    assert "not the whole screen" in sentence


def test_a_listen_that_heard_nothing_judges_nothing() -> None:
    found, sentence, facts = judge_heard(heard(ended=NOTHING_HEARD), ["A"], "home")
    assert found == []
    assert facts == {}
    assert "said nothing" in sentence


def write(tmp_path: Path, listen: Heard) -> tuple[Path, Path, Path]:
    picture, dump, said = tmp_path / "home.png", tmp_path / "home.xml", tmp_path / "heard.json"
    picture.write_bytes(PNG)
    dump.write_text(DUMP, encoding="utf-8")
    said.write_text(json.dumps(listen.to_dict()), encoding="utf-8")
    return picture, dump, said


def test_a_shot_with_its_dump_and_a_real_listen(tmp_path: Path,
                                                capsys: pytest.CaptureFixture[str]) -> None:
    picture, dump, said = write(tmp_path, heard("Saved places, Button", "Unlabeled, Button"))
    code = main(["shot", str(picture), "--screen", str(dump), "--heard", str(said),
                 "--no-model", "--check", "reader", "--json"])
    reader = json.loads(capsys.readouterr().out)["results"]["reader"]
    assert code == FAILED
    kinds = [f["kind"] for f in reader["findings"]]
    assert "unlabeled_heard" in kinds                      # TalkBack itself said only that
    rules = {f["kind"]: f["rules"] for f in reader["findings"]}
    assert rules["unlabeled_heard"] == ["4.1.2"]
    assert reader["facts"]["heard"] == ["Saved places, Button", "Unlabeled, Button"]
    assert "TalkBack 17.0.0 itself stops on 2 items" in reader["summary"]


def test_a_real_listen_alone_is_enough_for_the_reader(tmp_path: Path,
                                                      capsys: pytest.CaptureFixture[str]) -> None:
    picture, _, said = write(tmp_path, heard("Saved places, Button"))
    main(["shot", str(picture), "--heard", str(said), "--no-model", "--check", "reader",
          "--json"])
    reader = json.loads(capsys.readouterr().out)["results"]["reader"]
    assert reader["verdict"] == "no problem found"


def test_a_file_that_is_not_a_listen_is_said_plainly(tmp_path: Path,
                                                     capsys: pytest.CaptureFixture[str]) -> None:
    picture, _, said = write(tmp_path, heard("A"))
    said.write_text("{}", encoding="utf-8")
    assert main(["shot", str(picture), "--heard", str(said), "--no-model"]) == 2
    assert "not a listen" in capsys.readouterr().err


def test_talkback_s_full_stops_between_parts_do_not_count() -> None:
    """From a real listen in Android Settings: the simulated reader puts a space where
    TalkBack says ". "."""
    listen = heard("Security & privacy. App security, device lock, permissions",
                   "About emulated device. sdk_gphone64_arm64")
    assert not_heard(listen, ["Security & privacy App security, device lock",
                              "About emulated device sdk_gphone64_arm64",
                              "Battery 100%"]) == ["Battery 100%"]
