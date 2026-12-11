# Similar tools

Good tools already exist. Use them too: they see things this one does not.

## 🔎 The tools

| Tool | What it does | How this one differs |
|---|---|---|
| [Google Accessibility Scanner](https://support.google.com/accessibility/android/answer/6376559) and the [Accessibility Test Framework](https://developer.android.com/training/accessibility/testing) (Android) | Rule checks on one screen (labels, touch targets, contrast), on the phone or in Espresso tests. Fails a test only on errors | Same split here: exit 1 only on "fails", `--strict` adds "check". `reader` and `keys` also judge a whole walked journey |
| [Xcode Accessibility Inspector](https://developer.apple.com/documentation/accessibility/performing-accessibility-audits-for-your-app) and `performAccessibilityAudit` (iOS) | Apple's audit, by hand or in XCUITest, by category | Categories map to `--check`. Accepting known issues is not built yet |
| [axe DevTools Mobile](https://www.deque.com/axe/devtools/mobile-accessibility/) (Deque, commercial) | A rule engine for Android and iOS, each rule tied to WCAG | Findings here name WCAG 2.2 rules too. It judges saved pictures, so no device or SDK is needed |
| [Latte](https://ics.uci.edu/~seal/projects/latte) (research, Android) | Replays GUI tests with a screen reader or a switch | Same idea: judge the task. `reader` replays a walk by ear; `by-ear` reads a walk made with no picture |
| [Groundhog](https://ics.uci.edu/~seal/projects/groundhog) (research, Android) | Crawls an app, tries each control with assistive services, records video | Findings say where in plain words. No pictures of failing steps yet |
| [AXNav](https://machinelearning.apple.com/research/axnav) (research, Apple) | A model runs manual tests through VoiceOver | A model is used only where code cannot tell. By ear, it sees only what a screen reader would say |

## 💡 Not built yet

- A baseline file of accepted findings, so CI fails only on new ones.
- Adjustable thresholds, such as tap target size.
- A picture of each failing step in the output.
- Reading other tools' results as findings.
