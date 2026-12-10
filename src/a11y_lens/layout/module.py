"""The large-text check as a module (a11y_lens.module): `LAYOUT`.

It judges the screens of a walk made with the phone's text at its largest: is anything
cut off, overlapping or out of reach? It also judges one screenshot taken that way.

Text that stayed small where the rest grew ("did_not_grow") is always one to look at,
never a failure by itself: whether the rule is broken there turns on whether the phone's
own magnifier counts, which people who know the rule read both ways.
"""

from journey_core.llm import LLMError
from journey_core.screen import signature

from a11y_lens.layout.review import NOT_LOOKED, VERSION, LayoutReview, review
from a11y_lens.module import (
    MINOR,
    MODEL_FAILED,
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
    cost, reviewed, skipped = 0.0, 0, 0
    for key, step in screens(walked):
        # reviewed once a command: the same kind of screen with the same words on it
        memo = ("layout", walked.walk, key,
                signature(step.screen.elements) if step.screen else "")
        if memo not in tools.memo and step.picture is not None:
            try:
                found = review(tools.llm, step.picture(), step.screen)
            except LLMError as err:
                if type(err) is not LLMError:
                    raise
                skipped += 1                     # counted as the model failing
                continue
            cost += found.cost_usd
            tools.memo[memo] = found
        reviewed += 1
        findings += findings_of(tools.memo[memo], step.name)
    findings += pushed_off(walked)
    halted = stuck(walked, "large_text_stuck")
    if halted is not None:
        findings.append(halted)
    if not reviewed and halted is None:
        return Result(UNKNOWN, "no screenshots to review"
                      + (f"; {skipped} could not be reviewed" if skipped else ""),
                      facts={MODEL_FAILED: skipped} if skipped else {})
    if tools.llm is None and not findings:
        raise NoModelError(NEEDS_MODEL)          # code found nothing: not checked
    failing = len({f.where for f in findings if f.severity == SERIOUS})
    summary = (f"{failing} of {plural(reviewed, 'screen')} fail with the largest text" if failing
               else f"{plural(reviewed, 'screen')} reviewed with the largest text, none fail")
    if halted is not None:
        summary += "; and the walk could not be finished this way"
    return Result(verdict_of(findings), summary
                  + (f"; {skipped} could not be reviewed" if skipped else "")
                  + ("" if tools.llm else f"; {NOT_LOOKED}")
                  + cut_short(walked),
                  tuple(findings), {**{"screens": reviewed},
                   **({MODEL_FAILED: skipped} if skipped else {})}, cost)


def _judge_shot(tools: Tools, shot: Shot) -> Result:
    found = review(tools.llm, shot.png, shot.screen)
    findings = findings_of(found, shot.name)
    if tools.llm is None and not findings:
        raise NoModelError(NEEDS_MODEL)          # code found nothing: not checked
    return Result(verdict_of(findings), found.summary, tuple(findings), {}, found.cost_usd)


LAYOUT = Module(
    key="layout", label="Largest text",
    about="Each screen with text at 200%: is anything cut off, overlapping or out of reach?",
    who="people with low vision", judge=_judge, judge_shot=_judge_shot,
    walk="large-text", walks=("large-text",),
    rules=dict.fromkeys(KINDS, ("1.4.4",)), version=VERSION)
