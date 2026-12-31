# Limits

## ⚠️ What it is not

| It is | It is not |
|---|---|
| a prediction of what a screen reader would say | a real TalkBack or VoiceOver run |
| checks on saved pictures and screen files | a tool that touches a phone |
| evidence of problems found | a statement that an app meets WCAG or a law |

Test with the people the app is for. How close the reader is to TalkBack: see the
[screenreader README](../src/a11y_lens/screenreader/README.md).

## 🙈 Not looked at

- Web content inside an app.
- Focus order, visible focus, focus traps: `keys` reads flags and presses no keys.
- The keyboard on iOS: it never says what can take focus, so `keys` says "not checked".
- On Flutter, "can take focus" means the screen reader, not a keyboard.
- What the app keeps from screen readers, what lies past the edge of the screen and what the
  keyboard covers. A walk from before December 2026 does not say what is kept from readers.
- The words on an iOS button, unless the app lists them as a text of their own.
- Movement in one screenshot: `motion` needs a motion walk.
- Movement in the picture itself: `motion` compares the list of elements, not pixels. A
  video, GIF or animation that leaves the list unchanged is not seen (WCAG 2.2.2).

## 🎯 How often it is wrong

Not measured, for any check. Look at each finding before you file a bug or fail a build
on it.

## 🔧 Choices worth knowing

| Choice | Effect |
|---|---|
| Large text starts at 18 dp, as in Android's tools | strict WCAG says 24 dp; text of 18 to 24 dp is held to 3:1, not 4.5:1 |
| Colour-vision views use stored colours, not linear light | enough to ask "can these be told apart" |
| Targets under 48 dp (Android) or 44 pt (iOS) | a hint only, when within WCAG |
| No density saved with a screen | measured as a typical phone; sizes say "about" |
