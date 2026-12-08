# Similar tools

Other tools that check mobile screens for accessibility, what each does, and what we
took from it. Use them alongside this one: they see things it does not.

| Tool | What it does | What we learned, and how we differ |
|---|---|---|
| [Google Accessibility Scanner](https://support.google.com/accessibility/android/answer/6376559) and the [Accessibility Test Framework](https://developer.android.com/training/accessibility/testing) (Android) | Rule checks on the screen in front of you (missing labels, small touch targets, contrast), in an app on the phone or inside Espresso tests. In Espresso it fails a test only on errors, not on warnings. | We copied that split: the exit code is 1 only when a check *fails*, and `--strict` also fails on "worth a look". The rules there judge one screen; `reader` and `keys` also ask whether the whole journey can be done. |
| [Xcode Accessibility Inspector](https://developer.apple.com/documentation/accessibility/performing-accessibility-audits-for-your-app) and `performAccessibilityAudit` (iOS) | Apple's audit, by hand or from an XCUITest, filtered by category (contrast, Dynamic Type...), with a way to let known issues through. | Picking categories maps to `--check`. A way to accept a known finding (a baseline file) is not here yet: see the ideas below. |
| [axe DevTools Mobile](https://www.deque.com/axe/devtools/mobile-accessibility/) (Deque, commercial) | A rule engine for Android and iOS, each rule tagged with its WCAG criterion and a severity. | Same idea for us: every kind of finding names the WCAG 2.2 rules it bears on (`Module.rules`), and has a severity. Deque's rules run in the app or with Appium; ours judge saved pictures, so no device or SDK is needed. |
| [Latte](https://ics.uci.edu/~seal/projects/latte) (research, Android) | Turns existing GUI tests into use cases and runs them again with a screen reader or a switch, to see if the task can still be done. | The main lesson: judge the *task*, not only the screen. `reader` replays each step of a walked journey by ear; `by-ear` walks it again with no picture. |
| [Groundhog](https://ics.uci.edu/~seal/projects/groundhog) (research, Android) | Crawls an app and tries each control with and without assistive services, with a video of how to reproduce a problem. | Every finding here says where (screen, step) in plain words; a picture strip of the failing step is a good next step. |
| [AXNav](https://machinelearning.apple.com/research/axnav) (research, Apple) | A model plans and runs manual accessibility tests through VoiceOver from plain-language instructions, and makes videos of them. | Like AXNav we let a model do what rules cannot, but only for what code cannot tell, and the model only sees what a screen reader would say when it judges by ear. |

## Ideas not built yet

- **A baseline file** of accepted findings (like Xcode's known-issue filter), so CI fails
  only on new ones.
- **Adjustable thresholds**, such as the touch-target size (Accessibility Scanner lets you
  change it).
- **A picture of each failing step** in the output, the way Groundhog gives a video.
- **Reading other tools' results** (ATF, Xcode audits) as findings, so one report shows all.
