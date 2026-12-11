"""What the real screen reader said on a screen, judged by code.

`journey-walker listen` writes what TalkBack said at each stop (`journey_core.heard`). This
reads that, with no model and no phone:

- **Said nothing useful.** A stop where the reader said only what the thing is ("Button",
  "Image") or "Unlabeled": a person hears that the control is there, not what it does.
  Serious, as the simulated reader's unlabeled finding is.
- **Expected, not heard.** When the listen went round the whole screen, each name the
  simulated reader expected and the real one never said. A hint, not a failure: it says
  where the simulation and TalkBack part ways, and that is worth a look either way.

Takes in:   a `Heard`, and the stops the simulated reader predicted (their texts)
Gives back: findings, a sentence for the summary, and facts for the JSON
Depends on: journey_core.heard
"""

import re
from typing import Any

from journey_core.heard import NOTHING_HEARD, Heard

from a11y_lens.module import HINT, SERIOUS, Finding

# What TalkBack says for a control with no name: its kind, or "Unlabeled", and maybe both.
ROLES = ("button", "image", "image button", "checkbox", "check box", "switch", "edit box",
         "link", "tab", "toggle button", "radio button", "unlabeled", "unlabelled")
_STATE = re.compile(r"^(checked|not checked|on|off|selected|expanded|collapsed|disabled)$")
MOST_LISTED = 10


def judge_heard(heard: Heard, predicted: list[str],
                where: str) -> tuple[list[Finding], str, dict[str, Any]]:
    """The findings from a real listen, the summary's sentence, and the facts."""
    if heard.ended == NOTHING_HEARD:
        return [], f"{heard.reader or 'the screen reader'} said nothing that was heard", {}
    findings = [Finding("unlabeled_heard", SERIOUS, where,
                        f"{heard.reader} said only “{stop.text}”")
                for stop in heard.stops if says_nothing(stop.text)]
    missing = not_heard(heard, predicted) if heard.whole else []
    findings += [Finding("not_heard", HINT, where,
                         f"the simulated reader expected “{name}”; {heard.reader} never "
                         "said it") for name in missing[:MOST_LISTED]]
    sentence = (f"{heard.reader} itself stops on {len(heard.stops)} "
                + ("item" if len(heard.stops) == 1 else "items")
                + ("" if heard.whole else f" (not the whole screen: {heard.ended})"))
    facts: dict[str, Any] = {"heard": [stop.spoken() for stop in heard.stops],
                             "heard_by": heard.reader, "heard_ended": heard.ended}
    if missing:
        facts["expected_not_heard"] = missing
    return findings, sentence, facts


def says_nothing(text: str) -> bool:
    """True when every part of what was said is a kind of control, a state or "Unlabeled"."""
    parts = [p.strip().lower() for p in re.split(r"[,.]", text) if p.strip()]
    return bool(parts) and all(p in ROLES or _STATE.match(p) for p in parts)


def not_heard(heard: Heard, predicted: list[str]) -> list[str]:
    """The names the simulated reader predicted that the real one never said. Only a
    stop's name counts (before its first comma), and only one with letters in it."""
    said = f" {' '.join(_words(stop.text) for stop in heard.stops)} "
    names = [p.split(",")[0].strip() for p in predicted]
    return [n for n in dict.fromkeys(names)
            if any(c.isalpha() for c in n) and not says_nothing(n)
            and f" {_words(n)} " not in said]


def _words(text: str) -> str:
    """Only the words, in order: TalkBack joins a name's parts with ". " where the
    simulated reader puts a space, so punctuation and spacing do not count."""
    return " ".join(re.findall(r"\w+", text.lower()))
