# Changelog

## Unreleased

- **motion**: a clean result now says "nothing in the list of elements changed by itself".
  It used to say "nothing moved by itself", but the check compares elements, not pixels: a
  video or GIF is not seen. The limits say so too.
- **WCAG rules**: with `--json`, each finding of `shot` and `walk` has its `rules`, and
  `list` has `rules_by_kind`. `Finding` is unchanged, so saved results still read the same.
- **reader**: a control the real TalkBack read with no name (`--heard`) is filed under 4.1.2.
- **reader**: two messages that said "the screen reader" now say "the simulated screen reader".
- **docs**: the comparison with TalkBack covers stops, not wording, and VoiceOver was not
  compared; how often each check is wrong is not measured.

## 0.4.2 (2026-12-29)

- **colours**: text on a real iPhone's screenshots is measured. Their wide colours (Display
  P3) are now read as sRGB, and the many soft shades at the edges of letters are no longer
  taken for a picture when one flat colour fills most of the box.
- **colours**: the whole-screen "Toolbar" iOS lists for laying out an app's bars no longer
  counts as something drawn over the page.
- **colours**: the check's own version is now `colours-8`, so saved results are judged again.

## 0.4.1 (2026-12-29)

- **reader**: a row cut off by the bottom of the screen, its words still out of view, is no
  longer reported as a control with no name. TalkBack reads it once it is swiped to.
- **reader**: a control with no name now reads: a screen reader may say only "unlabeled,
  button", or skip it silently. Real TalkBack was heard to do both.

## 0.4.0 (2026-12-28)

- **reader**: a control the phone lists several times in the same place (on iOS a cell and
  the button that fills it) counts once. It used to be reported as "2 controls are all
  named ...". So does a heading row and the field or button it names in the row below (iOS).
  A build judges older reader results again by itself.
- **colours**: text partly under other controls (the last lines of a list behind a bar of
  buttons) is no longer failed for those controls' letters: what is left in sight must
  measure low too, and with less than half left it is not judged. Texts scrolled out of
  the picture no longer use up the 150 texts measured on a screen, which could leave the
  text at its bottom unmeasured, and a text listed twice in one place is reported once. A
  dot or bar that only stands between two texts is decoration, and is not measured; nor is
  a row scrolled out of its list, which was judged by what is drawn there instead. A
  field's hint is measured without the icons in the field: a dark magnifier hid that the
  hint beside it was too faint. A
  build judges older colours results again.

## 0.3.0 (2026-12-22)

Fewer false findings. A review of real walks found several causes that blamed an app for
what the check got wrong. Results judged with an older version should be judged again.

- **localization**: an app that stays in its first language is "not checked", with one
  sentence why. It used to be a serious finding for every text, also for apps that do not
  have that language. Words that look untranslated are now "to check": an app may keep
  them on purpose, and a picture does not say so.
- **reader, colours**: what an app keeps from screen readers (a closed side menu) is not
  read out, and its contrast is never failed by code. Needs a walk that recorded it.
- **colours**: text under the keyboard or off the screen is not measured. On iOS a text's
  words are measured as text. A box with no letters drawn in it (a gradient of another
  screen) is handed to the model, never failed. A button with words is no longer held to an icon's 3 to 1.
  A screen where nothing could be measured is "not checked", not "no problem found".
  The text of a switched-off button is not measured, also when only the button says it is
  off (Jetpack Compose).
- **layout**: a box past the side of the screen is a place to look, never certain. Rows
  that scroll sideways are not counted.
- **keys**: "not checked" on iOS, which never says what can take keyboard focus.
- **reader**: new finding `no_role` (4.1.2), a text that works as a button but is read as
  plain text. A row and the switch in it are no longer two controls with one name. Controls
  below the screen are not judged. Two small controls close together now fail 2.5.8 by the
  rule's own circles. A control half under a tab bar, behind another control or scrolled
  down to a sliver is not a small one. A jump in the reading order is now a hint, and is
  not looked for on iOS, where VoiceOver goes by where things are.
- **by-ear**: new finding `guessed`. A walk that used a control with no name is "to check",
  not "no problem found".

## 0.2.2 (2026-12-11)

- Needs mobile-journey-core 0.1.3 (for `journey_core.heard`).
- **New: `shot --heard heard.json`.** The `reader` check can judge what the real TalkBack
  said (the file `journey-walker listen --out` writes). A stop where TalkBack said only
  "Button" or "Unlabeled" is serious. On a whole-screen listen, a name the simulated
  reader expected and TalkBack never said is a hint. A listen alone, with no screen file,
  is enough for the reader.

## 0.2.1 (2026-12-10)

- **New: a plain Android screen dump works as the screen file.** `shot PICTURE.png --screen
  home.xml` takes the XML that `adb shell uiautomator dump` writes, so a screenshot and a
  dump from any phone are enough; no other tool of the family is needed. Needs
  mobile-journey-core 0.1.2.

Fixes from a second review of 0.2.0.

When the model cannot be used, or fails:

- **No `claude` command, not signed in, no API key.** 0.2.0 stopped with exit code 2 and
  printed nothing, though the reader, keys and contrast checks need no model. Now the
  reason is said once on stderr, every check does what code alone can (as with
  `--no-model`), and the results are printed. The exit code is 3, or 1 when something
  code found fails. This covers: no `claude` command, not signed in, `--backend api`
  without Anthropic's library or without a key, and a key the API refuses.
- **A failing model never gives a cleaner answer than no model.** Four places lost what
  code had found when the model failed: `reader` with `--want` on a screenshot, `layout`
  on a walk, `layout` on a screenshot, and `colours` on a screenshot. They now keep those
  findings, count the failure in `model_failed`, and take the verdict from what code
  found. When code found nothing there, the verdict is "not checked", never "no problem
  found". In `layout` on a walk, `screens` now also counts a screen the model failed on,
  since code still judged it.
- **`--strict`** no longer turns a step the model could not answer into exit code 1. It
  is 3 again; 1 is for findings.
- **`reader` on a walk** stops asking the model after 3 steps in a row that it failed on.
  The steps left are read by code and marked "not checked", and the summary says so.
  Before, every failing step could wait for two tries of ten minutes each.

What a result says:

- **An empty screen file** (`{}`, or one with no elements) is "not checked" in `reader`,
  with the reason. It was "no problem found ... stops on 0 items", exit code 0.
- **A text whose contrast was not measured no longer says it passes.** A text over a
  picture, or hidden in its box, is listed but not measured. What changed, exactly:
  - `TextContrast.passes` is `None` for such a text (`null` in JSON). It was `True`.
    `True` and `False` mean what they did. Code that reads `if not text.passes` now also
    gets the unmeasured texts: write `text.passes is False` for "it fails".
  - New: `TextContrast.measured` (`False` for such a text), also in `to_dict()`.
  - `ColourReview.to_dict()`: `texts_measured` counts only the texts that were measured,
    as the command's `facts` always did. New: `texts`, how many were listed.
  - `ColourReview.failed` gives the same texts as before.
- The screenshot summary of `colours` says "measured 6 of 12 texts", not "measured 12
  texts".

The command:

- `list`, and any run with `--no-model` or with only checks that need no model, no
  longer stop on a wrong `JOURNEY_BACKEND`. The backend is read only when a model is
  about to be made; a wrong value is still exit code 2 then.
- `list` shows `layout` as "partly" (`without_model: true` in `list --json`): it reports
  what code finds with no model.

Docs and packaging:

- The picture in the README, which PyPI shows too, said "passes". It says "no problem
  found".
- SECURITY.md says what `--backend api` does: the tool itself calls the Anthropic API,
  with your key. README and SECURITY.md say that this backend is new, tested against a
  stand-in for the API, and not yet in daily use.
- README: the JSON example's summary reads as the command prints it.
- The source archive (sdist) no longer holds the tests: they need `tests/data`, which it
  did not pack. Run the tests from a clone of the repository.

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
