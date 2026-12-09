"""The simulated screen reader held to what real TalkBack said.

tests/data/talkback holds 20 screens of the Wikipedia Android app (org.wikipedia), signed
out, on an API 37 emulator. NAME.json is the screen's elements as
`journey_core.screen.screen_to_dict` saves them (read from the uncompressed tree dump with
TalkBack off). NAME.talkback.txt is what TalkBack 17 said at each stop, in its order,
stepping with swipes from the first item to the last: "left top right bottom<TAB>speech",
"-" when its focus box was not seen."""

import json
import re
from itertools import pairwise
from pathlib import Path

from journey_core.screen import Element, screen_from_dict

from a11y_lens.screenreader import announce

TALKBACK = Path(__file__).parent / "data" / "talkback"


def recorded(name: str) -> tuple[tuple[Element, ...],
                                 list[tuple[tuple[int, ...] | None, str]]]:
    raw = json.loads((TALKBACK / f"{name}.json").read_text(encoding="utf-8"))
    said = []
    for line in (TALKBACK / f"{name}.talkback.txt").read_text(encoding="utf-8").splitlines():
        box, speech = line.split("\t")
        said.append((None if box == "-" else tuple(int(v) for v in box.split()), speech))
    return screen_from_dict(raw).elements, said


def _words(text: str) -> str:
    return " " + " ".join(re.sub(r"[^\w]+", " ", text.lower()).split()) + " "


def agreement(name: str) -> tuple[int, int, int, int]:
    """(TalkBack's stops, those the simulation has too, the simulation's extra stops, the
    found stops that are in the same order): a stop is the same when its name is among the
    words TalkBack said, or it sits where TalkBack's focus box was."""
    elements, said = recorded(name)
    stops = announce(list(elements))
    bounds = {e.index: e.bounds for e in elements}
    used: list[int] = []
    for box, speech in said:
        for at, stop in enumerate(stops):
            near = box is not None and all(abs(a - b) <= 8 for a, b in
                                           zip(box, bounds[stop.index], strict=True))
            named = stop.label and _words(stop.label) in _words(speech)
            if at not in used and (named or near):
                used.append(at)
                break
    in_order = sum(1 for a, b in pairwise(used) if a < b) + bool(used)
    return len(said), len(used), len(stops) - len(used), in_order


def test_the_simulated_reader_agrees_with_talkback_on_recorded_screens() -> None:
    names = sorted(p.name.removesuffix(".json") for p in TALKBACK.glob("*.json"))
    assert len(names) == 20
    totals = [sum(n) for n in zip(*(agreement(name) for name in names), strict=True)]
    talkback, found, extra, in_order = totals
    assert (talkback, found) == (250, 249)     # the figure announce.py and the README give
    assert extra == 0
    assert in_order / found >= 0.99
