"""`a11y-lens`: run the checks from a terminal, on one screenshot or on one walked journey.

    a11y-lens list                                   the checks, who they help, model or not
    a11y-lens shot home.png --screen home.json       judge one screenshot
    a11y-lens walk runs/20261208-0901 --journey search   judge one walked journey

Every command answers in the same shape. With `--json`:

    {"a11y_lens": "0.1.0",
     "input":   {"kind": "shot" | "walk", ...what was judged},
     "results": {"colours": {"module": "colours", "label": ..., "walk": ..., "version": ...,
                             "verdict": ..., "summary": ..., "findings": [...],
                             "facts": {...}, "cost_usd": ...}, ...}}

Each entry in `results` is a check's `Result.to_dict()` with the check's name beside it,
the way journey files its results. Without `--json`, a short table for people.

The exit code: 0 when no check fails, 1 when one does (with `--strict`, also when one asks
for a look), 2 when the input was wrong.

The model is Claude, through the Claude Code CLI and its login (`claude`), never an API
key. `--no-model` asks no model: each check does what code alone can, and a check that
would have asked the model says "not checked".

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
from pathlib import Path
from typing import Any

from journey_core.errors import ConfigError, JourneyError, LLMError
from journey_core.llm import LLM, ClaudeCodeLLM, Reply, Request
from journey_core.platform import profile_for
from journey_core.screen import Observation, screen_from_dict
from journey_core.workspace import RunSpace

from a11y_lens import __version__
from a11y_lens.module import CHECK, FAILS, Result, Shot, Tools, Walked, not_checked
from a11y_lens.modules import ALL, Pick, picks
from a11y_lens.reading import ENDS, platform_of, read_walked

MODEL, EFFORT = "claude-opus-5-5", "medium"
IMAGE_SIDE = 1200                # the model's copy of a screenshot: longest side, in pixels
OK, FAILED, BAD_INPUT = 0, 1, 2
NO_MODEL = "needs a model, and --no-model was given"

MakeLLM = Callable[[str, str], LLM]


class NoModel(LLMError):
    """A check asked for the model under --no-model. Checks hand on an LLMError of a kind
    of its own rather than judge without the model, so this ends that check alone."""


class Refuse:
    """The model under --no-model: it is never started, and every question is refused."""

    def ask(self, request: Request) -> Reply:
        raise NoModel(NO_MODEL)


def claude_code(model: str, effort: str) -> LLM:
    """The model through the Claude Code CLI, signed in to a Claude plan."""
    return ClaudeCodeLLM(model, effort, image_max_side=IMAGE_SIDE)


def main(argv: Sequence[str] | None = None, make_llm: MakeLLM = claude_code) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "list":
            return _list(args)
        if args.command == "shot":
            return _shot(args, make_llm)
        return _walk(args, make_llm)
    except (JourneyError, ValueError) as err:
        print(f"a11y-lens: {err}", file=sys.stderr)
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
                      help="the screen's elements as JSON (journey_core.screen.screen_to_dict)")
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
    cmd.add_argument("--effort", default=EFFORT, help=f"its effort (default {EFFORT})")
    cmd.add_argument("--strict", action="store_true",
                     help="exit 1 when a check asks for a look, not only when one fails")
    cmd.add_argument("--json", action="store_true", help="print the results as JSON")


# ---- list --------------------------------------------------------------------------------
def _list(args: argparse.Namespace) -> int:
    if args.json:
        print(json.dumps([m.info() for m in ALL], indent=2))
        return OK
    rows = [("CHECK", "MODEL", "JUDGES", "WHO IT HELPS")]
    rows += [(m.key + (" (opt-in)" if m.opt_in else ""), "yes" if m.uses_model else "no",
              _judges(m.judge is not None, m.judge_shot is not None), m.who) for m in ALL]
    print(_table(rows))
    print("\nPick with --check, comma-separated. A walk other than the light one goes after "
          "a colon: colours:dark, localization:fr.")
    return OK


def _judges(journeys: bool, shots: bool) -> str:
    return " and ".join(w for w, yes in (("journeys", journeys), ("screenshots", shots)) if yes)


# ---- shot --------------------------------------------------------------------------------
def _shot(args: argparse.Namespace, make_llm: MakeLLM) -> int:
    if not args.picture.is_file():
        raise ConfigError(f"{args.picture} is not a file")
    screen = load_screen(args.screen) if args.screen else None
    chosen = shot_picks(args.check, args.language)
    if args.want and args.no_model:
        raise ConfigError("--want asks the model to listen, and --no-model was given")
    tools = _tools(args, make_llm, chosen, extra_model=bool(args.want))
    png = args.picture.read_bytes()
    results: dict[str, tuple[Pick, Result]] = {}
    for p in chosen:
        options = {**p.options, **({"want": args.want} if args.want else {}),
                   **({"language": args.language} if args.language else {})}
        shot = Shot(png=png, screen=screen, name=args.picture.stem, options=options)
        results[p.key] = (p, _one_shot(p, tools, shot))
    about = {"kind": "shot", "picture": str(args.picture),
             "screen": str(args.screen) if args.screen else None,
             "platform": tools.platform.name}
    return _report(args, about, results)


def shot_picks(text: str, language: str = "") -> list[Pick]:
    """The checks to run on a screenshot: those named, or every check that judges
    screenshots and is not opt-in. "localization" with `language` is that language's."""
    if not text.strip():
        return [Pick(m, m.walk) for m in ALL if m.judge_shot is not None and not m.opt_in]
    if language:
        text = ",".join("localization:" + language if n.strip() == "localization" else n
                        for n in text.split(","))
    return picks(text)


def _one_shot(p: Pick, tools: Tools, shot: Shot) -> Result:
    if p.module.judge_shot is None:
        return not_checked(f"{p.module.key} judges walked journeys, not single screenshots")
    try:
        return p.module.judge_shot(tools, shot)
    except NoModel:
        return not_checked(NO_MODEL)


def load_screen(path: Path) -> Observation:
    """A screen's elements saved as `journey_core.screen.screen_to_dict` writes them."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise TypeError("not a JSON object")
        return screen_from_dict(raw)
    except (OSError, ValueError, TypeError, KeyError) as err:
        raise ConfigError(f"{path} is not a screen saved as JSON: {err}") from None


# ---- walk --------------------------------------------------------------------------------
def _walk(args: argparse.Namespace, make_llm: MakeLLM) -> int:
    run = RunSpace(args.run)
    if not run.steps.is_file():
        raise ConfigError(f"{args.run} has no steps.jsonl: give the folder of one run")
    args.platform = args.platform or platform_of(run) or "android"
    chosen = picks(args.check)
    ended = {"status": args.ended} if args.ended else None
    walked = read_walked(run, args.journey, ended=ended)       # read once; each check is
    tools = _tools(args, make_llm, chosen)                      # told which walk it is
    results: dict[str, tuple[Pick, Result]] = {}
    for p in chosen:
        as_walked = replace(walked, walk=p.walk, options=p.options)
        results[p.key] = (p, _one_walk(p, tools, as_walked))
    about = {"kind": "walk", "run": str(args.run), "journey": args.journey,
             "platform": tools.platform.name}
    return _report(args, about, results)


def _one_walk(p: Pick, tools: Tools, walked: Walked) -> Result:
    if p.module.judge is None:
        return not_checked(f"{p.module.key} judges single screenshots only")
    try:
        return p.module.judge(tools, walked)
    except NoModel:
        return not_checked(NO_MODEL)


# ---- shared ------------------------------------------------------------------------------
def _tools(args: argparse.Namespace, make_llm: MakeLLM, chosen: list[Pick],
           extra_model: bool = False) -> Tools:
    """What the checks may use: the platform's profile, and the model when a check that
    will run needs one (it is not started otherwise; under --no-model, never)."""
    needs = extra_model or any(p.module.uses_model for p in chosen)
    llm: LLM | None = (Refuse() if args.no_model
                       else make_llm(args.model, args.effort) if needs else None)
    return Tools(llm=llm, platform=profile_for(args.platform))


def filed(p: Pick, result: Result) -> dict[str, Any]:
    """One check's result as it is printed: the check, then `Result.to_dict()`."""
    return {"module": p.module.key, "label": p.label, "walk": p.walk,
            "version": p.module.version, **result.to_dict()}


def _report(args: argparse.Namespace, about: dict[str, Any],
            results: dict[str, tuple[Pick, Result]]) -> int:
    if args.json:
        print(json.dumps({"a11y_lens": __version__, "input": about,
                          "results": {k: filed(p, r) for k, (p, r) in results.items()}},
                         indent=2, ensure_ascii=False))
    else:
        print(human(about, {k: r for k, (_, r) in results.items()}))
    failing = (FAILS, CHECK) if args.strict else (FAILS,)
    return FAILED if any(r.verdict in failing for _, r in results.values()) else OK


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
            lines += [f"  {f.severity:<8} {f.kind}: {f.where}: {f.detail}" for f in r.findings]
    counts: dict[str, int] = {}
    for r in results.values():
        counts[r.verdict] = counts.get(r.verdict, 0) + 1
    cost = sum(r.cost_usd for r in results.values())
    lines += ["", ", ".join(f"{n} {verdict}" for verdict, n in counts.items())
              + (f" (model: ${cost:.2f} at API list prices)" if cost else "")]
    return "\n".join(lines)


def _table(rows: Sequence[Sequence[str]]) -> str:
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]) - 1)]
    return "\n".join("  ".join([*(cell.ljust(w) for cell, w in zip(row, widths, strict=False)),
                                row[-1]]).rstrip() for row in rows)
