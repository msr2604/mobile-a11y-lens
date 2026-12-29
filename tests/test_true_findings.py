"""A check must not blame an app for what the check got wrong: each test here is a false
finding that real walks produced (December 2026)."""

import io
from collections.abc import Callable
from typing import Any

import pytest
from journey_core.llm import Request
from journey_core.platform import IOS
from journey_core.screen import Element, Observation
from journey_core.testing import PNG, FakeLLM, el
from PIL import Image, ImageDraw, ImageFont

from a11y_lens.colors import COLOURS, measure, measure_parts
from a11y_lens.keys import KEYS
from a11y_lens.localization import LOCALIZATION
from a11y_lens.module import Shot, Step, Tools, Walked
from a11y_lens.screenreader import BY_EAR, READER, audit

SIZE = (1080, 2400)


def screen(*elements: Element, **more: Any) -> Observation:
    return Observation(png=PNG, elements=elements, foreground="app", size=SIZE, **more)


def must_not_ask(request: Request) -> dict[str, Any]:
    raise AssertionError("the model was asked")


def words(*texts: str) -> Observation:
    return screen(*(el(n, text, clickable=False, bounds=(0, 100 * n, 900, 100 * n + 90))
                    for n, text in enumerate(texts)))


def walked(*steps: Step, **more: Any) -> Walked:
    return Walked(id="a", name="A", ended="completed", steps=steps, **more)


# ---- another language ------------------------------------------------------------------------
def french(seen: Observation, light: Observation) -> Walked:
    def picture() -> bytes:
        return PNG

    return walked(Step("Home", seen, picture), options={"language": "fr"},
                  reference=walked(Step("Home", light, picture)))


def test_an_app_that_stayed_in_english_is_one_fact_not_a_fault_per_text() -> None:
    """OneBusAway has no French: its English texts are not "left untranslated"."""
    light = words("Recent stops", "Starred routes", "Plan a trip", "Search")
    result = LOCALIZATION.judge(Tools(FakeLLM(must_not_ask)), french(light, light))
    assert (result.verdict, result.findings) == ("not checked", ())
    assert "stayed in its first language" in result.summary


def test_a_half_translated_app_is_still_judged() -> None:
    light = words("Recent stops", "Starred routes", "Plan a trip", "Search")
    shown = words("Arrêts récents", "Starred routes", "Plan a trip", "Rechercher")
    asked: list[Request] = []

    def answer(request: Request) -> dict[str, Any]:
        asked.append(request)
        return {"findings": [], "summary": "fine"}

    LOCALIZATION.judge(Tools(FakeLLM(answer)), french(shown, light))
    assert len(asked) == 1


# ---- what the app keeps from screen readers --------------------------------------------------
def test_a_closed_side_menu_is_on_no_readers_way() -> None:
    """Joplin's closed menu made every one of its "order jumps"."""
    page = el(0, "Article", clickable=False, bounds=(0, 600, 1080, 2000))
    trash = el(1, "Trash", bounds=(0, 100, 400, 300))
    assert [f.kind for f in audit(screen(page, trash)).findings] == ["order_jump"]
    trash.hidden = True
    report = audit(screen(page, trash))
    assert [s.label for s in report.stops] == ["Article"]
    assert report.findings == []


def picture(back: tuple[int, int, int], box: tuple[int, int, int, int],
            ink: tuple[int, int, int]) -> bytes:
    image = pytest.importorskip("PIL.Image").new("RGB", SIZE, back)
    x1, y1, x2, y2 = box
    for x in range(x1 + 10, x2 - 10, 12):
        image.paste(ink, (x, y1 + 20, x + 6, y2 - 20))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


BOX = (100, 400, 500, 480)
FAINT = picture((255, 255, 255), BOX, (170, 170, 170)) if pytest.importorskip("PIL") else b""


def test_text_kept_from_the_reader_is_handed_on_and_never_failed_by_code() -> None:
    text = el(0, "Trash", clickable=False, bounds=BOX)
    assert [m.passes for m in measure(FAINT, (text,))] == [False]
    text.hidden = True
    assert [(m.passes, m.hidden) for m in measure(FAINT, (text,))] == [(None, True)]


def shot_verdict(seen: Observation, tools: Tools) -> tuple[str, list[str]]:
    result = COLOURS.judge_shot(tools, Shot(FAINT, seen, name="Home"))  # type: ignore[misc]
    return result.verdict, [f.kind for f in result.findings]


def test_what_the_keyboard_covers_is_not_measured() -> None:
    """Wikipedia's "Moon" was measured on the keys drawn over it."""
    text = el(0, "Moon", clickable=False, bounds=BOX)
    assert shot_verdict(screen(text), Tools(None)) == ("fails", ["contrast"])
    covered = screen(text, keyboard=True, keyboard_top=300)
    # ...and a screen where nothing could be measured is never "no problem found"
    assert shot_verdict(covered, Tools(None)) == ("not checked", [])


def test_a_line_behind_a_bar_of_buttons_is_not_measured_by_their_letters() -> None:
    """Joplin's log on iOS: the list goes on under two buttons side by side, and the middle
    of a line falls in the gap between them. The buttons' blue is their own."""
    image = Image.new("RGB", (1200, 600), "white")
    draw = ImageDraw.Draw(image)
    draw.text((200, 505), "Refresh", fill="#5aa9ff", font=ImageFont.load_default(40))
    draw.text((800, 505), "Errors only", fill="#5aa9ff", font=ImageFont.load_default(40))
    out = io.BytesIO()
    image.save(out, "PNG")

    def text(n: int, words: str, top: int) -> Element:
        return Element(n, "StaticText", desc=words, bounds=(0, top, 1200, top + 72))

    line = text(0, "12:00 a line of the log", 490)
    twice = text(1, "12:00 a line of the log", 490)
    far = [text(n, f"line {n}", 600 + 72 * n) for n in range(2, 200)]     # scrolled away
    bar = [Element(200, "Button", desc="Refresh", clickable=True, bounds=(0, 480, 596, 560)),
           Element(201, "Button", desc="Errors only", clickable=True,
                   bounds=(604, 480, 1200, 560)),
           Element(202, "StaticText", desc="Refresh", bounds=(190, 495, 380, 555))]
    notes: list[str] = []
    found = {m.text: m.passes for m in measure(out.getvalue(), [line, twice, *far, *bar],
                                               platform=IOS, notes=notes)}
    assert found == {"Refresh": False, "12:00 a line of the log": None}
    assert notes == []
    # one button over a part of it, and none of the line drawn beside it: not judged either
    image.paste("white", (0, 480, 596, 560))
    out = io.BytesIO()
    image.save(out, "PNG")
    assert [m.passes for m in measure(out.getvalue(), [line, bar[1]], platform=IOS)] == [None]


def test_text_partly_under_a_button_is_judged_by_what_is_left_of_it() -> None:
    def passes(colour: str) -> list[bool | None]:
        image = Image.new("RGB", (1000, 200), "white")
        draw = ImageDraw.Draw(image)
        draw.text((20, 60), "A long line of the page", fill=colour,
                  font=ImageFont.load_default(36))
        draw.rectangle((700, 40, 1000, 140), fill="#999999")     # a floating button
        out = io.BytesIO()
        image.save(out, "PNG")
        return [m.passes for m in measure(out.getvalue(), [
            el(0, "A long line of the page", clickable=False, bounds=(0, 50, 900, 110)),
            Element(1, "android.widget.Button", clickable=True, bounds=(700, 40, 1000, 140)),
        ], points_per_pixel=0.4)]

    assert passes("#111111") == [True]
    assert passes("#aaaaaa") == [False]          # faint text is still found


def test_a_dot_between_two_texts_is_decoration() -> None:
    """OneBusAway, "5:25 PM · on time · Empty": the pale dots failed as text."""
    def judged(text: str) -> list[bool | None]:
        return [c.passes for c in measure(FAINT, (el(0, text, bounds=BOX),))]
    assert judged("Faint words") == [False]
    assert judged("·") == judged(" | ") == []


def test_a_row_scrolled_out_of_its_sheet_is_not_measured() -> None:
    """OneBusAway: a departure below the end of the sheet failed for a map's label."""
    def judged(end: int, in_list: bool = True) -> list[bool | None]:
        sheet = Element(0, "CollectionView", scrollable=True, bounds=(0, 100, 1080, end))
        row = Element(1, "StaticText", desc="Faint words", in_list=in_list, bounds=BOX)
        return [c.passes for c in measure(FAINT, (sheet, row), platform=IOS)]
    assert judged(BOX[3]) == [False]
    assert judged(BOX[1] + 10) == []
    assert judged(BOX[1] + 10, in_list=False) == [False]     # not the sheet's: drawn over it


def test_a_heading_and_the_field_below_it_are_not_two_controls() -> None:
    """OneBusAway, "Add Bookmark": iOS lists the heading's row as a cell, like any other."""
    def cell(n: int, top: int, *words: str) -> Element:
        return Element(n, "Cell", clickable=True, child_text=list(words),
                       bounds=(48, top, 1032, top + 150))

    def same(*elements: Element) -> bool:
        return "same_label" in [f.kind for f in audit(screen(*elements), platform=IOS).findings]
    field = Element(2, "TextField", desc="Name", text="Home", clickable=True, editable=True,
                    bounds=(96, 590, 990, 660))
    value = Element(2, "Button", desc="Name", clickable=True, bounds=(48, 550, 1032, 700))
    assert not same(cell(0, 400, "Name"), cell(1, 550, "Name"), field)
    assert not same(cell(0, 400, "Name"), cell(1, 550, "Name", "1_754"), value)
    assert same(cell(0, 400, "Name"), cell(1, 550, "Name"))          # two rows, nothing more


def test_a_gradient_where_the_text_was_is_not_faint_text() -> None:
    """Pocket Casts: the list behind the player was measured on the player's gradient."""
    image = pytest.importorskip("PIL.Image").new("RGB", SIZE)
    for x in range(SIZE[0]):
        image.paste((90 + x // 12, 90 + x // 12, 100), (x, 0, x + 1, SIZE[1]))
    out = io.BytesIO()
    image.save(out, "PNG")
    found = measure(out.getvalue(), (el(0, "1h 16m", clickable=False, bounds=(0, 400, 1000, 480)),))
    assert [m.passes for m in found] == [None]


# ---- iOS -------------------------------------------------------------------------------------
def test_on_ios_the_words_of_a_text_are_measured_as_text() -> None:
    label = Element(0, "StaticText", desc="SHOW ALL", bounds=BOX)
    assert [(m.text, m.passes) for m in measure(FAINT, (label,), platform=IOS)] == [
        ("SHOW ALL", False)]


def test_a_button_with_words_is_not_an_icon() -> None:
    button = Element(0, "Button", desc="SHOW ALL", clickable=True, bounds=BOX)
    inside = Element(1, "StaticText", desc="SHOW ALL", bounds=BOX, owner=0)
    tall = Element(0, "Button", desc="Back", clickable=True, bounds=(100, 400, 360, 480))
    assert measure_parts(FAINT, (button, inside), IOS) == []
    assert [p.kind for p in measure_parts(FAINT, (tall,), IOS)] == ["icon"]
    tall.desc = "Sheet Grabber"                  # the system's own part, not the app's
    assert measure_parts(FAINT, (tall,), IOS) == []


def test_keyboard_focus_is_not_judged_where_the_platform_does_not_tell_it() -> None:
    seen = screen(Element(0, "StaticText", desc="Settings", bounds=BOX),
                  Element(1, "Button", desc="Back", clickable=True, focusable=True,
                          bounds=(0, 0, 100, 100)))
    tools = Tools(None, platform=IOS)
    result = KEYS.judge(tools, walked(Step("Home", seen, kind="tap", target=0)))
    assert (result.verdict, result.findings) == ("not checked", ())
    assert "Full Keyboard Access" in result.summary


def test_a_text_that_works_as_a_button_lacks_a_role() -> None:
    seen = screen(Element(0, "StaticText", desc="Settings", bounds=BOX))
    result = READER.judge(Tools(None, platform=IOS),
                          walked(Step("Home", seen, kind="tap", target=0)))
    assert "no_role" in [f.kind for f in result.findings]
    assert READER.rules["no_role"] == ("4.1.2",)


def test_a_row_and_the_switch_in_it_are_one_thing() -> None:
    row = Element(0, "Cell", desc="Dark mode", clickable=True, bounds=(0, 400, 1080, 560))
    switch = Element(1, "Switch", desc="Dark mode", clickable=True, checkable=True,
                     bounds=(800, 420, 1040, 540))
    other = Element(2, "Cell", desc="Dark mode", clickable=True, bounds=(0, 700, 1080, 860))

    def same(*elements: Element) -> bool:
        return "same_label" in [f.kind for f in audit(screen(*elements), platform=IOS).findings]

    assert not same(row, switch)
    assert same(row, other)


def test_one_control_listed_several_times_is_one_control() -> None:
    """Pocket Casts on iOS: a menu's cell and the button that fills it. Joplin on iOS: the
    same table cell four times over."""
    def same(*elements: Element) -> list[str]:
        return [f.detail for f in audit(screen(*elements), platform=IOS).findings
                if f.kind == "same_label"]

    def cell(index: int, top: int, kind: str = "Cell") -> Element:
        return Element(index, kind, desc="Logs", clickable=True, bounds=(0, top, 900, top + 126))

    assert same(cell(0, 400), cell(1, 400, "Button")) == []
    assert same(*(cell(n, 400) for n in range(4))) == []
    # a second one elsewhere is still a second one, and each place counts once
    [found] = same(cell(0, 400), cell(1, 400, "Button"), cell(2, 700), cell(3, 700, "Button"))
    assert found.startswith("2 controls")


def test_what_lies_below_the_screen_is_not_judged_yet() -> None:
    far = Element(0, "Switch", clickable=True, checkable=True, bounds=(800, 3000, 1040, 3120))
    assert audit(screen(far), platform=IOS).findings == []


# ---- size ------------------------------------------------------------------------------------
def small(*boxes: tuple[int, int, int, int]) -> list[str]:
    seen = screen(*(el(n, f"Item {n}", bounds=b) for n, b in enumerate(boxes)),
                  units_per_pixel=0.5)
    return [f.kind for f in audit(seen).findings]


def test_two_small_controls_need_room_between_their_circles() -> None:
    """2.5.8: a circle around one small control may not touch the circle of another."""
    assert small((100, 400, 140, 440), (145, 400, 185, 440)) == ["small_target"] * 2
    assert "small_target" not in small((100, 400, 140, 440), (400, 400, 440, 440))


def test_a_row_half_under_the_tab_bar_is_not_a_small_one() -> None:
    row = (0, 2180, 1080, 2216)
    assert "small_target" in small(row, (0, 2217, 1080, 2300))
    assert "small_target" not in small(row, (0, 2216, 1080, 2400))


def test_what_is_left_of_a_control_scrolled_away_is_not_its_size() -> None:
    tab = (100, 2100, 400, 2300)
    assert "small_target" not in small((120, 2180, 320, 2216), tab)      # behind a tab
    assert "small_target" not in small((0, 400, 1080, 404), (0, 405, 1080, 600))


def test_reading_order_is_not_guessed_on_ios() -> None:
    page = Element(0, "Cell", desc="Article", clickable=True, bounds=(0, 600, 1080, 2000))
    back = Element(1, "Button", desc="Back", clickable=True, bounds=(0, 100, 400, 300))
    assert "order_jump" in [f.kind for f in audit(screen(page, back)).findings]
    assert audit(screen(page, back), platform=IOS).findings == []


# ---- by ear ----------------------------------------------------------------------------------
def by_ear(name: str, action: Callable[[str], str] = 'tap "{}"'.format) -> Any:
    switch = el(0, name, cls="android.widget.Switch", checkable=True, bounds=BOX)
    return BY_EAR.judge(Tools(None), walked(Step(
        "Settings", screen(switch), kind="tap", target=0, action=action(name)), walk="by-ear"))


def test_a_walk_that_had_to_guess_does_not_say_no_problem_found() -> None:
    """Joplin, "stop saving your location": the switch had no name, the agent guessed."""
    guessed = by_ear("")
    assert (guessed.verdict, [f.kind for f in guessed.findings]) == ("check", ["guessed"])
    assert "only by guessing" in guessed.summary
    named = by_ear("Save location")
    assert (named.verdict, named.findings) == ("no problem found", ())


def test_a_row_cut_off_by_the_end_of_the_screen_is_not_a_control_with_no_name() -> None:
    """MBTA Go's stop search: TalkBack scrolls the last row up and says its name."""
    width, height = SIZE
    whole = el(1, "Boylston", bounds=(42, height - 400, width - 42, height - 80))
    end = el(2, "", bounds=(42, height - 76, width - 42, height))
    kinds = [f.kind for f in audit(screen(whole, end)).findings]
    assert "unlabeled" not in kinds
    alone = [f.kind for f in audit(screen(end)).findings]      # no row like it: it is judged
    assert "unlabeled" in alone
    said = audit(screen(end)).findings[0].detail                # TalkBack does either
    assert "may say only" in said
    assert "or skip it silently" in said
    inside = el(2, "", bounds=(42, height - 500, width - 42, height - 420))
    assert "unlabeled" in [f.kind for f in audit(screen(whole, inside)).findings]
