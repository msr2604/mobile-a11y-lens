"""`a11y-lens`: run the checks from a terminal, on one screenshot or on one walked journey.

    a11y-lens list                                   the checks, who they help, model or not
    a11y-lens shot home.png --screen home.json       judge one screenshot
    a11y-lens shot home.png --heard heard.json       ... with what the real TalkBack said
    a11y-lens walk runs/20261208-0901 --journey search   judge one walked journey

Every command answers in the same shape. With `--json`:

    {"a11y_lens": "0.4.2",
     "input":   {"kind": "shot" | "walk", ...what was judged},
     "results": {"colours": {"module": "colours", "label": ..., "walk": ..., "version": ...,
                             "verdict": ..., "summary": ..., "findings": [...],
                             "facts": {...}, "cost_usd": ...}, ...},
     "note":    what the results are, and are not, evidence of}

Each entry in `results` is a check's `Result.to_dict()` with the check's name beside it and
each finding's WCAG rules (`rules`). Without `--json`, a short table for people, with the
same note under it.

The exit code: 0 when no check fails, 1 when one does (with `--strict`, also when one asks
for a look), 2 when the input was wrong or could not be read (a damaged run folder, an
unreadable file: never taken for a failed check), 3 when no check fails but the model
could not answer for one (not signed in, a plan limit, a time-out), or when no check could
judge anything at all: those checks say "not checked", and the results of the others are
printed all the same. When the model cannot be used at all (no `claude` command, not signed
in, no API key), that is said once on stderr and every check does what code alone can, as
with `--no-model`.

What a model judged (a finding marked `by_model`) is printed, but it does not make the exit
code 1 unless `--model-fails` is given: the same screenshot can get another answer on
another run, so by default only what code measured or read decides.

`walk` judges a run as the kind of walk it is (its `run.json` says: light, dark,
large-text, language=fr...). With no `--check`, or with `all`, the checks for that kind of
walk run; a check named for another kind says "not checked" and which run it needs.

The model is Claude. By default it is called through the Claude Code CLI and its login
(`claude`); `--backend api` (or JOURNEY_BACKEND=api) calls the Anthropic API with the key
in ANTHROPIC_API_KEY instead. `--no-model` asks no model: each check does what code alone
can (colours still measures contrast), and a check that can do nothing without the model
says "not checked".

Takes in:   command-line words; a PNG and a screen's JSON, or a run folder
Gives back: the checks' results, printed
Depends on: a11y_lens.modules, .module, .reading; journey_core.llm, .platform, .screen,
            .workspace, .errors
"""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any

from journey_core.errors import ConfigError, JourneyError, LLMError, PlanLimitError
from journey_core.heard import Heard, heard_from_dict
from journey_core.llm import BACKENDS, LLM, backend_from
from journey_core.llm import make_llm as make_backend_llm
from journey_core.platform import profile_for
from journey_core.platform.uiautomator import screen_from_dump
from journey_core.screen import Observation, screen_from_dict
from journey_core.workspace import RunSpace

from a11y_lens import __version__
from a11y_lens.module import (
    CHECK,
    FAILS,
    LIGHT,
    MODEL_FAILED,
    PASSES,
    UNKNOWN,
    NoModelError,
    Result,
    Shot,
    Tools,
    Walked,
    not_checked,
    verdict_of,
)
from a11y_lens.modules import ALL, Pick, for_walk, pick, picks
from a11y_lens.reading import ENDS, platform_of, read_walked, walk_of

MODEL, EFFORT = "claude-opus-5-5", "medium"
IMAGE_SIDE = 1200                # the model's copy of a screenshot: longest side, in pixels
OK, FAILED, BAD_INPUT, NO_ANSWER = 0, 1, 2, 3
NOTHING_JUDGED = "no check could judge anything: see \"not checked\""
NO_MODEL = "needs a model, and --no-model was given"
NOT_AVAILABLE = "needs a model, and the model is not available"
# said with every result: in the JSON as "note", and under the table for people
NOTE = ("This is evidence of problems found by automated checks. It is not a statement "
        "that an app conforms to WCAG or any law. No problem found does not mean a rule "
        "is met.")
PLAN_LIMIT = "not run: the Claude plan's usage limit was reached; run it again later"
WALKS = {LIGHT: "light", "dark": "dark mode", "large-text": "largest text",
         "motion": "motion", "by-ear": "by-ear"}

MakeLLM = Callable[[str, str], LLM]


def by_backend(backend: str) -> MakeLLM:
    """How the model is made for `backend`: "plan" (the Claude Code CLI, signed in to a
    Claude plan) or "api" (the Anthropic API, with your key)."""
    return lambda model, effort: make_backend_llm(backend, model, effort,
                                                  image_max_side=IMAGE_SIDE)


class Runner:
    """Runs one check at a time, and keeps what the model's failures mean for the rest:
    a check the model could not answer for says "not checked" and the others go on; after
    a plan limit, no other check that needs the model is started. When the model cannot
    be used at all (no `claude` command, not signed in, no key), that is said once and
    every check does what code alone can, as with --no-model."""

    def __init__(self, tools: Tools | None = None) -> None:
        self.tools = tools                       # what the checks are given, when known
        self.model_failed = False
        self.limit = ""
        self.crashed = ""                        # the first check that crashed, and how
        self.no_model = ""                       # why the model cannot be used at all

    def without_model(self, why: str) -> None:
        """The model cannot be used at all: say why, once, and take it away, so every
        check goes on with what code alone can tell."""
        if not self.no_model:
            print(f"a11y-lens: the model is not available ({why}): the checks go on with "
                  "what code alone can tell", file=sys.stderr)
        self.no_model, self.model_failed = why, True
        if self.tools is not None:
            self.tools.llm = None

    def run(self, p: Pick, judge: Callable[[], Result]) -> Result:
        if self.limit and p.module.uses_model:
            return not_checked(PLAN_LIMIT)
        try:
            return judge()
        except NoModelError:
            return not_checked(f"{NOT_AVAILABLE}: {self.no_model}" if self.no_model
                               else NO_MODEL)
        except ConfigError as err:
            if self.tools is None or self.tools.llm is None:
                raise                            # bad input: the command stops, exit 2
            # the model's own set-up, found out at its first call (not signed in, a key
            # that was refused): this check is judged again, by code alone
            self.without_model(str(err))
            return self.run(p, judge)
        except PlanLimitError as err:
            self.model_failed, self.limit = True, str(err)
            return not_checked(f"the Claude plan's usage limit was reached: {err}")
        except LLMError as err:
            self.model_failed = True
            return not_checked(f"the model could not answer: {err}")
        except (JourneyError, ValueError, OSError):
            raise                                # bad input: the command stops, exit 2
        except Exception as err:                 # a bug in one check: the others still count
            self.crashed = self.crashed or f"{p.key} ({type(err).__name__}: {err})"
            return not_checked(f"this check could not finish ({type(err).__name__}: {err}); "
                               "this is a bug: please report it")


def main(argv: Sequence[str] | None = None, make_llm: MakeLLM | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "list":
            return _list(args)
        if args.command == "shot":
            return _shot(args, make_llm)
        return _walk(args, make_llm)
    except (JourneyError, ValueError, OSError) as err:
        print(f"a11y-lens: {err}", file=sys.stderr)
        return BAD_INPUT
    except Exception as err:                     # never exit 1, "a check failed", on a crash
        print(f"a11y-lens: could not finish ({type(err).__name__}: {err}). If the input is "
              "sound, this is a bug: please report it", file=sys.stderr)
        return BAD_INPUT


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(
        prog="a11y-lens",
        description="Accessibility checks for mobile app screens and walked journeys.")
    top.add_argument("--version", action="version", version=f"a11y-lens {__version__}")
    sub = top.add_subparsers(dest="command", required=True, metavar="COMMAND")

    one = sub.add_parser("list", help="the checks, who they help, and whether they need a model")
    one.add_argument("--json", action="store_true", help="print it as JSON")

    shot = sub.add_parser("shot", help="judge one screenshot")
    shot.add_argument("picture", type=Path, help="the screenshot (PNG)")
    shot.add_argument("--screen", type=Path, default=None,
                      help="the screen's elements: the XML from `adb shell uiautomator "
                           "dump`, or JSON as journey_core.screen.screen_to_dict writes it")
    shot.add_argument("--heard", type=Path, default=None, metavar="HEARD.json",
                      help="reader: what the real TalkBack said on this screen, as "
                           "`journey-walker listen --out` writes it")
    shot.add_argument("--want", default="",
                      help="reader: something to find on the screen by ear (uses the model)")
    shot.add_argument("--language", default="",
                      help="localization: the language the screen should be in (fr, pt-BR)")
    _common(shot, "android")

    walk = sub.add_parser("walk", help="judge one walked journey from a run folder")
    walk.add_argument("run", type=Path, help="the run folder (steps.jsonl and shots/)")
    walk.add_argument("--journey", required=True, help="the journey's id in steps.jsonl")
    walk.add_argument("--ended", choices=ENDS, default=None,
                      help="how the walk ended, when the run folder does not say")
    _common(walk, None)
    return top


def _common(cmd: argparse.ArgumentParser, platform: str | None) -> None:
    cmd.add_argument("--check", default="",
                     help="checks to run, comma-separated (colours,reader,...); see `list`")
    cmd.add_argument("--platform", choices=("android", "ios"), default=platform,
                     help="the platform the screens are from"
                          + (" (default android)" if platform else
                             " (default: what the run says, else android)"))
    cmd.add_argument("--no-model", action="store_true",
                     help="ask no model: only what code can tell (some checks say not checked)")
    cmd.add_argument("--model", default=MODEL, help=f"the Claude model (default {MODEL})")
    cmd.add_argument("--backend", choices=BACKENDS, default=None,
                     help="how the model is called: plan (the claude command, signed in "
                          "with your Claude subscription) or api (your key in "
                          "ANTHROPIC_API_KEY). Default: JOURNEY_BACKEND, else plan")
    cmd.add_argument("--effort", default=EFFORT, help=f"its effort (default {EFFORT})")
    cmd.add_argument("--strict", action="store_true",
                     help="exit 1 when a check asks for a look, not only when one fails")
    cmd.add_argument("--model-fails", action="store_true",
                     help="let what the model judged make the exit code 1 too (by default "
                          "it is printed as advice, and only measured findings fail)")
    cmd.add_argument("--json", action="store_true", help="print the results as JSON")


# ---- list --------------------------------------------------------------------------------
def _list(args: argparse.Namespace) -> int:
    if args.json:
        print(json.dumps([m.info() for m in ALL], indent=2))
        return OK
    rows = [("CHECK", "MODEL", "JUDGES", "WHO IT HELPS")]
    rows += [(m.key + (" (opt-in)" if m.opt_in else ""),
              "partly" if m.alone else "yes" if m.uses_model else "no",
              _judges(m.judge is not None, m.judge_shot is not None), m.who) for m in ALL]
    print(_table(rows))
    print("\nMODEL partly: it measures without the model, and the model adds a look.")
    print("Pick with --check, comma-separated. A walk other than the light one goes after "
          "a colon: colours:dark, localization:fr.")
    print("motion and by-ear judge walks that mobile-journeys made that way (a probe on "
          "each screen, a walk by ear): this tool reads walks, it does not make them.")
    return OK


def _judges(journeys: bool, shots: bool) -> str:
    return " and ".join(w for w, yes in (("journeys", journeys), ("screenshots", shots)) if yes)


# ---- shot --------------------------------------------------------------------------------
def _shot(args: argparse.Namespace, make_llm: MakeLLM | None) -> int:
    if not args.picture.is_file():
        raise ConfigError(f"{args.picture} is not a file")
    screen = load_screen(args.screen) if args.screen else None
    heard = load_heard(args.heard) if args.heard else None
    chosen = shot_picks(args.check, args.language)
    if args.want and args.no_model:
        raise ConfigError("--want asks the model to listen, and --no-model was given")
    for p in chosen:
        named = p.options.get("language", "")
        if named and args.language and named != args.language:
            raise ConfigError(f"{p.key} and --language {args.language} name two languages: "
                              "give one")
    keys = {p.module.key for p in chosen}
    for flag, value, used_by in (("--want", args.want, "reader"),
                                 ("--heard", args.heard, "reader"),
                                 ("--language", args.language, "localization")):
        if value and used_by not in keys:
            print(f"a11y-lens: {flag} is used only by {used_by}, which is not among the "
                  f"checks: add --check {used_by}", file=sys.stderr)
    tools, runner = _tools(args, make_llm, chosen,
                           extra_model=bool(args.want) and "reader" in keys)
    png = args.picture.read_bytes()
    results: dict[str, tuple[Pick, Result]] = {}
    for p in chosen:
        options = {**p.options, **({"want": args.want} if args.want else {}),
                   **({"language": args.language} if args.language else {})}
        shot = Shot(png=png, screen=screen, name=args.picture.stem, options=options,
                    heard=heard)
        results[p.key] = (p, runner.run(p, partial(_one_shot, p, tools, shot)))
    about = {"kind": "shot", "picture": str(args.picture),
             "screen": str(args.screen) if args.screen else None,
             **({"heard": str(args.heard)} if args.heard else {}),
             "platform": tools.platform.name}
    return _report(args, about, results, runner)


def shot_picks(text: str, language: str = "") -> list[Pick]:
    """The checks to run on a screenshot: those named, or every check that judges an
    ordinary screenshot (not opt-in, and made for the light walk: the layout check judges
    a screenshot taken with the text at its largest, so it runs only when named), with
    localization too when `language` is given. "localization" with `language` is that
    language's."""
    if not text.strip():
        chosen = [Pick(m, m.walk) for m in ALL
                  if m.judge_shot is not None and not m.opt_in and m.walk == LIGHT]
        return chosen + ([pick("localization:" + language)] if language else [])
    if language:
        text = ",".join("localization:" + language if n.strip() == "localization" else n
                        for n in text.split(","))
    # one picture is judged the same whichever walk it is from: a check is run on it once
    # (colours, not colours and colours:dark), unless the walk carries a value (a language)
    once: dict[str, Pick] = {}
    for p in picks(text):
        once.setdefault(p.key if "=" in p.walk else p.module.key, p)
    return list(once.values())


def _one_shot(p: Pick, tools: Tools, shot: Shot) -> Result:
    if p.module.judge_shot is None:
        return not_checked(f"{p.module.key} judges walked journeys, not single screenshots")
    return p.module.judge_shot(tools, shot)


def load_heard(path: Path) -> Heard:
    """What the real screen reader said, from the file `journey-walker listen` writes."""
    try:
        return heard_from_dict(json.loads(path.read_text(encoding="utf-8")))
    except OSError as err:
        raise ConfigError(f"{path}: could not be read ({err.strerror})") from None
    except ValueError as err:
        raise ConfigError(f"{path}: not a listen from `journey-walker listen` ({err})"
                          ) from None


def load_screen(path: Path) -> Observation:
    """A screen's elements, from either of two files: the XML that Android's own
    `adb shell uiautomator dump` writes, or the JSON `journey_core.screen.screen_to_dict`
    writes. Which one it is, is told from the file's first character."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError) as err:
        raise ConfigError(f"{path} cannot be read: {err}") from None
    if text.lstrip().startswith("<"):
        screen = screen_from_dump(text)
        if not screen.elements:
            raise ConfigError(f"{path} is not a UiAutomator dump with elements in it "
                              "(make one with `adb shell uiautomator dump`)")
        return screen
    try:
        raw = json.loads(text)
        if not isinstance(raw, dict):
            raise TypeError("not a JSON object")
        return screen_from_dict(raw)
    except (ValueError, TypeError, KeyError) as err:
        raise ConfigError(f"{path} is neither a UiAutomator dump (XML) nor a screen saved "
                          f"as JSON: {err}") from None


# ---- walk --------------------------------------------------------------------------------
def _walk(args: argparse.Namespace, make_llm: MakeLLM | None) -> int:
    run = RunSpace(args.run)
    if not run.steps.is_file():
        raise ConfigError(f"{args.run} has no steps.jsonl: give the folder of one run")
    args.platform = args.platform or platform_of(run) or "android"
    kind = walk_of(run)
    chosen = walk_picks(args.check, kind)
    if not chosen:
        print(f"a11y-lens: no check judges a {_walk_name(kind)} walk", file=sys.stderr)
    ended = {"status": args.ended} if args.ended else None
    walked = read_walked(run, args.journey, ended=ended)       # read once; each check is
    tools, runner = _tools(args, make_llm,                     # told its walk
                           [p for p in chosen if p.walk == kind])
    results: dict[str, tuple[Pick, Result]] = {}
    for p in chosen:
        if p.walk != kind:
            results[p.key] = (p, not_checked(
                f"this run is a {_walk_name(kind)} walk, and {p.key} judges a "
                f"{_walk_name(p.walk)} one: give the run folder of that walk"))
            continue
        as_walked = replace(walked, walk=p.walk, options=p.options)
        results[p.key] = (p, runner.run(p, partial(_one_walk, p, tools, as_walked)))
    about = {"kind": "walk", "run": str(args.run), "journey": args.journey,
             "walk": kind, "platform": tools.platform.name}
    return _report(args, about, results, runner)


def walk_picks(text: str, kind: str) -> list[Pick]:
    """The checks to run on a run made as a `kind` walk: those named; with nothing named,
    or "all", every check that judges that kind of walk."""
    names = [n for n in (part.strip() for part in text.split(",")) if n]
    if not names:
        return for_walk(kind)
    chosen: dict[str, Pick] = {}
    for name in names:
        for p in (for_walk(kind) if name == "all" else picks(name)):
            chosen.setdefault(p.key, p)
    return list(chosen.values())


def _walk_name(walk: str) -> str:
    if walk.startswith("language="):
        return f"{walk.partition('=')[2]} language"
    return WALKS.get(walk, walk)


def _one_walk(p: Pick, tools: Tools, walked: Walked) -> Result:
    if p.module.judge is None:
        return not_checked(f"{p.module.key} judges single screenshots only")
    return p.module.judge(tools, walked)


# ---- shared ------------------------------------------------------------------------------
def _tools(args: argparse.Namespace, make_llm: MakeLLM | None, chosen: list[Pick],
           extra_model: bool = False) -> tuple[Tools, Runner]:
    """What the checks may use, and what runs them: the platform's profile, and the model
    when a check that will run needs one (it is not started otherwise; under --no-model,
    never). The backend is read only then, so a wrong JOURNEY_BACKEND stops no command
    that asks no model. A model that says it cannot be used (no SDK, no key) is left
    out, and the runner says so."""
    needs = extra_model or any(p.module.uses_model for p in chosen)
    llm, why = None, ""
    if needs and not args.no_model:
        make_llm = make_llm or by_backend(backend_from(args.backend))
        try:
            llm = make_llm(args.model, args.effort)
            why = _not_ready(llm)
        except ConfigError as err:
            llm, why = None, str(err)
    tools = Tools(llm=None if why else llm, platform=profile_for(args.platform))
    runner = Runner(tools)
    if why:
        runner.without_model(why)
    return tools, runner


def _not_ready(llm: LLM) -> str:
    """Why this model cannot be used, when it can tell before any call ("" otherwise).
    The API adapter knows whether its library and a key are there, and sends nothing to
    find out. The plan adapter checks the sign-in at its first call: `Runner` reads that."""
    status = getattr(llm, "status", None)
    if not callable(status):
        return ""
    ok, why = status()
    return "" if ok else str(why)


def filed(p: Pick, result: Result) -> dict[str, Any]:
    """One check's result as it is printed: the check, then `Result.to_dict()`, with the
    WCAG rules of its kind beside each finding. They are looked up here and are not part
    of `Finding`, so results other tools have saved keep their shape."""
    printed = result.to_dict()
    for finding in printed["findings"]:
        finding["rules"] = list(p.module.rules.get(finding["kind"], ()))
    return {"module": p.module.key, "label": p.label, "walk": p.walk,
            "version": p.module.version, **printed}


def _report(args: argparse.Namespace, about: dict[str, Any],
            results: dict[str, tuple[Pick, Result]], runner: Runner) -> int:
    if args.json:
        print(json.dumps({"a11y_lens": __version__, "input": about,
                          "results": {k: filed(p, r) for k, (p, r) in results.items()},
                          "note": NOTE},
                         indent=2, ensure_ascii=False))
    else:
        print(human(about, {k: r for k, (_, r) in results.items()}))
    if runner.crashed:                           # never exit 1, "a check failed", on a crash
        print(f"a11y-lens: could not finish {runner.crashed}. If the input is sound, this "
              "is a bug: please report it", file=sys.stderr)
        return BAD_INPUT
    failing = (FAILS, CHECK) if args.strict else (FAILS,)
    if any(gate(r, args.model_fails) in failing for _, r in results.values()):
        return FAILED
    if all(r.verdict == UNKNOWN for _, r in results.values()):    # none run is none judged
        print(f"a11y-lens: {NOTHING_JUDGED}", file=sys.stderr)
        return NO_ANSWER
    if runner.model_failed or any(r.facts.get(MODEL_FAILED) for _, r in results.values()):
        if not runner.no_model:                  # "not available" was said already, once
            print("a11y-lens: the model could not answer for every check: see "
                  "\"not checked\"", file=sys.stderr)
        return NO_ANSWER
    return OK


def gate(result: Result, model_fails: bool) -> str:
    """The verdict that sets the exit code: the result's own, or, unless `model_fails`,
    the verdict of its findings that code measured or read. A look asked for only
    because the model could not answer for part of it is "not checked", never a finding."""
    if result.verdict == CHECK and result.facts.get(MODEL_FAILED):
        found = verdict_of(result.findings, models_count=model_fails)
        return UNKNOWN if found == PASSES else found
    if model_fails or not result.findings:
        return result.verdict
    if verdict_of(result.findings) != result.verdict:
        return result.verdict            # set by more than its findings (a step not checked)
    return verdict_of(result.findings, models_count=False)


def human(about: dict[str, Any], results: dict[str, Result]) -> str:
    """The results as a short table for a terminal."""
    what = (f"{about['picture']}" if about["kind"] == "shot"
            else f"journey {about['journey']} in {about['run']}")
    lines = [f"a11y-lens: {what} ({about['platform']})", ""]
    rows = [("CHECK", "VERDICT", "SUMMARY")]
    rows += [(key, r.verdict, r.summary) for key, r in results.items()]
    lines.append(_table(rows))
    for key, r in results.items():
        if r.findings:
            lines += ["", f"{key}:"]
            lines += [f"  {f.severity:<8} {f.kind}{' (model)' if f.by_model else ''}: "
                      f"{f.where}: {f.detail}" for f in r.findings]
    counts: dict[str, int] = {}
    for r in results.values():
        counts[r.verdict] = counts.get(r.verdict, 0) + 1
    cost = sum(r.cost_usd for r in results.values())
    lines += ["", ", ".join(f"{n} {verdict}" for verdict, n in counts.items())
              + (f" (model: ${cost:.2f} at API list prices)" if cost else ""), "", NOTE]
    return "\n".join(lines)


def _table(rows: Sequence[Sequence[str]]) -> str:
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]) - 1)]
    return "\n".join("  ".join([*(cell.ljust(w) for cell, w in zip(row, widths, strict=False)),
                                row[-1]]).rstrip() for row in rows)
