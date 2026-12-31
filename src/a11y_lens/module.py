"""The contract every module follows.

A module is one capability: "can this journey be done by ear", "does this screen
work for people who see colour differently", "is this screen translated". Each module
lives in a package of its own and knows no other module. What makes them fit together is
that they all take the same kinds of input and give back the same kind of output:

    input   a `Walked` (one journey as it was walked: every step's screen and screenshot)
            or a `Shot` (one screenshot, with the screen's elements when there are any)
    output  a `Result`: a verdict, a summary, and findings

So a module can be used alone, on one journey or one picture from anywhere, and whatever
runs modules (the builder, the dashboard) needs to know nothing about any of them: it
hands over the input and shows the result.

A module is described by a `Module`: its name, who it helps, the kind of walk whose
material it judges, and the functions that do the judging. Some modules also bring
equipment for a walk of their own: a way of perceiving the screen (by ear) or a probe that
watches each new screen (for motion). The walk uses them without knowing what they are for.

This file depends only on the screen types, the platform profiles and the model
interface (all in `journey_core`), so a module lifted out of this package takes this file
and those three.

Takes in:   nothing itself; it says what a module takes in (`Walked`, `Shot`, `Tools`)
Gives back: the shapes every module answers in (`Result`, `Finding`), and the helpers
            every module may use (`screens`, `unfinished`, `parse_seen`...)
Depends on: journey_core.screen, journey_core.platform and journey_core.llm (the model interface)
"""

from collections.abc import Callable, Collection, Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

from journey_core.heard import Heard
from journey_core.llm import LLM, LLMError
from journey_core.platform import ANDROID, PlatformProfile
from journey_core.screen import Element, Observation, kind_of, signature

# Every module answers with one of these, so results can be shown and counted alike.
# PASSES says "no problem found": a check can show a rule is broken, never that it is met.
PASSES, CHECK, FAILS, UNKNOWN = "no problem found", "check", "fails", "not checked"
# Results saved before the word changed say "passes".
OLD_VERDICTS = {"passes": PASSES}
# How much a finding matters. "blocks" and "serious" fail; "minor" asks for a look;
# a "hint" is a place to look that nothing is counted against.
BLOCKS, SERIOUS, MINOR, HINT = "blocks", "serious", "minor", "hint"
# a fact a result keeps when the model could not answer for some of what it judged: the
# rest was judged, and whatever runs it says the answer is not whole
MODEL_FAILED = "model_failed"
LIGHT = "light"                  # the ordinary walk: by sight, phone and app in light mode


@dataclass(frozen=True, slots=True)
class Finding:
    kind: str                    # the module's own word for it: "unlabeled", "contrast"...
    severity: str                # blocks, serious, minor, hint
    where: str                   # the screen, the step, the place on the screen
    detail: str                  # what is wrong, in plain words
    by_model: bool = False       # a model's judgement, not measured or read by code: a run
    #                              may weigh it as advice rather than as a failure

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Result:
    verdict: str                 # no problem found, check, fails, not checked
    summary: str                 # one or two sentences a person can act on
    findings: tuple[Finding, ...] = ()
    facts: Mapping[str, Any] = field(default_factory=dict)   # numbers worth keeping
    cost_usd: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {"verdict": self.verdict, "summary": self.summary,
                "findings": [f.to_dict() for f in self.findings], "facts": dict(self.facts),
                "cost_usd": round(self.cost_usd, 4)}


def verdict_of(findings: tuple[Finding, ...] | list[Finding], models_count: bool = True) -> str:
    """The verdict a list of findings adds up to. With `models_count` False, findings a
    model made (`by_model`) are left out: the verdict of what code measured alone."""
    findings = [f for f in findings if models_count or not f.by_model]
    if any(f.severity in (BLOCKS, SERIOUS) for f in findings):
        return FAILS
    return CHECK if any(f.severity == MINOR for f in findings) else PASSES


def not_checked(why: str) -> Result:
    return Result(UNKNOWN, why)


def read_verdict(saved: str) -> str:
    """A verdict read back from a saved result, in today's words: an old "passes" is
    "no problem found"."""
    return OLD_VERDICTS.get(saved, saved)


def parse_seen(raw: Any, kinds: Collection[str], limits: Mapping[str, int],
               needs: str) -> dict[str, str] | None:
    """One thing a model says it saw, made safe to keep: its `kind` (one of `kinds`),
    each text field named in `limits` with its spaces tidied and cut to its limit, and its
    `severity` ("serious", else "minor"). None when it is not an object, its kind is not
    known, or the field `needs` is empty: a model's malformed answer is dropped, never
    guessed at."""
    if not isinstance(raw, dict) or raw.get("kind") not in kinds:
        return None
    fields = {key: " ".join(str(raw.get(key, "")).split())[:limit]
              for key, limit in limits.items()}
    if not fields.get(needs):
        return None
    return {"kind": str(raw["kind"]), **fields,
            "severity": "serious" if raw.get("severity") == "serious" else "minor"}


# ---- input ---------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Step:
    """One move of a walked journey."""

    name: str                                    # what this screen is
    screen: Observation | None = None            # its elements; None when they were not saved
    picture: Callable[[], bytes] | None = None   # reads its screenshot when asked
    kind: str = ""                               # tap, long_press, type, scroll, back...
    target: int = -1                             # the element that was used, -1 for none
    action: str = ""                             # the move in words: 'tap "Search"'
    text: str = ""                               # what was typed
    submit: bool = False                         # Enter was pressed after typing
    direction: str = ""                          # which way a scroll went
    replayed: bool = False                       # the move was replayed, not decided
    done: bool = True                            # the move reached the phone
    probed: Mapping[str, Any] = field(default_factory=dict)  # what the walk's probes found here
    missing: str = ""                            # the control this move used, by name, when
    #                                              this way of seeing its screen lacks it


@dataclass(frozen=True, slots=True)
class Walked:
    """One journey as it was walked: what a module that judges journeys is given."""

    id: str
    name: str
    goal: str = ""
    done_when: str = ""
    steps: tuple[Step, ...] = ()
    ended: str = ""                              # completed, unverified, blocked, partial...
    outcome: str = ""                            # how the walk ended, in words
    stopped_by: str = ""                         # interrupted, out_of_moves, guard...
    walk: str = LIGHT                            # the walk this is from: "light", "dark"...
    options: Mapping[str, str] = field(default_factory=dict)   # e.g. {"language": "fr"}
    reference: "Walked | None" = None            # the same journey from the light walk,
    #                                              when one is saved
    theme: str = ""                              # the theme the walk was made for: "light",
    #                                              "dark" ("" when it was not recorded)
    theme_seen: str = ""                         # the theme the app really showed, measured
    #                                              from its screens ("" when not known)
    captured: bool = False                       # not walked this way: these are pictures
    #                                              kept of each screen along the light route

    @property
    def wrong_theme(self) -> str:
        """The theme the app showed instead of the one asked for ("" when it kept to it,
        or when that is not known): an app with a theme setting of its own that could not
        be switched."""
        differs = self.theme and self.theme_seen and self.theme != self.theme_seen
        return self.theme_seen if differs else ""

    @property
    def finished(self) -> bool:
        """The walk got to an end that says something about the app. A walk stopped by a
        person, out of moves or never started does not."""
        return (self.ended in ("completed", "unverified", "blocked", "partial", "not_found")
                and self.stopped_by not in ("interrupted", "out_of_moves"))


def in_view(screen: Observation) -> tuple[Element, ...]:
    """The elements of `screen` a person can see: their middle is on the screen and not
    under the keyboard. A device lists more than it shows (on iOS a control further down
    the page keeps its place below the screen), and the pixels there are something else's."""
    width, height = screen.size
    floor = screen.keyboard_top if screen.keyboard and screen.keyboard_top > 0 else height
    if width <= 0 or height <= 0:                # the size was not saved: nothing to go by
        return screen.elements
    return tuple(e for e in screen.elements
                 if 0 <= e.center[0] <= width and 0 <= e.center[1] < floor)


STATES_PER_KIND = 3             # a kind of screen is judged in at most this many states


def screens(walked: Walked, pictures: bool = True,
            states: int = STATES_PER_KIND) -> list[tuple[str, Step]]:
    """Each screen a walk showed worth judging: (a key for it, the first step that showed
    it). With `pictures`, only steps that have a screenshot.

    A kind of screen (`kind_of`, which ignores words) is taken in up to `states` states:
    the same screen with other things on it (a sign-in screen, then the same screen with
    an error message under a field) is judged again, since what was added may be what
    fails. The cap keeps a long scroll through one article from being judged screen by
    screen. `states=1` gives each kind of screen once."""
    out: list[tuple[str, Step]] = []
    seen: set[str] = set()
    per_kind: dict[str, int] = {}
    for step in walked.steps:
        if (step.picture is None) if pictures else (step.screen is None):
            continue
        if step.screen is None:
            kind, key = f"name:{step.name}", f"name:{step.name}"
        else:
            kind = kind_of(step.screen.elements)
            key = f"{kind}:{signature(step.screen.elements)}" if states > 1 else kind
        if key in seen or per_kind.get(kind, 0) >= states:
            continue
        seen.add(key)
        per_kind[kind] = per_kind.get(kind, 0) + 1
        out.append((key, step))
    return out


def plural(n: int, word: str, many: str = "") -> str:
    """ "1 screen", "2 screens": a count with its word."""
    return f"{n} {word if n == 1 else many or word + 's'}"


def unfinished(walked: Walked) -> Result | None:
    """ "Not checked" for a walk that never got to an end: stopped by a person, out of
    moves, or never made. Such a walk says nothing about the app, whichever walk it is
    (None when it did get to an end)."""
    if walked.finished:
        return None
    return not_checked("the walk did not get to an end ("
                       + (walked.outcome or walked.stopped_by or walked.ended or "not walked")
                       + "): walk it again")


GUARD = "guard"                  # a walk stopped by journey's own safety rules
# Stops that are about what the journey needs, not about how it was walked: they would
# stop the light walk just the same.
NOT_THE_SETTING = (GUARD, "sign_in", "payment", "publishing", "missing_data", "precondition",
                   "interrupted", "out_of_moves")


def stuck(walked: Walked, kind: str) -> Finding | None:
    """The finding for a walk under a setting that the app stopped where the light walk
    got through: then the setting itself is what blocked it.

    That can only be said when the light walk is known and did get through. A walk that
    journey's own guard stopped, or that needs an account or money, is not one: that says
    nothing about the setting (see `cut_short`). Nor do pictures kept along the light
    route (`captured`): nothing was walked under the setting, so where the pass that took
    them ended says nothing about it."""
    plain = walked.reference
    if (walked.walk == LIGHT or walked.captured or walked.ended in ("completed", "unverified")
            or walked.stopped_by in NOT_THE_SETTING
            or plain is None or plain.ended not in ("completed", "unverified")):
        return None
    where = walked.steps[-1].name if walked.steps else ""
    return Finding(kind, BLOCKS, where, ("the walk could not be finished this way: "
                                         + (walked.outcome or walked.ended))[:300])


def cut_short(walked: Walked) -> str:
    """Words to add to a summary when a walk under a setting ended before the journey did,
    so the screens after that point were never judged ("" when it got to the end)."""
    if walked.walk == LIGHT or walked.ended in ("completed", "unverified"):
        return ""
    why = ("journey's safety guard stopped it" if walked.stopped_by == GUARD
           else f"it stopped: {walked.stopped_by.replace('_', ' ')}" if walked.stopped_by
           else "it could not go on")
    if walked.captured:
        return (f"; the pass that photographed the screens ended early ({why}), so the "
                "screens after that were not seen")
    return f"; the walk ended early ({why}), so the screens after that were not seen"


@dataclass(frozen=True, slots=True)
class Shot:
    """One screenshot from anywhere: what a module that judges single screens is given."""

    png: bytes
    screen: Observation | None = None            # its elements, when they were saved
    name: str = "this screen"
    options: Mapping[str, str] = field(default_factory=dict)   # e.g. {"want": "my tabs"}
    heard: Heard | None = None                   # what the real screen reader said there


class NoModelError(LLMError, RuntimeError):
    """A module asked for the model and none was given (`--no-model`, or a caller that
    passes none). An LLMError, so whatever runs modules says "not checked" for that one."""


@dataclass(slots=True)
class Tools:
    """What a module may use while it judges."""

    llm: LLM | None = None                       # None: the module must not need a model
    memo: dict[Any, Any] = field(default_factory=dict)   # scratch kept for one command, so
    #                                              a screen judged for one journey is not
    #                                              judged again for the next
    platform: PlatformProfile = ANDROID          # the platform the screens are from: its
    #                                              names for ids, dialogs, kinds of control

    def model(self) -> LLM:
        if self.llm is None:
            raise NoModelError("this module needs a model and none was given")
        return self.llm


# ---- the description of a module -------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Module:
    key: str                                     # "colours": how it is picked
    label: str                                   # "Colour and contrast"
    about: str                                   # one line: what it finds out
    who: str                                     # who it helps
    judge: Callable[[Tools, Walked], Result] | None = None      # a walked journey
    judge_shot: Callable[[Tools, Shot], Result] | None = None   # one screenshot
    walk: str = LIGHT                            # the walk whose material it judges by default
    walks: tuple[str, ...] = (LIGHT,)            # the walks it can judge: "colours:dark".
    #                                              A name ending in "=" takes a value:
    #                                              "language=" for "localization:fr"
    reference: bool = False                      # it needs the light walk of the same journey
    #                                              too: one is made if there is none
    uses_model: bool = True
    alone: bool = False                          # with no model, it still judges part of
    #                                              what it can (colours measures contrast)
    opt_in: bool = False                         # runs only when named: never by default,
    #                                              never as part of "all"
    view: Any = None                             # a way of perceiving for a walk of its own
    probe: Any = None                            # a probe for a walk of its own
    rules: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    #                                              the WCAG 2.2 rules each kind of finding
    #                                              bears on: {"contrast": ("1.4.3",)}
    version: str = "1"                           # bumped whenever how it judges changes
    #                                              (its prompt's VERSION, when it has one):
    #                                              a build judges again what an older
    #                                              version judged, and keeps the rest

    def info(self) -> dict[str, Any]:
        """What a person choosing modules needs to know."""
        return {"key": self.key, "label": self.label, "about": self.about, "who": self.who,
                "walk": self.walk, "walks": list(self.walks), "uses_model": self.uses_model,
                "without_model": not self.uses_model or self.alone,
                "version": self.version,
                "opt_in": self.opt_in,
                "journeys": self.judge is not None, "screenshots": self.judge_shot is not None,
                "rules": sorted({rule for rules in self.rules.values() for rule in rules}),
                "rules_by_kind": {kind: list(rules) for kind, rules in self.rules.items()}}
