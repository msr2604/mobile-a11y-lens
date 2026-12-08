# Changelog

## 0.1.0 (2026-12-08)

First public version, created by Mayuresh Raut. It began as the accessibility part of
[mobile-journeys](https://github.com/msr2604/mobile-journeys) and judges the same way.

- Seven checks, each in a folder of its own and standing alone: screen reader (replayed
  by ear, and walked by ear), keys, colour and contrast, largest text, motion and time,
  plain words, and localization.
- One contract for all of them (`a11y_lens.module`): a `Shot` or a `Walked` in, a
  `Result` (verdict, summary, findings) out. Findings are filed under WCAG 2.2 rules.
- The `a11y-lens` command: `list`, `shot` (one screenshot, with or without the screen's
  elements) and `walk` (one journey from a run folder). A table or JSON; exit code 1
  when a check fails (`--strict`: also when one asks for a look).
- `--no-model` asks no model: each check does what code alone can.
- The model is Claude through the Claude Code command and its login; no API key.
- Standard library only, apart from `mobile-journey-core`. Pillow is optional.
