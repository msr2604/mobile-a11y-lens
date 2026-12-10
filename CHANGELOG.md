# Changelog

## 0.2.0 (2026-12-09)

- New: `--backend api` (or `JOURNEY_BACKEND=api`) calls the model through the Anthropic
  API with your key, for teams and CI. The default is unchanged: the `claude` command on
  your Claude plan. Needs mobile-journey-core 0.1.1.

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
- A screenshot that cannot be read is "not checked" in `colours`, never "no problem
  found". Texts past the first 150 on a screen are said in the notes, not dropped in
  silence.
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

Fixes from a third review.

- When the model fails on one screen, `colours` still judges the contrast code measured
  there. `colours`, `layout` and `localization` keep a `model_failed` count, and a run
  where nothing fails but the model missed a screen exits 3, not 0.
- A walk that no check judges (an unknown `extra.walk`) says so and exits 3.
- `reader` on a walk runs its code audit without a model (no name, small target, order):
  a nameless button fails under `--no-model` as it does on a screenshot.
- Small text wrapped onto two lines is no longer taken for large text: its size is a
  line's, worked out from how many lines the words need to fit the box.
- The reader's "misled" and the screenshot's `--want` "lost" are marked `by_model`, so
  they do not fail a run without `--model-fails`.
- `--strict` keeps a check's own "check" verdict when its findings are only hints (a
  step that could not be checked).
- A step's screenshot path that leads out of the run folder (`../`, an absolute path) is
  not read, so it is never sent to the model.
- Named placeholders (`{name}`, `${name}`) are a place for the model to look, not a
  certain failure, and a placeholder inside quotes or a call (`printf("%d")`) counts as
  neither. `localization-2`.
- `shot --check localization:fr --language de` is refused: it names two languages.
- `shot --check all` runs each check once on the picture (`colours`, not also
  `colours:dark`).
- A tappable card that holds faint text is the text's touch layer, not a cover, so the
  text is measured.
- A crash in one check keeps the others' results: they are printed, and the run still
  exits 2.
- The JSON examples say `"a11y_lens": "0.2.0"`.

The words of a result (a change you will see):

- A clean verdict now reads "no problem found", not "passes": in the table, in the
  count under it and in the JSON (`"verdict": "no problem found"`). A check can show that
  a rule is broken; it cannot show that a rule is met. A script that compares the verdict
  with "passes" must be changed. The exit codes are the same.
- In Python the name `PASSES` is kept and only its value changed. Each check's own
  review (`colors`, `layout`, `words`, `localization`) says the same word.
  `a11y_lens.module.read_verdict` reads a "passes" from a result saved earlier as "no
  problem found".
- Every answer carries this note: "This is evidence of problems found by automated
  checks. It is not a statement that an app conforms to WCAG or any law. No problem found
  does not mean a rule is met." It is near the top of the README, under the table the
  command prints, and in the JSON as `note`.

When the model fails, or there is none:

- `reader` on a walk: a step the model fails on is "not checked", and the rest is kept.
  What code read (a control with no name, a small target, the order) is reported, the
  result keeps a `model_failed` count, and the exit code is 1 when those findings fail
  and 3 when they do not. Before, the whole check said "not checked". A plan limit still
  stops the check. `JourneyWalk.unanswered` counts those steps.
- `layout` with `--no-model`: what code found for certain (text or a control past the
  side of the screen) is reported, on a screenshot and on a walk. When code finds
  nothing, the check still says it needs a model. `layout.review` takes `None` for the
  model.

Test data:

- `tests/data/talkback` has a README: its 40 files are recordings of the Wikipedia
  Android app, with where the words come from and their licences (Apache-2.0 for the
  app's own words, CC BY-SA 4.0 for article text). `NOTICE` has a third-party paragraph:
  those files keep their own licences.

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
