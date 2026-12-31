# screenreader

What would a screen reader say, and can a journey be followed by ear? It predicts the
speech in code. It is not a TalkBack or VoiceOver run.

| Item | What |
|---|---|
| **Takes in** | a screen's elements, or a walked journey, and the platform's profile |
| **Gives back** | what is read out, what is wrong with it, whether each step can be found by ear |
| **Modules** | `reader` (default) and `by-ear` (opt-in: reads a walk made with no picture) |
| **Uses a model** | only to pick by ear. The speech and the audit are code |
| **Depends on** | `a11y_lens.module`; from `journey_core`: `screen`, `platform`, `llm` |

```python
from pathlib import Path
from a11y_lens.cli import load_screen
from a11y_lens.screenreader import announce, audit

screen = load_screen(Path("home.xml"))       # the dump from the main README example
print([stop.text for stop in announce(screen.elements)])
# ['Saved places, button', 'unlabeled, button']
print([finding.kind for finding in audit(screen).findings])
# ['unlabeled_image']
```

## 🧭 By ear

```mermaid
sequenceDiagram
    participant C as Code
    participant M as Model
    C->>M: only what a screen reader says, and where the step leads
    M-->>C: the item it would pick
    C->>C: is that the control the walk used?
```

The model never sees the screen. A control with no name fails (WCAG 4.1.2).

## 🔊 How close it is to TalkBack

| Measured on | TalkBack stops | Found by the simulation |
|---|---|---|
| 20 Wikipedia for Android screens, TalkBack 17 | 250 | 249, no extra stops |

This compares where the reader stops, not the wording. VoiceOver was not compared.
It was tuned on these screens, so this does not say how it does on an unseen app. Not
measured: Flutter and Compose-heavy screens. Not modelled: web content, headings, other
windows, TalkBack hints. Recordings: [`tests/data/talkback`](https://github.com/msr2604/mobile-a11y-lens/tree/main/tests/data/talkback),
held by [a test](https://github.com/msr2604/mobile-a11y-lens/blob/main/tests/test_talkback.py).

## 📦 Inside

`announce.py` speech · `audit.py` problems · `order.py` reading order · `walk.py` replay
by ear · `view.py` by-ear view · `module.py` both modules
