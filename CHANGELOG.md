# Changelog

## 0.2.0 (2026-12-09)

Fixes from a review.

- The command keeps going when the model fails. A check the model could not answer for
  (not signed in, a time-out) says "not checked" and the others still run and print;
  after a plan limit, no other check that needs the model is started. Exit code 3 means
  nothing failed but some check got no answer; 2 is kept for bad input.
- `shot` with no `--check` no longer runs `layout`, which judges a screenshot taken with
  the text at its largest: name it to run it. `--language` adds `localization`; `--want`
  or `--language` without the check that uses it says so.
- `walk` judges a run as the kind of walk its `run.json` says it is. With no `--check`
  or with `all`, the checks for that walk run; a check for another kind of walk says
  "not checked" and which run it needs, instead of judging light screens as dark ones.
- A kind of screen is judged in up to three states, not once: the same sign-in screen
  showing an error message is judged again (`screens(..., states=)`). Localization's
  reviews are kept per state too.
- A control with no name fails the screen reader check on any screen of a walk, as it
  does on one screenshot; the walk's own blocked step is still "blocks".
- Summaries count hints apart from problems ("1 problem and 1 hint") and say "1 screen",
  not "1 screens".
- `words` asks about a long journey in parts, never in one question too long for the
  model.
- The TalkBack recordings the screen reader is measured against (20 Wikipedia screens,
  249 of 250 stops) are in `tests/data/talkback`, with the test that holds it to them.
- `mobile-journey-core` is pinned below 0.2. `a11y-lens list` says `motion` and `by-ear`
  need walks made by mobile-journeys. README: which findings map to no WCAG rule, the
  18 dp large-text choice, the colour-vision pictures, and what "can take focus" means on
  iOS and Flutter.

From a second review:

- A crash exits 2, never 1: a damaged run folder (`"target": null` in `steps.jsonl`, a
  screenshot that cannot be read) is bad input, not a failed check. `target` is read as
  "no target" when it is missing, null or not a number.
- What a model judged is marked (`Finding.by_model`, printed as "(model)") and no longer
  makes the exit code 1 on its own: only what code measured or read does, unless
  `--model-fails` is given. Results and verdicts are unchanged; `verdict_of` takes
  `models_count=False` for the verdict of code alone.
- `--no-model` still measures contrast: `colours` works without a model and says that
  nothing was looked at. `list` shows it as "partly"; `Module.alone` and `without_model`
  in `list --json` say so.
- When no check could judge anything, the exit code is 3, not 0.
- A screenshot that cannot be read is "not checked" in `colours`, never "passes". Texts
  past the first 150 on a screen are said in the notes, not dropped in silence.
- A tappable row drawn over a text no longer hides that text from the contrast check; a
  panel much taller than the text still does. Large text is sized from the letters'
  own colour, so an icon beside it does not make it count as large.
- `layout`: a row of an up-and-down list that runs past the side of the screen is
  reported; only a row that scrolls sideways is excused.
- `colours` counts failing screens by screen, not by name: two articles both named
  "Article" are two screens.
- `--want` starts the model only when `reader` runs. `Tools.model()` raises
  `NoModelError` (an `LLMError` and a `RuntimeError`), so a caller says "not checked".
- README: the exit codes in a table. SECURITY.md: typed field text is sent with the
  screen.

## 0.1.0 (2026-12-08)

First public version, created by Mayuresh Raut. It began as the accessibility part of
[mobile-journeys](https://github.com/msr2604/mobile-journeys) and judges the same way.

- Eight checks in seven folders, each standing alone: screen reader (replayed by ear,
  and walked by ear: `reader` and `by-ear`), keys, colour and contrast, largest text, motion and time,
  plain words, and localization.
- One contract for all of them (`a11y_lens.module`): a `Shot` or a `Walked` in, a
  `Result` (verdict, summary, findings) out. Findings are filed under WCAG 2.2 rules.
- The `a11y-lens` command: `list`, `shot` (one screenshot, with or without the screen's
  elements) and `walk` (one journey from a run folder). A table or JSON; exit code 1
  when a check fails (`--strict`: also when one asks for a look).
- `--no-model` asks no model: each check does what code alone can.
- The model is Claude through the Claude Code command and its login; no API key.
- Standard library only, apart from `mobile-journey-core`. Pillow is optional.
