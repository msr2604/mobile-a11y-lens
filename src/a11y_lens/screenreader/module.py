"""The screen-reader checks as modules (a11y_lens.module): `READER` and `BY_EAR`.

READER judges a journey that was walked by sight: each step is replayed by ear. It also
judges one screenshot, given the screen's elements: what is read out and what is wrong.

BY_EAR brings its own walk: the agent walks the journey with no picture, only what a
screen reader says (`ByEar`). Its verdict is how that walk ended; the walk's own second
look, made from the screenshots, is what confirms it. A walk by ear that found no way on
is something to look at, never a failure by itself: a model that could not finish with no
picture does not show that a person could not. One that only ran out of moves, or was
stopped by something else, is not checked.

READER is the default: it needs no phone and costs one small call a step. BY_EAR is
opt-in: the agent finds its own way with every move decided by the model, so it costs a
full walk. It runs only when it is named.
"""

from dataclasses import replace
from typing import Any

from journey_core.heard import Heard
from journey_core.llm import LLMError

from a11y_lens.module import (
    BLOCKS,
    CHECK,
    FAILS,
    HINT,
    MINOR,
    MODEL_FAILED,
    PASSES,
    SERIOUS,
    UNKNOWN,
    Finding,
    Module,
    NoModelError,
    Result,
    Shot,
    Step,
    Tools,
    Walked,
    not_checked,
    plural,
    stuck,
    unfinished,
)
from a11y_lens.screenreader.announce import announce, row_of, stop_for
from a11y_lens.screenreader.audit import BLOCKS as AUDIT_BLOCKS
from a11y_lens.screenreader.audit import Finding as Problem
from a11y_lens.screenreader.audit import audit
from a11y_lens.screenreader.heard import judge_heard
from a11y_lens.screenreader.view import ByEar
from a11y_lens.screenreader.walk import (
    BLOCKED,
    CAN,
    HARD,
    SKIPPED,
    UNSURE,
    VERSION,
    StepView,
    find,
    walk,
)

NO_SCREENS = ("the walk did not save its screens, so nothing can be read out: walk the "
              "journey again")
NOTHING_TO_READ = ("the screen's elements hold nothing a screen reader would stop on: the "
                   "screen file is empty, or it is not this screen's")
VERDICT = {CAN: PASSES, HARD: CHECK, BLOCKED: FAILS}
SEVERITY = {"unlabeled": BLOCKS, "lost": BLOCKS, "misled": MINOR}
# smaller than the platforms advise, but within the rule; an order that only may be wrong
HINTS = ("tight_target", "order_jump")


def severity_of(found: Problem) -> str:
    """How much a screen's own problem (`audit`) matters, the same in a walk as on one
    screenshot: a control with no name fails (WCAG 4.1.2) wherever it is; one the journey
    itself needed is more than that, and the walk says so as "unlabeled" or "lost"."""
    if found.severity == AUDIT_BLOCKS:
        return SERIOUS
    return HINT if found.kind in HINTS else MINOR


def problems(findings: list[Finding]) -> str:
    """ "2 problems and 1 hint": findings counted the way the verdict counts them."""
    hints = sum(f.severity == HINT for f in findings)
    out = plural(len(findings) - hints, "problem")
    return out + (f" and {plural(hints, 'hint')}" if hints else "")
EMBEDDED = "web content"
NO_LISTENING = ("no model listened, so only what code reads was judged (no name, too small, "
                "the order)")
# The ways a walk by ear can end that say the way was not found by ear: no progress, or
# the feature was not found ("" is a walk from before the reason was kept). Any other
# stop (the agent's own "other", an app error, another app in front) says nothing of it.
NO_WAY_BY_EAR = ("", "stuck", "not_offered")


def _judge(tools: Tools, walked: Walked) -> Result:
    early = unfinished(walked)
    if early is not None:
        return early
    done = [s for s in walked.steps if s.done and s.kind and s.screen is not None]
    if not done:
        return not_checked(NO_SCREENS)
    views = []
    for i, s in enumerate(done):
        leads_to = done[i + 1].name if i + 1 < len(done) else (
            walked.done_when or walked.goal or "the end of this")
        if s.screen is None:
            continue
        views.append(StepView(screen=s.screen, kind=s.kind, target=s.target, name=s.name,
                              leads_to=leads_to))
    # without a model the code audit still runs: no name, too small, the order
    replay = walk(tools.llm, walked.name, walked.goal, views, tools.platform)
    # "misled" is the listener's pick, a model's judgement; the rest is read by code
    findings = [Finding(r.outcome, SEVERITY[r.outcome], f"step {r.number} · {r.screen}",
                        (f"needed “{r.wanted}”" if r.wanted else "the control that was used")
                        + (f", chose “{r.picked}”" if r.picked else "")
                        + (f": {r.why}" if r.why else ""), by_model=r.outcome == "misled")
                for r in replay.steps if r.outcome in SEVERITY]
    seen: set[tuple[str, str, int]] = set()
    for r in replay.steps:                       # what else is wrong on the screens on the way
        for f in r.findings:
            if (r.screen, f.kind, f.index) not in seen:
                seen.add((r.screen, f.kind, f.index))
                findings.append(Finding(f.kind, severity_of(f), r.screen, f.detail))
    findings += _no_role(tools, done)
    # steps the model failed on are counted, so the answer is known not to be whole
    failed = {MODEL_FAILED: replay.unanswered} if replay.unanswered else {}
    if replay.verdict not in VERDICT and not findings:
        return Result(UNKNOWN, replay.summary + ("" if tools.llm else f"; {NO_LISTENING}"),
                      facts=failed)
    verdict = VERDICT.get(replay.verdict, PASSES)
    if any(f.severity in (BLOCKS, SERIOUS) for f in findings):
        verdict = FAILS              # a control with no name fails, even off the route
    unsure = any(r.outcome == UNSURE for r in replay.steps)
    if verdict == PASSES and (unsure or any(f.severity != HINT for f in findings)):
        verdict = CHECK              # it can be done, and there is something to fix or to check
    judged = [r for r in replay.steps if r.outcome not in (SKIPPED, UNSURE)]
    web = len({r.screen for r in replay.steps if r.not_judged})
    summary = replay.summary + (f"; {EMBEDDED} on {web} of its screens was not judged"
                                if web else "") + ("" if tools.llm else f"; {NO_LISTENING}")
    return Result(verdict, summary, tuple(findings),
                  {"steps": len(judged), "found": sum(r.outcome == "found" for r in judged),
                   **failed}, replay.cost_usd)


def _no_role(tools: Tools, done: list[Step]) -> list[Finding]:
    """The things the walk pressed that a screen reader reads as plain text: they work, but
    nothing says so (no button, link or tab role). Each is told once for each screen."""
    found: dict[tuple[str, str], Finding] = {}
    for step in done:
        if step.kind != "tap" or step.screen is None:
            continue
        target = next((e for e in step.screen.elements if e.index == step.target), None)
        stops = announce(step.screen.elements, tools.platform)
        stop = stop_for(step.target, step.screen.elements, stops)
        if target is None or stop is None or stop.actionable or stop.role or not stop.label:
            continue
        if any(e.clickable and e is not target and e.contains(*target.center)
               for e in step.screen.elements):
            continue                             # the row around it says what it is
        found.setdefault((step.name, stop.label), Finding(
            "no_role", MINOR, step.name, f"“{stop.label[:80]}” can be pressed, but it is read "
            "as plain text: nothing says it is a button, a link or a tab"))
    return list(found.values())


def _judge_shot(tools: Tools, shot: Shot) -> Result:
    if shot.screen is None:
        if shot.heard is not None:
            return _judge_heard_only(shot.heard, shot.name)
        return not_checked("a picture alone does not say what a screen reader would read: "
                           "give the screen's elements, or what TalkBack said there")
    report = audit(shot.screen, platform=tools.platform)
    findings = [Finding(f.kind, severity_of(f), shot.name, f.detail) for f in report.findings]
    if not report.stops and not findings and shot.heard is None:
        # nothing to read out is an empty or broken screen file, not a screen with no problem
        return not_checked(NOTHING_TO_READ)
    summary = (f"a simulated screen reader stops on {plural(len(report.stops), 'item')}; "
               + problems(findings)
               + (f"; {plural(len(report.embedded), 'item')} in {EMBEDDED} not judged"
                  if report.embedded else ""))
    real: dict[str, Any] = {}
    if shot.heard is not None:
        more, sentence, real = judge_heard(shot.heard, [s.text for s in report.stops],
                                           shot.name)
        findings += more
        summary += f". {sentence[0].upper()}{sentence[1:]}" + (
            f": {problems(more)}" if more else "")
    cost = 0.0
    unheard: LLMError | None = None              # why nothing listened for `want`
    want = shot.options.get("want", "")
    if want:
        try:
            pick = find(tools.model(), shot.screen, want, platform=tools.platform)
        except LLMError as err:
            if type(err) is not LLMError and not isinstance(err, NoModelError):
                raise                            # a plan limit stops the whole command
            unheard = err                        # what code read still counts
        else:
            cost = pick.cost_usd
            if pick.index < 0:                   # one listen: a place to look, not a block
                findings.append(Finding("lost", MINOR, shot.name,
                                        f"by ear, the listener found nothing that leads to "
                                        f"“{want}”"
                                        + (f": {pick.trouble}" if pick.trouble else ""),
                                        by_model=True))
            summary += f". By ear, to get to “{want}”: " + (f"“{pick.heard}”" if pick.heard
                                                           else "nothing fits")
    verdict = FAILS if any(f.severity in (BLOCKS, SERIOUS) for f in findings) else (
        CHECK if any(f.severity != HINT for f in findings) else PASSES)
    facts: dict[str, Any] = {"stops": [s.text for s in report.stops], **real}
    if unheard is not None:
        if verdict == PASSES:
            raise unheard                        # code found nothing either: not checked
        failed = not isinstance(unheard, NoModelError)
        summary += (f". By ear, to get to “{want}”: not checked, "
                    + ("the model could not answer" if failed else "no model listened"))
        if failed:
            facts[MODEL_FAILED] = 1
    return Result(verdict, summary, tuple(findings), facts, cost)


def _judge_heard_only(heard: Heard, name: str) -> Result:
    """One screen known only by what the real screen reader said there."""
    findings, sentence, facts = judge_heard(heard, [], name)
    if not heard.stops:
        return not_checked(sentence)
    verdict = FAILS if findings else PASSES
    return Result(verdict, sentence + (f"; {problems(findings)}" if findings else ""),
                  tuple(findings), facts, 0.0)


def _judge_by_ear(tools: Tools, walked: Walked) -> Result:
    if not walked.finished:
        return not_checked("the walk by ear did not get to an end ("
                           + (walked.outcome or walked.stopped_by or "not walked")
                           + "): walk it again")
    moves = {"moves": len(walked.steps)}
    guesses = _guessed(tools, walked)
    if walked.ended == "completed" and guesses:
        # getting there is not enough: a person would have had to guess too
        return Result(CHECK, (f"walked by ear to the end, but only by guessing: "
                              f"{plural(len(guesses), 'control')} it used "
                              f"{'has' if len(guesses) == 1 else 'have'} no name"), guesses,
                      {**moves, "guesses": len(guesses)})
    if walked.ended == "completed":
        return Result(PASSES, f"walked by ear in {len(walked.steps)} moves, and the second "
                              f"look confirmed it: {walked.outcome}"[:300], (), moves)
    if walked.ended == "unverified":
        return Result(CHECK, "the agent says it got there by ear, but the second look could "
                             f"not confirm it: {walked.outcome}"[:300], (), moves)
    halted = stuck(walked, "blind_stuck") if walked.stopped_by in NO_WAY_BY_EAR else None
    if halted is None:                           # stopped, but not by having no picture
        if walked.stopped_by == "precondition":
            return not_checked("the journey needs something first that the walk could not "
                               "set up after the reset, so it was not tried by ear: "
                               + (walked.outcome or "no reason was given"))
        why = walked.stopped_by.replace("_", " ") or "there is no light walk to compare with"
        return not_checked(f"the walk by ear ended early ({why}): that says nothing about "
                           "doing it by ear")
    return Result(CHECK, f"by ear the walk found no way on: {walked.outcome}"[:300],
                  (replace(halted, severity=MINOR),), moves)


def _guessed(tools: Tools, walked: Walked) -> tuple[Finding, ...]:
    """The controls the walk used that a screen reader gives no name: the agent worked out
    what they do from what is around them. Each is told once for each screen."""
    found: dict[tuple[str, str], Finding] = {}
    for step in walked.steps:
        if step.screen is None or step.target < 0 or not step.done:
            continue
        stops = announce(step.screen.elements, tools.platform)
        stop = stop_for(step.target, step.screen.elements, stops)
        if stop is None or stop.label or row_of(stop, step.screen.elements, stops):
            continue
        found.setdefault((step.name, stop.text), Finding(
            "guessed", MINOR, step.name, f"the walk used a control the simulated screen reader "
            f"reads only as \"{stop.text}\"" + (f" ({step.action})" if step.action else "")))
    return tuple(found.values())


READER = Module(
    key="reader", label="Screen reader, replayed",
    about="Each step of the walk, judged by ear: only what a screen reader says.",
    who="blind people", judge=_judge, judge_shot=_judge_shot, alone=True,
    # a control with no name has no name to be told (4.1.2); only a picture or an icon
    # with none also lacks a text alternative (1.1.1): a switch or a text field is not
    # non-text content. A reading order that jumps is filed once, under 1.3.2: whether it
    # also breaks the focus order (2.4.3) is not tested.
    rules={"unlabeled": ("4.1.2",), "unlabeled_image": ("1.1.1", "4.1.2"),
           "lost": ("4.1.2",), "no_role": ("4.1.2",), "misled": ("2.4.6",),
           "vague_label": ("2.4.6",), "same_label": ("2.4.6",), "small_target": ("2.5.8",),
           "order_jump": ("1.3.2",),
           "unlabeled_heard": ("4.1.2",)}, version=VERSION)   # the real reader said no name

BY_EAR = Module(
    key="by-ear", label="Walked by ear",
    about="The agent walks it again with no picture, only what a screen reader says.",
    who="blind people", judge=_judge_by_ear, walk="by-ear", walks=("by-ear",),
    # judging its walk is code, but the walk asks the model at every move
    uses_model=True, opt_in=True, view=ByEar(), rules={"blind_stuck": ("4.1.2",),
                                                             "guessed": ("4.1.2",)},
    version="3")
