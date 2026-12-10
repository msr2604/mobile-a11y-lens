# mobile-a11y-lens

[![ci](https://github.com/msr2604/mobile-a11y-lens/actions/workflows/ci.yml/badge.svg)](https://github.com/msr2604/mobile-a11y-lens/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](https://github.com/msr2604/mobile-a11y-lens/blob/main/LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://github.com/msr2604/mobile-a11y-lens/blob/main/CONTRIBUTING.md)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25038407.svg)](https://doi.org/10.5281/zenodo.25038407)

**Hand it a screenshot of a mobile app, or a journey someone walked through one. It tells
you who would get stuck, where, and why.** 🔍

The command is `mobile-a11y-lens` (`a11y-lens` for short). It works on Android and iOS screens. Code measures what code
can measure (what a screen reader would say, contrast from the pixels, which controls a
keyboard can reach); Claude looks at the rest (colour used as the only signal, words that
are hard to follow, text that no longer fits). It never touches a phone: it judges
pictures and the data saved with them. Free and open source, made by Mayuresh Raut.

> This is evidence of problems found by automated checks. It is not a statement that an
> app conforms to WCAG or any law. No problem found does not mean a rule is met.

![How it works: one screenshot, or one walked journey read from a run folder, goes to the checks (screen reader, keys, colour and contrast, largest text, motion, plain words, localization); each stands alone and gives back a result: a verdict, a summary and findings](https://raw.githubusercontent.com/msr2604/mobile-a11y-lens/main/docs/images/how-it-works.svg)

## The checks

| Check | Who it helps | What it asks | Model |
|---|---|---|---|
| `reader` | blind people | What would a screen reader say on each screen (simulated in code, not real TalkBack or VoiceOver), and could you get through the journey from that alone? | for the by-ear replay; the audit is code |
| `by-ear` (opt-in) | blind people | Walked again with no picture at all, only what a simulated screen reader says: does it get there? | yes |
| `keys` | people who cannot use a touch screen | Does every control the journey used say it can take keyboard focus (no key is pressed)? Does any step need a gesture only a finger can make? | no |
| `colours` | people with low vision or who see colour differently | Does text and every icon have enough contrast? Is anything told by colour alone? | yes; contrast is measured by code |
| `layout` | people with low vision | With the largest text, does anything get cut off, overlap or slide out of reach? | yes; what runs past the screen's edge is found by code |
| `motion` | people who read slowly, use a magnifier or are distracted by movement | Does anything keep moving with no way to pause it? Do messages vanish before they can be read? | no |
| `words` | people with cognitive or learning disabilities, and second-language readers | Are the app's own words plain and clear? | yes |
| `localization` (opt-in) | people who use the app in another language | Is everything translated, does it fit, are dates and numbers written the local way? | yes |

Each finding is filed under the WCAG 2.2 rule it bears on, when there is one: some are not
about a rule at all (jargon in `words`, a missed translation in `localization`) and are
filed under none. Every check has its own folder
under [`src/a11y_lens/`](https://github.com/msr2604/mobile-a11y-lens/tree/main/src/a11y_lens)
with a short README: what it takes in, what it gives back, and how it decides.

## Quick start

```bash
pip install mobile-a11y-lens
a11y-lens list
```

Optional: `pip install pillow` lets the colours check measure contrast and draw how the
screen looks to people who see colour differently. Checks that need a model use Claude
through the [Claude Code](https://claude.com/claude-code) command (`claude`), signed in
to your Claude plan.

Teams and CI can use an Anthropic API key instead: `pip install "mobile-journey-core[api]"`,
put the key in `ANTHROPIC_API_KEY`, and add `--backend api` (or set `JOURNEY_BACKEND=api`).
This backend is new: it is tested against a stand-in for the API and is not yet in daily
use.

Then:

```bash
# one screenshot, with the screen's elements (better), or without them
a11y-lens shot home.png --screen home.json
a11y-lens shot home.png --check colours,words

# a screenshot taken with the phone's text at its largest, or the app in French
a11y-lens shot big.png --check layout
a11y-lens shot accueil.png --language fr

# no model at all: only what code can tell (colours still measures contrast, the reader
# still finds controls with no name); a check that can do nothing without a model says
# "not checked"
a11y-lens shot home.png --screen home.json --no-model

# one journey from a walk's run folder: the checks for that kind of walk run
a11y-lens walk runs/20261208-0901 --journey search
a11y-lens walk walks/large-text/runs/20261208-1010 --journey search
```

A short table comes back:

```text
a11y-lens: home.png (android)

CHECK    VERDICT           SUMMARY
reader   fails             a simulated screen reader stops on 3 items; 1 problem and 1 hint
keys     fails             1 control on this screen does not say it can take focus
colours  no problem found  ...

reader:
  serious  unlabeled_image: home: a button with no name: a simulated screen reader says only "unlabeled, button"
  hint     tight_target: home: the button "Menu" is 40 by 40 points; the platforms advise 48
keys:
  blocks   unreachable: home: “Settings” does not say it can take focus, so a keyboard cannot get to it

2 fails, 1 no problem found

This is evidence of problems found by automated checks. It is not a statement that an app conforms to WCAG or any law. No problem found does not mean a rule is met.
```

The exit code, for CI:

| Code | Means |
|---|---|
| 0 | nothing failed |
| 1 | something code measured or read fails (with `--strict`, also "check": a place someone should look) |
| 2 | the input was wrong or could not be read (a damaged run folder, an unreadable file), with the reason on stderr. A crash is never 1: the checks that finished are still printed |
| 3 | nothing failed, but the model could not answer for some check or some screen (not signed in, a plan limit, a time-out), or no check could judge anything at all. What code measured on those screens still counts. This is 3 with `--strict` too |

When the model cannot be used at all (no `claude` command, not signed in, no API key),
the reason is printed once on stderr and every check does what code alone can, as with
`--no-model`. The results are printed, and the exit code is 3 unless something code
found calls for 1.

What a model judged is printed with "(model)" and kept in the JSON (`"by_model": true`),
and the check's verdict counts it, but it does not make the exit code 1: the same
screenshot can get another answer on another run. Add `--model-fails` to let it.

A "hint" is a place to look that nothing is counted against: it never makes a check fail
or ask for a look, and summaries count it apart from problems.

With no `--check`, `shot` runs the checks for an ordinary screenshot: `reader`, `keys`,
`colours` and `words`. `layout` runs only when named, since it judges a screenshot taken
with the phone's text at its largest; `--language` adds `localization`.

## The input

**From any Android phone or emulator, with nothing but `adb`:**

```bash
adb exec-out screencap -p > home.png            # the picture
adb shell uiautomator dump /sdcard/home.xml     # what a screen reader gets
adb pull /sdcard/home.xml
mobile-a11y-lens shot home.png --screen home.xml --no-model
```

That needs no model and no sign-in: the screen-reader, keyboard and contrast checks run
from the two files alone (contrast needs `pip install pillow`).

Two kinds, and every check takes one or both:

| Input | Command | What it is |
|---|---|---|
| **One screenshot** | `a11y-lens shot PICTURE.png [--screen SCREEN]` | a PNG from anywhere. `SCREEN` is the screen's elements (what a screen reader gets: class, text, description, bounds, clickable, focusable...). It can be the XML file Android's own `adb shell uiautomator dump` writes, or JSON in the shape of [`journey_core.screen.screen_to_dict`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/screen.py). Without it, only the checks that look at pictures can judge. |
| **One walked journey** | `a11y-lens walk RUN_FOLDER --journey ID` | a run folder in the [`RunSpace`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/workspace.py) layout: `steps.jsonl` (one line per move), `shots/0001.png` and `shots/0001.json` for each step. How the walk ended is read from `walk.json` in the folder or the journey list beside it; when neither says, give it with `--ended completed`. |

Other options: `--check` (comma-separated; `colours:dark` and `localization:fr` name the
walk a check judges), `--platform android|ios`, `--want TEXT` (the screen reader looks for
it by ear), `--language fr`, `--model`, `--effort`, `--json`.

`walk` judges a run as the kind of walk it is, which its `run.json` records (`"extra":
{"walk": "dark"}`; a run that records none is the ordinary light walk). With no `--check`,
or with `all`, the checks for that kind of walk run: `colours:dark` on a dark-mode walk,
`layout` on a largest-text walk. A check named for another kind of walk says "not
checked" and which run folder it needs, rather than judge light screens as if they were
dark ones. `motion` and `by-ear` need runs that mobile-journeys walked that way: this tool
reads walks, it never walks an app itself.

What `walk` does not do: it reads each step as the walk saw it. Pictures captured along
the route in another way (dark mode, larger text, another language) are not read, so point
it at the run folder of a walk made that way. It also does not look for the light walk of
the same journey, which localization compares with; it judges without it and says so.

## The output

`--json` gives one shape for both commands. Each entry under `results` is a check's
`Result.to_dict()`, with the check's name beside it:

```json
{
  "a11y_lens": "0.2.1",
  "input": {"kind": "shot", "picture": "home.png", "screen": "home.json", "platform": "android"},
  "results": {
    "keys": {
      "module": "keys", "label": "Keyboard", "walk": "light", "version": "2",
      "verdict": "fails",
      "summary": "1 control on this screen does not say it can take focus",
      "findings": [
        {"kind": "unreachable", "severity": "blocks", "where": "home",
         "detail": "“Settings” does not say it can take focus, so a keyboard cannot get to it"}
      ],
      "facts": {},
      "cost_usd": 0.0
    }
  },
  "note": "This is evidence of problems found by automated checks. It is not a statement that an app conforms to WCAG or any law. No problem found does not mean a rule is met."
}
```

| Field | Values |
|---|---|
| `verdict` | `no problem found`, `check` (worth a look), `fails`, `not checked` (with the reason in `summary`) |
| `note` | the same sentence in every answer: what the results are, and are not, evidence of |
| `severity` | `blocks` and `serious` fail; `minor` asks for a look; a `hint` counts against nothing |
| `facts` | numbers worth keeping: stops read out, steps judged, contrast measured... |
| `cost_usd` | what the model calls would cost at API list prices (on a Claude plan you pay the plan) |

## How a check runs

```mermaid
sequenceDiagram
    participant You
    participant CLI as a11y-lens
    participant Check as A check
    participant Claude as Claude (only if needed)
    You->>CLI: a screenshot, or a run folder and a journey
    CLI->>CLI: read it into a Shot or a Walked
    loop each check picked
        CLI->>Check: judge(Shot or Walked)
        Check->>Check: measure what code can
        opt the check needs eyes
            Check->>Claude: the picture and what code found
            Claude-->>Check: what it saw, as structured data
        end
        Check-->>CLI: Result: verdict, summary, findings
    end
    CLI-->>You: a table, or JSON, and an exit code
```

## Use it from Python

```python
import json
from pathlib import Path

from journey_core.llm import ClaudeCodeLLM
from journey_core.screen import screen_from_dict

from a11y_lens.module import Shot, Tools
from a11y_lens.modules import find

screen = screen_from_dict(json.loads(Path("home.json").read_text()))
shot = Shot(png=Path("home.png").read_bytes(), screen=screen, name="home")

result = find("reader").judge_shot(Tools(), shot)     # code only: no model needed
print(result.verdict, result.summary)

tools = Tools(llm=ClaudeCodeLLM("claude-opus-5-5", "medium"))
print(find("colours").judge_shot(tools, shot).to_dict())
```

A walked journey goes the same way: `a11y_lens.reading.read_walked(RunSpace(folder),
"search")` gives the `Walked`, and `find("keys").judge(Tools(), walked)` judges it. Each
check is also usable piece by piece (`a11y_lens.colors.measure`,
`a11y_lens.screenreader.announce`...): see the folder READMEs.

## Choices worth knowing

- **Large text** counts as 18 dp and up, as Android's own tools have it. Read strictly,
  WCAG's 18 pt is 24 dp, so text between 18 and 24 dp is held here to 3 to 1 where a
  strict reading asks 4.5 to 1 ([colors/contrast.py](https://github.com/msr2604/mobile-a11y-lens/blob/main/src/a11y_lens/colors/contrast.py)).
- **The colour-vision pictures** are worked out from the colours as the screenshot stores
  them, not in linear light. That is enough to ask "can these still be told apart", not to
  match what one person sees.
- **"Can take focus"** in `keys` is each element's own flag. On Android views it means
  keyboard focus; on Flutter and on iOS it says what the screen reader can reach, so a
  clean result there says less about a keyboard.
- **`motion` and `by-ear`** judge what a walk made by mobile-journeys recorded (a probe
  on each screen, a walk by ear). This tool reads walks; it does not walk an app itself.

## Similar tools

Good tools already exist, and you should use them too. 🙌

- **Google Accessibility Scanner** and the **Accessibility Test Framework** (Android):
  rules on one screen at a time (labels, touch targets, contrast), in an app or in
  Espresso tests.
- **Xcode Accessibility Inspector** and `performAccessibilityAudit` (iOS): Apple's audit,
  by hand or in XCUITest.
- **axe DevTools Mobile** (Deque): a commercial rule engine for both platforms, tied to WCAG.
- Research tools such as **Latte**, **Groundhog** and **AXNav** that use a screen reader to
  run whole tasks.

What this one adds: it judges a **journey**, not just a screen (can you get from start to
finish by ear or by keyboard?), it covers things rules struggle with (colour-only meaning,
plain words, text at the largest size, motion, translation) by asking a model only where
code cannot tell, and it judges from saved pictures, so it runs anywhere with no phone
attached. More in [docs/SIMILAR.md](https://github.com/msr2604/mobile-a11y-lens/blob/main/docs/SIMILAR.md).

## Where it comes from

It began as the accessibility part of
[mobile-journeys](https://github.com/msr2604/mobile-journeys), which walks an app's user
journeys on a phone and keeps the run folders this tool reads. The shared types (screens,
platforms, the model interface, run folders) live in
[mobile-journey-core](https://github.com/msr2604/mobile-journey-core).

A simulated screen reader is not TalkBack or VoiceOver, and no tool can say an app is
accessible: a clean result means these checks found nothing, not that real people will
not get stuck. Test with the people the app is for. 💙

> **About the name.** This project is **mobile-a11y-lens**. It is not affiliated with, or
> endorsed by, any other tool or product called "A11y Lens".

## 👋 Using it? Tell us

If mobile-a11y-lens helped you, even once, please
[say so with this short form](https://github.com/msr2604/mobile-a11y-lens/issues/new?template=using-this.yml).
It takes a minute. Knowing who uses it, and what for, decides what gets built next. Tick
the box and you are added to [ADOPTERS.md](https://github.com/msr2604/mobile-a11y-lens/blob/main/ADOPTERS.md).

## 📚 How to cite

If it helps your work, please cite it. GitHub's **Cite this repository** button (on the
right of the repository page) gives the entry from
[CITATION.cff](https://github.com/msr2604/mobile-a11y-lens/blob/main/CITATION.cff).

DOI (all versions): [10.5281/zenodo.25038407](https://doi.org/10.5281/zenodo.25038407).

Author: Mayuresh Raut ([ORCID 0009-0009-4209-4029](https://orcid.org/0009-0009-4209-4029)).

## Contributing

New checks are welcome: see [CONTRIBUTING.md](https://github.com/msr2604/mobile-a11y-lens/blob/main/CONTRIBUTING.md).
Security reports: [SECURITY.md](https://github.com/msr2604/mobile-a11y-lens/blob/main/SECURITY.md).
To cite it: [CITATION.cff](https://github.com/msr2604/mobile-a11y-lens/blob/main/CITATION.cff).

Apache-2.0. See [LICENSE](https://github.com/msr2604/mobile-a11y-lens/blob/main/LICENSE)
and [NOTICE](https://github.com/msr2604/mobile-a11y-lens/blob/main/NOTICE).
