"""The simulated screen reader: what is read out, what blocks, the walk by ear."""





from typing import Any

import pytest
from journey_core.errors import LLMError, PlanLimitError
from journey_core.llm import Request
from journey_core.platform import IOS
from journey_core.screen import Element, Observation, screen_from_dict, screen_to_dict
from journey_core.testing import PNG, FakeLLM, el

from a11y_lens import modules
from a11y_lens.module import FAILS, MODEL_FAILED, Shot, Step, Tools, Walked
from a11y_lens.screenreader import StepView, announce, audit, find, stop_for, walk
from a11y_lens.screenreader.view import MAX_STOPS, ByEar
from a11y_lens.screenreader.walk import GIVE_UP_AFTER, NOT_ASKED


def screen(*elements: Element, units: float | None = None) -> Observation:
    return Observation(png=PNG, elements=elements, foreground="com.example", size=(1080, 2400),
                       units_per_pixel=units)



XXHDPI = 160 / 480           # a phone at 480 dpi, as it reports itself: 3 pixels a point



HOME = screen(
    el(0, "", cls="android.widget.FrameLayout", clickable=False, bounds=(0, 0, 1080, 2400)),
    el(1, "Search Wikipedia", bounds=(40, 200, 1040, 340)),
    el(2, "", cls="android.widget.ImageButton", bounds=(900, 60, 1040, 190)),         # no name
    el(3, "Dark", cls="android.widget.RadioButton", checkable=True, checked=True,
       bounds=(40, 400, 1040, 540)),
    el(4, "Saved", cls="android.widget.LinearLayout", bounds=(40, 600, 1040, 740)),
    el(5, "Saved", cls="android.widget.TextView", clickable=False, bounds=(60, 640, 400, 700)),
    el(6, "Today's featured article", cls="android.widget.TextView", clickable=False,
       bounds=(40, 800, 1040, 880)),
)



def test_each_stop_is_read_as_name_kind_and_state() -> None:
    heard = [s.text for s in announce(HOME.elements)]
    assert heard == ["Search Wikipedia, button", "unlabeled, button",
                     "Dark, radio button, checked", "Saved, button",
                     "Today's featured article"]         # the text inside "Saved" is not repeated



def test_a_control_with_no_name_blocks_and_vague_names_hinder() -> None:
    report = audit(screen(
        el(0, "", cls="android.widget.ImageButton", bounds=(0, 0, 200, 200)),
        el(1, "7", bounds=(300, 0, 500, 200)),                # a count, not a name
        el(2, "ic_more_24", bounds=(600, 0, 800, 200)),
        el(3, "Share", bounds=(0, 300, 200, 500)),
        el(4, "", cls="android.widget.ImageButton", enabled=False, bounds=(0, 600, 200, 800))))
    kinds = {(f.kind, f.severity, f.index) for f in report.findings}
    assert ("unlabeled_image", "blocks", 0) in kinds       # an icon: no text alternative either
    assert ("vague_label", "hinders", 1) in kinds          # a bare number says nothing
    assert ("vague_label", "hinders", 2) in kinds          # a resource name leaked through
    assert not [f for f in report.findings if f.index in (3, 4)]   # fine; disabled is skipped
    assert [f.index for f in report.findings if f.severity == "blocks"] == [0]



def test_controls_with_the_same_name_cannot_be_told_apart() -> None:
    report = audit(screen(*(el(i, "More options", bounds=(800, 300 * i, 1000, 300 * i + 200))
                            for i in range(3))))
    same = [f for f in report.findings if f.kind == "same_label"]
    assert len(same) == 1
    assert "3 controls" in same[0].detail



def test_a_small_target_is_measured_in_points() -> None:
    # at 480 dpi a point is 3 pixels: 60 pixels are 20 points, 90 pixels 30
    report = audit(screen(el(0, "Close", bounds=(100, 100, 160, 160)),
                          el(1, "Help", bounds=(162, 100, 252, 190)),  # right beside it
                          el(2, "Open", bounds=(0, 200, 400, 400)), units=XXHDPI))
    small = [f for f in report.findings if f.kind == "small_target"]
    tight = [f for f in report.findings if f.kind == "tight_target"]
    # the rule (WCAG 2.5.8) asks for 24 by 24; under 48 is only less than Android advises
    assert [f.index for f in small] == [0]
    assert "is 20 by 20 points; the rule asks for at least 24 by 24" in small[0].detail
    assert [f.index for f in tight] == [1]
    assert "is 30 by 30 points; the platform advises at least 48 by 48" in tight[0].detail



def test_a_small_target_with_room_around_it_does_not_break_the_rule() -> None:
    """WCAG 2.5.8 lets a target under 24 points be when a circle 24 points across at its
    middle touches no other target. It is still less than the platforms advise."""
    alone = audit(screen(el(0, "Close", bounds=(500, 500, 554, 554)),
                         el(1, "Open", bounds=(0, 1200, 400, 1400))))
    kinds = {f.index: f.kind for f in alone.findings if "target" in f.kind}
    assert kinds == {0: "tight_target"}



def test_a_tiny_control_is_small_unless_an_edge_cut_it_off() -> None:
    """Eight points across in the middle of the screen is a target nobody can hit, not a
    sliver of something scrolled away. At the edge of the screen or of its list, it is."""
    wide = (0, 0, 1080, 2400)
    tiny = audit(screen(el(0, "", cls="android.widget.FrameLayout", clickable=False, bounds=wide),
                        el(1, "Dot", bounds=(500, 500, 522, 522)),
                        el(2, "Next", bounds=(524, 500, 624, 600))))
    assert [f.index for f in tiny.findings if f.kind == "small_target"] == [1]
    listed = el(0, "", cls="RecyclerView", clickable=False, scrollable=True,
                bounds=(0, 300, 1080, 2000))
    cut = audit(screen(listed, el(1, "Last row", bounds=(0, 1990, 1080, 2000)),
                       el(2, "Row", bounds=(0, 1700, 1080, 1990))))
    assert [f for f in cut.findings if "target" in f.kind] == []



def test_points_are_worked_out_from_the_shorter_side_whichever_way_the_phone_is_held() -> None:
    button = el(0, "Play", bounds=(100, 100, 230, 230))      # 48 points on a 1080-wide phone
    sideways = Observation(png=b"", elements=(button,), foreground="com.example",
                           size=(2400, 1080))
    assert [f for f in audit(sideways).findings if "target" in f.kind] == []
    assert audit(screen(el(0, "Close", bounds=(0, 0, 80, 80))), points_per_pixel=1.0).findings == []



def test_the_stop_for_a_tapped_text_is_the_control_around_it() -> None:
    stops = announce(HOME.elements)
    assert stop_for(5, HOME.elements, stops).text == "Saved, button"      # type: ignore[union-attr]
    assert stop_for(99, HOME.elements, stops) is None



def listener(picks: list[int], seen: list[Request]) -> FakeLLM:
    answers = iter(picks)

    def answer(request: Request) -> dict[str, Any]:
        seen.append(request)
        return {"pick": next(answers), "sure": True, "trouble": ""}

    return FakeLLM(answer, cost_usd=0.01)



def test_the_listener_gets_only_what_is_read_out_never_the_picture() -> None:
    seen: list[Request] = []
    pick = find(listener([1], seen), HOME, "the search screen", doing="look something up")
    assert (pick.index, pick.heard) == (1, "Search Wikipedia, button")
    assert seen[0].images == ()
    assert "1. Search Wikipedia, button" in seen[0].prompt
    assert "2. unlabeled, button" in seen[0].prompt
    assert "You want to get to: the search screen" in seen[0].prompt



def test_a_journey_every_step_of_which_is_found_can_be_done() -> None:
    seen: list[Request] = []
    result = walk(listener([1, 4], seen), "Read a saved article", "open the saved list", [
        StepView(HOME, "tap", target=1, name="Home", leads_to="Search"),
        StepView(HOME, "scroll", name="Home"),                       # needs no control
        StepView(HOME, "tap", target=5, name="Home", leads_to="Saved list")])
    assert result.verdict == "can be done"
    assert [s.outcome for s in result.steps] == ["found", "skipped", "found"]
    assert len(seen) == 2                                # the scroll cost no call
    assert result.cost_usd == 0.02
    assert "1 other control on the way has no name" in result.summary



def test_a_needed_control_with_no_name_blocks_without_asking_the_model() -> None:
    seen: list[Request] = []
    result = walk(listener([], seen), "Open the menu", "", [
        StepView(HOME, "tap", target=2, name="Home", leads_to="Menu")])
    assert result.verdict == "blocked"
    assert result.steps[0].outcome == "unlabeled"
    assert "blocked at step 1 (Home)" in result.summary
    assert seen == []



def test_picking_another_control_is_misled_and_picking_none_is_not_checked() -> None:
    """One listen that picks nothing ("I'm already on the target screen") does not show
    the control cannot be found by ear: the control is there, with a name. That step is
    not checked, never a block."""
    misled = walk(listener([1], []), "Saved", "", [
        StepView(HOME, "tap", target=4, name="Home", leads_to="Saved list")])
    assert (misled.verdict, misled.steps[0].outcome) == ("hard", "misled")
    assert misled.steps[0].picked == "Search Wikipedia, button"
    none = walk(listener([-1], []), "Saved", "", [
        StepView(HOME, "tap", target=4, name="Home", leads_to="Saved list")])
    assert (none.verdict, none.steps[0].outcome) == ("not checked", "not checked")
    assert "the listener picked nothing" in none.summary
    # lost is for a control that is not among the screen reader's stops at all
    lost = walk(listener([], []), "Saved", "", [
        StepView(HOME, "tap", target=0, name="Home", leads_to="Saved list")])
    assert (lost.verdict, lost.steps[0].outcome) == ("blocked", "lost")
    assert "the simulated screen reader" in lost.steps[0].why



def test_a_pick_the_listener_was_not_sure_of_is_not_checked() -> None:
    """"The task does not say which length": a pick the listener was unsure of shows an
    unclear task, not a misleading name."""
    def unsure(request: Request) -> dict[str, Any]:
        return {"pick": 1, "sure": False, "trouble": "the task does not say which"}

    result = walk(FakeLLM(unsure), "Saved", "", [
        StepView(HOME, "tap", target=4, name="Home", leads_to="Saved list")])
    assert (result.verdict, result.steps[0].outcome) == ("not checked", "not checked")



def test_a_step_the_model_fails_on_is_not_checked_and_what_code_read_is_kept() -> None:
    """The model answers for the first step and fails on the second: the first step is
    kept, the button with no name is still reported, and the result says the model failed."""
    asked: list[Request] = []

    def answer(request: Request) -> dict[str, Any]:
        asked.append(request)
        if len(asked) > 1:
            raise LLMError("timed out")
        return {"pick": 1, "sure": True, "trouble": ""}

    replay = walk(FakeLLM(answer), "Saved", "", [
        StepView(HOME, "tap", target=1, name="Home", leads_to="Search"),
        StepView(HOME, "tap", target=5, name="Home", leads_to="Saved list")])
    assert [s.outcome for s in replay.steps] == ["found", "not checked"]
    assert replay.unanswered == 1
    assert "the model could not answer for it" in replay.summary

    asked.clear()
    walked = Walked(id="a", name="Saved", ended="completed", steps=(
        Step(name="Home", screen=HOME, kind="tap", target=1),
        Step(name="Home", screen=HOME, kind="tap", target=5)))
    judge = modules.find("reader").judge
    assert judge is not None
    result = judge(Tools(FakeLLM(answer)), walked)
    assert result.verdict == FAILS                       # the button with no name, read by code
    assert "unlabeled_image" in [f.kind for f in result.findings]
    assert not any(f.by_model for f in result.findings)
    assert result.facts[MODEL_FAILED] == 1


def test_after_three_failed_steps_in_a_row_the_model_is_not_asked_again() -> None:
    """A failing call can take two tries of ten minutes: a long walk must not wait for
    every step. The steps left are read by code, not checked, and the summary says so."""
    asked: list[Request] = []

    def times_out(request: Request) -> dict[str, Any]:
        asked.append(request)
        raise LLMError("timed out")

    six = [StepView(HOME, "tap", target=1, name="Home", leads_to="Search")] * 6
    replay = walk(FakeLLM(times_out), "Saved", "", six)
    assert len(asked) == GIVE_UP_AFTER * 2               # two tries a step, three steps
    assert [s.outcome for s in replay.steps] == ["not checked"] * 6
    assert [s.why for s in replay.steps[3:]] == [NOT_ASKED] * 3
    assert replay.unanswered == 6
    assert "was not asked for the 3 steps after them" in replay.summary
    assert replay.steps[0].findings                      # what code reads is kept on every step
    assert replay.steps[5].findings

    # a step the model answers in between starts the count again: every step is asked
    asked.clear()

    def now_and_then(request: Request) -> dict[str, Any]:
        asked.append(request)
        if "ANSWER" not in request.prompt:
            raise LLMError("timed out")
        return {"pick": 1, "sure": True, "trouble": ""}

    fails = StepView(HOME, "tap", target=1, name="Home", leads_to="Search")
    answers = StepView(HOME, "tap", target=1, name="Home", leads_to="ANSWER")
    replay = walk(FakeLLM(now_and_then), "Saved", "", [fails, fails, answers, fails, fails])
    assert [s.outcome for s in replay.steps] == ["not checked", "not checked", "found",
                                                 "not checked", "not checked"]
    assert len(asked) == 9                               # 4 failing steps twice, 1 answered
    assert "was not asked" not in replay.summary


def test_a_plan_limit_in_the_replay_still_stops_the_check() -> None:
    def limit(request: Request) -> dict[str, Any]:
        raise PlanLimitError("come back later")

    with pytest.raises(PlanLimitError):
        walk(FakeLLM(limit), "Saved", "", [
            StepView(HOME, "tap", target=1, name="Home", leads_to="Search")])



def test_a_journey_with_nothing_to_check_says_so() -> None:
    result = walk(listener([], []), "Scroll", "",
                  [StepView(HOME, "scroll"), StepView(HOME, "back")])
    assert result.verdict == "not checked"
    assert result.to_dict()["steps"][0]["outcome"] == "skipped"



def test_a_link_inside_a_sentence_and_a_cut_off_row_are_not_small_targets() -> None:
    """WCAG's target-size rule exempts links in running text; a sliver is scrolled away."""
    report = audit(screen(
        el(0, "The Moon is Earth's only", clickable=False, bounds=(40, 400, 700, 460)),
        el(1, "natural satellite", bounds=(700, 400, 1000, 460)),            # a link in the line
        el(2, "[20]", bounds=(1000, 400, 1060, 460)),                        # a reference mark
        el(3, "Next result", bounds=(0, 2396, 1080, 2400)),                  # 1.5 points showing
        el(4, "Close", bounds=(40, 800, 120, 880))))                         # a real small button
    small = [f.index for f in report.findings if f.kind in ("small_target", "tight_target")]
    vague = [f.index for f in report.findings if f.kind == "vague_label"]
    assert small == [4]
    assert vague == []                                   # "[20]" is read in its sentence



def test_a_switch_inside_its_row_is_read_with_the_row() -> None:
    """A settings row: the row is pressed, the switch in it shows the state. A screen reader
    says them as one item; they are not a button and a nameless switch."""
    row = el(0, "Show images", cls="android.widget.LinearLayout", bounds=(0, 400, 1080, 560))
    switch = el(1, "", cls="androidx.appcompat.widget.SwitchCompat", clickable=False,
                checkable=True, checked=True, bounds=(900, 440, 1040, 520))
    settings = screen(row, switch)
    assert [s.text for s in announce(settings.elements)] == ["Show images, switch, checked"]
    assert audit(settings).findings == []
    alone = screen(el(0, "", cls="android.widget.Switch", checkable=True,
                      bounds=(900, 440, 1040, 580)))
    assert [f.kind for f in audit(alone).findings] == ["unlabeled"]    # a switch with no row



def test_a_switch_that_is_its_own_stop_in_a_named_row_is_found_by_its_row() -> None:
    """A settings row whose switch is a stop of its own: the row is read out with its name
    and pressing it flips the switch. Nobody is blocked, and a switch is not a picture
    (1.1.1): a switch with no name and no row is filed as unlabeled, under 4.1.2 only."""
    row = el(0, "Show link previews", cls="android.widget.LinearLayout",
             bounds=(0, 400, 1080, 560))
    switch = el(1, "", cls="androidx.appcompat.widget.SwitchCompat", checkable=True,
                checked=True, bounds=(900, 440, 1040, 520))
    settings = screen(row, switch)
    assert [s.text for s in announce(settings.elements)][1] == "unlabeled, switch, checked"
    assert [f.kind for f in audit(settings).findings if f.severity == "blocks"] == []
    replay = walk(listener([1], []), "Turn off previews", "", [
        StepView(settings, "tap", target=1, name="Settings", leads_to="Previews off")])
    assert (replay.verdict, replay.steps[0].outcome) == ("can be done", "found")
    rules = modules.rules()["reader"]
    assert rules["unlabeled"] == ("4.1.2",)
    assert rules["unlabeled_image"] == ("1.1.1", "4.1.2")      # an icon with no name
    icon = audit(screen(el(0, "", cls="android.widget.ImageButton", bounds=(400, 400, 560, 560))))
    assert [f.kind for f in icon.findings] == ["unlabeled_image"]



def test_a_reading_order_that_jumps_is_filed_once() -> None:
    assert modules.rules()["reader"]["order_jump"] == ("1.3.2",)



def test_a_row_cut_off_by_its_list_is_neither_small_nor_unlabeled() -> None:
    """A row scrolled almost out of its list shows a strip 14 points tall, and its label
    has scrolled away: that is how a list looks, not a small or a nameless control."""
    listed = el(0, "", cls="androidx.recyclerview.widget.RecyclerView", clickable=False,
                scrollable=True, bounds=(0, 300, 1080, 2000))
    above = el(1, "Moon", bounds=(42, 1800, 1038, 1963))
    cut = el(2, "Earth", bounds=(42, 1963, 1038, 2000))           # 14 points showing
    nameless = el(3, "", cls="android.widget.LinearLayout", bounds=(0, 300, 1080, 330))
    report = audit(screen(listed, above, cut, nameless))
    assert [(f.kind, f.index) for f in report.findings
            if f.kind in ("small_target", "unlabeled")] == []



def test_web_content_is_not_judged_and_the_result_says_so() -> None:
    """The simulated reader does not model a web page inside the app (TalkBack hands it to
    the browser engine): nothing in it is a finding, and a step that used it is not
    checked. What the app draws over the page is judged as before."""
    page = screen(
        el(0, "", cls="android.webkit.WebView", clickable=False, bounds=(0, 200, 1080, 2200)),
        el(1, "", cls="android.view.View", bounds=(910, 1252, 1039, 1380)),     # no name
        el(2, "tidal forces", cls="android.view.View", bounds=(391, 1974, 593, 2026)),
        el(3, "", cls="android.widget.ImageButton", resource_id="com.example:id/up",
           bounds=(0, 60, 140, 190)))                                           # the app's own
    report = audit(page)
    assert report.embedded == frozenset({1, 2})
    assert [(f.kind, f.index) for f in report.findings if f.severity == "blocks"] == [
        ("unlabeled_image", 3)]
    assert not [f for f in report.findings if f.index in (1, 2)]
    assert report.to_dict()["not_judged"] == 2
    replay = walk(listener([], []), "Read", "", [
        StepView(page, "tap", target=2, name="Article", leads_to="Tides")])
    assert replay.steps[0].outcome == "not checked"
    assert "web page" in replay.steps[0].why
    reader = modules.find("reader")
    assert reader.judge_shot is not None
    shot = reader.judge_shot(Tools(None), Shot(PNG, page, "Article"))
    assert "2 items in web content not judged" in shot.summary



def test_map_pins_are_not_held_to_the_target_size() -> None:
    """A pin is where it is because of what it marks (2.5.8's essential exception), so
    hundreds of small pins are not small targets. Their names are still heard."""
    pins = [el(i, "Map Marker", cls="android.view.View",
               bounds=(100 + 40 * i, 500, 130 + 40 * i, 530)) for i in range(1, 6)]
    shown = screen(el(0, "", desc="Google Map", cls="android.view.TextureView",
                      clickable=False, bounds=(0, 0, 1080, 2400)), *pins)
    kinds = {f.kind for f in audit(shown).findings}
    assert "small_target" not in kinds
    assert "same_label" in kinds



def test_a_control_past_the_stops_the_listener_hears_is_not_checked() -> None:
    """The listener hears the first 120 stops. A control after them cannot be picked, and
    that is the tool's limit, not the app's: not checked, and no model is asked."""
    seen: list[Request] = []
    elements = marker_map(300)
    replay = walk(listener([-1], seen), "Stop details", "", [
        StepView(screen(*elements), "tap", target=300, name="Map", leads_to="Stop")])
    assert replay.steps[0].outcome == "not checked"
    assert seen == []



def test_a_tap_on_a_point_with_no_element_is_said_not_checked() -> None:
    replay = walk(listener([4], []), "Saved", "", [
        StepView(HOME, "tap", target=4, name="Home", leads_to="Saved list"),
        StepView(HOME, "tap", target=-1, name="Home", leads_to="Saved list")])
    assert replay.verdict == "can be done"
    assert [s.outcome for s in replay.steps] == ["found", "not checked"]
    assert "1 step not checked" in replay.summary



def test_a_nameless_frame_around_other_items_is_not_a_stop() -> None:
    scrim = el(0, "", cls="android.view.View", bounds=(0, 0, 1080, 2400))
    inside = el(1, "Close", bounds=(40, 200, 400, 400))
    assert [s.text for s in announce((scrim, inside))] == ["Close, button"]
    assert audit(screen(scrim, inside)).findings == []



def test_the_kind_of_control_goes_by_whole_words_of_its_class() -> None:
    def kind(cls: str, **more: Any) -> str:
        return announce((el(0, "x", cls=cls, **more),))[0].role

    assert kind("android.widget.Switch") == "switch"
    assert kind("androidx.appcompat.widget.SwitchCompat") == "switch"
    assert kind("XCUIElementTypeSwitch") == "switch"
    assert kind("android.widget.ViewSwitcher") == "button"        # not a switch
    assert kind("android.widget.TableRow") == "button"            # not a tab
    assert kind("android.widget.ImageView", clickable=False) == "image"
    assert kind("android.widget.ImageButton") == "button"



def test_real_words_and_keypad_digits_are_not_vague_names() -> None:
    words = audit(screen(*(el(i, label, bounds=(0, 300 * i, 400, 300 * i + 200))
                           for i, label in enumerate(["None", "View", "Item", "Icon"]))))
    assert [f for f in words.findings if f.kind == "vague_label"] == []
    keypad = audit(screen(*(el(i, str(i), bounds=(300 * (i % 3), 300 * (i // 3),
                                                  300 * (i % 3) + 200, 300 * (i // 3) + 200))
                            for i in range(9))))
    assert [f for f in keypad.findings if f.kind == "vague_label"] == []



def test_a_small_button_at_the_end_of_a_heading_is_still_a_small_target() -> None:
    report = audit(screen(
        el(0, "Recent searches", clickable=False, bounds=(40, 400, 500, 480)),
        el(1, "Clear", bounds=(900, 400, 1040, 480))))               # 52 by 30 points, far away
    assert [f.index for f in report.findings if f.kind == "tight_target"] == [1]



def test_the_comfortable_target_is_the_platforms_own() -> None:
    """Android advises 48 dp, iOS 44 points: a 46-point control is tight on Android only."""
    shot = screen(el(0, "Help", bounds=(0, 0, 124, 124)),             # about 46 points
                  el(1, "Open", bounds=(0, 300, 400, 500)))
    on_android = [f.index for f in audit(shot).findings if f.kind == "tight_target"]
    on_ios = [f.index for f in audit(shot, platform=IOS).findings if f.kind == "tight_target"]
    assert (on_android, on_ios) == ([0], [])



PIXEL = 160 / 420            # 1080 pixels at 420 dpi: the emulator journey walks on



def test_a_48_dp_button_is_comfortable_on_android_and_a_40_dp_one_is_tight() -> None:
    """Measured with the density the phone reported, Android's own 48 dp button is not
    tight; a 40 dp one is."""
    shot = screen(el(0, "Play", bounds=(100, 100, 226, 226)),          # 126 px: 48 dp
                  el(1, "Stop", bounds=(400, 100, 505, 205)),          # 105 px: 40 dp
                  el(2, "Open", bounds=(0, 600, 1080, 900)), units=PIXEL)
    tight = [f for f in audit(shot).findings if f.kind == "tight_target"]
    assert [f.index for f in tight] == [1]
    assert tight[0].detail.startswith('"Stop" is 40 by 40 points; the platform advises')
    assert screen_from_dict(screen_to_dict(shot)).units_per_pixel == PIXEL   # kept when saved



def test_the_ios_rule_is_44_points_measured_with_the_density() -> None:
    shot = screen(el(0, "Play", bounds=(100, 100, 232, 232)),          # 44 points
                  el(1, "Stop", bounds=(400, 100, 526, 226)),          # 42 points
                  el(2, "Open", bounds=(0, 600, 1080, 900)), units=1 / 3)
    tight = [f.index for f in audit(shot, platform=IOS).findings if f.kind == "tight_target"]
    assert tight == [1]



def test_a_screen_saved_without_its_density_is_measured_by_a_guess_that_says_so() -> None:
    """An older walk saved no density: its shorter side is taken to be a typical phone of
    its platform (412 dp on Android, 390 points on iOS), and the finding says it guessed."""
    saved = screen_to_dict(screen(el(0, "Play", bounds=(100, 100, 226, 226)),     # 48 dp
                                  el(1, "Stop", bounds=(400, 100, 505, 205)),     # 40 dp
                                  el(2, "Open", bounds=(0, 600, 1080, 900))))
    del saved["units_per_pixel"]
    old = screen_from_dict(saved)
    assert old.units_per_pixel is None
    tight = [f for f in audit(old).findings if f.kind == "tight_target"]
    assert [f.index for f in tight] == [1]
    assert "is about 40 by 40 points (a guess: the screen's density was not saved)" \
        in tight[0].detail
    # on iOS the same pixels are fewer points: 390 across instead of 412
    on_ios = [f for f in audit(old, platform=IOS).findings if f.kind == "tight_target"]
    assert [f.index for f in on_ios] == [1]  # 126 px is 45.5 points: over iOS's 44
    # 37.9 points: a size is cut to a whole point, never rounded up to look bigger
    assert "is about 37 by 37 points (a guess" in on_ios[0].detail



# ---- a long screen, read in parts -------------------------------------------------------------
def marker_map(count: int = 300, package: str = "com.example") -> list[Element]:
    """A map with `count` - 1 markers of one name, read before the one control that
    matters (item `count`)."""
    bg = el(0, "", cls="android.widget.FrameLayout", clickable=False, package=package,
            bounds=(0, 0, 1080, 2400))
    markers = [el(i, "Map Marker", cls="android.view.View", package=package,
                  bounds=(20 + 30 * (i % 30), 300 + 40 * (i // 30),
                          45 + 30 * (i % 30), 330 + 40 * (i // 30)))
               for i in range(1, count)]
    details = el(count, "Stop details", package=package, bounds=(100, 2000, 980, 2150))
    return [bg, *markers, details]



def test_by_ear_a_long_screen_is_read_in_parts_the_agent_asks_for() -> None:
    ear, obs = ByEar(), screen(*marker_map())
    first, _ = ear.describe(obs)
    assert first.count("\n[") == MAX_STOPS
    assert "[300]" not in first
    assert "\"more\"" in first
    assert ear.read_on("press it") == ""                     # not a request to read on
    assert "items 121 to 240 of 300" in ear.read_on("more")
    second, _ = ear.describe(obs)
    assert "[121]" in second
    assert "[120]" not in second
    assert "\"start\"" in second
    assert "items 300 to 300" in ear.read_on("from 300")
    third, _ = ear.describe(obs)
    assert "[300] Stop details, button" in third
    assert "no more items" in ear.read_on("more")
    again, _ = ear.describe(obs)                             # any other move: from the top
    assert "[1] Map Marker" in again
    assert "[300]" not in again

