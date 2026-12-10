"""The large-text check as a module (a11y_lens.module): `LAYOUT`.

It judges the screens of a walk made with the phone's text at its largest: is anything
cut off, overlapping or out of reach? It also judges one screenshot taken that way.

Text that stayed small where the rest grew ("did_not_grow") is always one to look at,
never a failure by itself: whether the rule is broken there turns on whether the phone's
own magnifier counts, which people who know the rule read both ways.

With no model, or on a screen the model fails on, what code found for certain is still
reported. When code found nothing there, the answer is "not checked", never "no problem
found".
"""

from dataclasses import replace

from journey_core.llm import LLMError
from journey_core.screen import signature

from a11y_lens.layout.review import NOT_LOOKED, VERSION, LayoutReview, review
from a11y_lens.module import (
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
    Tools,
    Walked,
    cut_short,
    plural,
    screens,
    stuck,
    unfinished,
    verdict_of,
)

KINDS = ("cut_off", "clipped", "overlap", "out_of_reach", "did_not_grow", "off_screen",
         "large_text_stuck", "pushed_off")
LOOK = ("did_not_grow",)         # kinds that are never more than a place to look
NEEDS_MODEL = "code found nothing wrong, and the rest of this check needs a model"
NOT_ANSWERED = "the model could not answer, so only what code found is given"


def findings_of(found: LayoutReview, where: str) -> list[Finding]:
    out = [Finding(p.kind, SERIOUS, where, p.detail) for p in found.problems]
    out += [Finding(s.kind, SERIOUS if s.severity == "serious" and s.kind not in LOOK
                    else MINOR, where, f"{s.where}: {s.what}".strip(": "), by_model=True)
            for s in found.seen]
    return out


def pushed_off(walked: Walked) -> list[Finding]:
    """What code alone can say: a control the journey used that is no longer on the screen
    once the text is at its largest. It may only need scrolling to, so it is a place to
    look, not a failure; but nothing on the screen says it is there."""
    return [Finding("pushed_off", MINOR, step.name,
                    f"\"{step.missing}\", which this step uses, is not on the screen with the "
                    "largest text: it has to be scrolled to, if it can be reached at all")
            for step in walked.steps if step.missing]


def _judge(tools: Tools, walked: Walked) -> Result:
    early = unfinished(walked)
    if early is not None:
        return early
    findings: list[Finding] = []
    cost, reviewed, unanswered = 0.0, 0, 0
    for key, step in screens(walked):
        if step.picture is None:
            continue
        # reviewed once a command: the same kind of screen with the same words on it
        memo = ("layout", walked.walk, key,
                signature(step.screen.elements) if step.screen else "")
        found = tools.memo.get(memo)
        if found is None:
            try:
                found = tools.memo[memo] = review(tools.llm, step.picture(), step.screen)
                cost += found.cost_usd
            except LLMError as err:
                if type(err) is not LLMError:
                    raise                        # a plan limit stops the whole command
                # the model failed on this screen: what code found there still counts
                # (not kept: the model is asked again the next time this screen comes up)
                unanswered += 1
                found = review(None, step.picture(), step.screen)
        reviewed += 1
        findings += findings_of(found, step.name)
    findings += pushed_off(walked)
    halted = stuck(walked, "large_text_stuck")
    if halted is not None:
        findings.append(halted)
    if not reviewed and halted is None:
        return Result(UNKNOWN, "no screenshots to review")
    if tools.llm is None and not findings:
        raise NoModelError(NEEDS_MODEL)          # code found nothing: not checked
    failing = len({f.where for f in findings if f.severity == SERIOUS})
    summary = (f"{failing} of {plural(reviewed, 'screen')} fail with the largest text" if failing
               else f"{plural(reviewed, 'screen')} reviewed with the largest text, none fail")
    if halted is not None:
        summary += "; and the walk could not be finished this way"
    verdict = verdict_of(findings)
    if unanswered and verdict == PASSES:
        verdict = UNKNOWN            # the model did not look, and code found nothing: not clean
    return Result(verdict, summary
                  + (f"; the model could not answer for {plural(unanswered, 'screen')}, so "
                     "only what code found is given there" if unanswered else "")
                  + ("" if tools.llm else f"; {NOT_LOOKED}")
                  + cut_short(walked),
                  tuple(findings), {**{"screens": reviewed},
                   **({MODEL_FAILED: unanswered} if unanswered else {})}, cost)


def _judge_shot(tools: Tools, shot: Shot) -> Result:
    facts: dict[str, int] = {}
    try:
        found = review(tools.llm, shot.png, shot.screen)
    except LLMError as err:
        if type(err) is not LLMError:
            raise                                # a plan limit stops the whole command
        # the model failed: what code found for certain still counts
        found = review(None, shot.png, shot.screen)
        if not found.problems:
            raise                                # code found nothing either: not checked
        found, facts = replace(found, summary=NOT_ANSWERED), {MODEL_FAILED: 1}
    findings = findings_of(found, shot.name)
    if tools.llm is None and not findings:
        raise NoModelError(NEEDS_MODEL)          # code found nothing: not checked
    return Result(verdict_of(findings), found.summary, tuple(findings), facts, found.cost_usd)


LAYOUT = Module(
    key="layout", label="Largest text",
    about="Each screen with text at 200%: is anything cut off, overlapping or out of reach?",
    who="people with low vision", judge=_judge, judge_shot=_judge_shot,
    walk="large-text", walks=("large-text",), alone=True,
    rules=dict.fromkeys(KINDS, ("1.4.4",)), version=VERSION)
