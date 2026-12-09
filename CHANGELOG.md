# Changelog

## 0.2.0 (2026-12-08)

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
