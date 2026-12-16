"""Does everything still fit when the text is made larger? What code can tell.

People with low vision set their phone's text to its largest size. WCAG 2.2 (1.4.4 Resize
Text) asks that text can grow to 200% without anything being lost. When an app's layout
does not make room, text runs off the screen or runs into its neighbour.

From a screen's elements alone, code can point at two places to look:

- off screen (to be confirmed): a piece of text or a control that begins on the screen and
  reaches past its side. What lies wholly past the side is not counted, nor is an item
  with another one beyond it on its line: that is a row that scrolls sideways (chips, a
  carousel, a toolbar), and iOS does not say which views do. Even so the layout cannot
  tell a cut text from the last card of a row, so the picture decides.
  Android reports boxes already cut to the screen, so this fires on platforms that do not
- overlap (to be confirmed): two pieces of text whose boxes run into each other. Boxes
  overlap for innocent reasons too: a link inside a paragraph, a panel drawn over the page
  on purpose. So an overlap is a place to look, not a verdict; the review confirms it in
  the picture or drops it.

What the elements do not say is what was drawn: text cut short with "...", letters clipped
at the top or bottom, text that did not grow at all. Those need the picture
(a11y_lens.layout.review).
"""

from dataclasses import asdict, dataclass
from typing import Any

from journey_core.screen import Element, Observation

ROW_SHAPE = 2                # a scroller this many times wider than tall scrolls sideways
OVERLAP_SHARE = 0.25         # of the smaller box, before two texts count as running into each other
EDGE_SLACK = 2               # pixels a box may reach past the screen before it counts
MAX_PROBLEMS = 8


@dataclass(frozen=True, slots=True)
class Problem:
    kind: str                # off_screen, overlap
    index: int               # the element
    detail: str
    certain: bool = True     # False: a place to look, to be confirmed in the picture

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def fit(screen: Observation) -> list[Problem]:
    """What does not fit on `screen`, as far as its elements can tell."""
    width = screen.size[0]
    texts = [e for e in screen.elements if e.text.strip() and e.area > 0]
    found: list[Problem] = []
    rows = [s for s in screen.elements if s.scrollable and s.area > 0 and _row(s)]
    for e in [e for e in screen.elements if e.area > 0 and (e.text.strip() or e.actionable)]:
        if e.scrollable or (e.in_list and any(_within(e, r) for r in rows)):
            continue                 # an item of a row that scrolls sideways may pass the edge
        x1, _, x2, _ = e.bounds
        past = x1 < -EDGE_SLACK or x2 > width + EDGE_SLACK
        if width and past and 0 <= e.center[0] <= width and not _goes_on(e, screen):
            found.append(Problem("off_screen", e.index, f"\"{_name(e)}\" may reach past the "
                                 "side of the screen", certain=False))
    for i, a in enumerate(texts):
        for b in texts[i + 1:]:
            if _overlap(a, b) >= OVERLAP_SHARE and not _inside(a, b) and not _inside(b, a):
                found.append(Problem("overlap", a.index, f"\"{_name(a)}\" and "
                                     f"\"{_name(b)}\" may run into each other", certain=False))
    # running past the bottom is not a problem: that is what scrolling is for
    return found[:MAX_PROBLEMS]


def _goes_on(e: Element, screen: Observation) -> bool:
    """Something else on this element's line lies past the same side of the screen: the
    line scrolls sideways."""
    right = e.bounds[2] > screen.size[0]
    middle = e.center[1]
    return any(o is not e and o.area > 0 and o.bounds[1] <= middle < o.bounds[3]
               and (o.bounds[0] >= e.bounds[2] - EDGE_SLACK and o.bounds[2] > screen.size[0]
                    if right else o.bounds[2] <= e.bounds[0] + EDGE_SLACK and o.bounds[0] < 0)
               for o in screen.elements)


def _row(e: Element) -> bool:
    """A scroller shaped like a row: much wider than tall, so it scrolls sideways."""
    x1, y1, x2, y2 = e.bounds
    return (x2 - x1) >= ROW_SHAPE * (y2 - y1)


def _within(e: Element, row: Element) -> bool:
    """`e`'s middle, top to bottom, is inside `row`'s band (its box may run past the row's
    sides: that is the point)."""
    return row.bounds[1] <= e.center[1] < row.bounds[3]


def _name(e: Element) -> str:
    return " ".join((e.text or e.label or e.kind).split())[:40]


def _inside(a: Element, b: Element) -> bool:
    return (b.bounds[0] <= a.bounds[0] and b.bounds[1] <= a.bounds[1]
            and a.bounds[2] <= b.bounds[2] and a.bounds[3] <= b.bounds[3])


def _overlap(a: Element, b: Element) -> float:
    """The share of the smaller box that the two boxes have in common."""
    w = min(a.bounds[2], b.bounds[2]) - max(a.bounds[0], b.bounds[0])
    h = min(a.bounds[3], b.bounds[3]) - max(a.bounds[1], b.bounds[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / max(1, min(a.area, b.area))
