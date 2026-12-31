# mobile-a11y-lens

[![ci](https://github.com/msr2604/mobile-a11y-lens/actions/workflows/ci.yml/badge.svg)](https://github.com/msr2604/mobile-a11y-lens/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](https://github.com/msr2604/mobile-a11y-lens/blob/main/LICENSE)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25038407.svg)](https://doi.org/10.5281/zenodo.25038407)

**Give it a screenshot of a mobile app screen. It lists the accessibility issues.**

> This is evidence of problems found by automated checks. It is not a statement that an
> app conforms to WCAG or any law. No problem found does not mean a rule is met.

![A drawing of the test screen: the icon button with no name is outlined in red, and beside it the finding says serious, unlabeled_image, WCAG 1.1.1 and 4.1.2](https://raw.githubusercontent.com/msr2604/mobile-a11y-lens/main/docs/images/first-result.svg)

*A drawing of the test screen used below, with the problem the tool finds on it.*

**Why it matters:** a button with no name is silent, or just "button", to someone who cannot
see the screen. Problems like this are easy to miss by looking, and quick to find from a
screenshot and a list of what is on the screen.

## 🚀 Start

```bash
pip install mobile-a11y-lens pillow
adb exec-out screencap -p > home.png            # the screenshot
adb shell uiautomator dump /sdcard/home.xml     # what a screen reader gets
adb pull /sdcard/home.xml
mobile-a11y-lens shot home.png --screen home.xml --no-model
```

A real run on the test screen (it ends with the note above, left out here):

```text
a11y-lens: home.png (android)

CHECK    VERDICT           SUMMARY
reader   fails             a simulated screen reader stops on 2 items; 1 problem
keys     no problem found  every named control on this screen says it can take focus
colours  not checked       no text, icon or field could be measured, and no model was asked to look: give the screen's elements, or run it with the model
words    not checked       needs a model, and --no-model was given

reader:
  serious  unlabeled_image: home: a button with no name: a screen reader may say only "unlabeled, button", or skip it silently

1 fails, 1 no problem found, 2 not checked
```

Exit code 1: something failed. Drop `--no-model` and Claude also looks at the picture and
the words. `reader` is a simulated screen reader: it predicts, it is not a TalkBack run.

![How it works: a screenshot or a walked journey goes to the checks; each gives back a verdict, a summary and findings](https://raw.githubusercontent.com/msr2604/mobile-a11y-lens/main/docs/images/how-it-works.svg)

## 📥 Input → 📤 Output

| | What |
|---|---|
| **You give** | a PNG, plus `--screen`: the XML from `adb shell uiautomator dump`, or a screen JSON. Or a run folder: `walk RUN --journey ID` |
| **You get** | a table, or `--json` (starts `{"a11y_lens": "0.4.2", ...`): per check a verdict, a summary, and findings with their WCAG rules |
| **Exit code** | 0 nothing failed · 1 something failed · 2 bad input · 3 the model could not answer, or nothing was judged |
| **Needs** | Python 3.12+; Pillow for contrast; for model checks, `claude` signed in, or `--backend api` with `ANTHROPIC_API_KEY` |

## 🧩 Use it in code

```python
from pathlib import Path
from a11y_lens.cli import load_screen
from a11y_lens.module import Shot, Tools
from a11y_lens.modules import find

shot = Shot(png=Path("home.png").read_bytes(), screen=load_screen(Path("home.xml")), name="home")
result = find("reader").judge_shot(Tools(), shot)     # code only: no model
print(result.verdict, result.summary)                 # fails a simulated screen reader stops on 2 items; 1 problem
```

## 📚 More

- [Every check](https://github.com/msr2604/mobile-a11y-lens/blob/main/docs/checks.md), and which need a model
- [Input and output](https://github.com/msr2604/mobile-a11y-lens/blob/main/docs/input-output.md): flags, JSON, exit codes
- [Limits](https://github.com/msr2604/mobile-a11y-lens/blob/main/docs/limits.md) · [Similar tools](https://github.com/msr2604/mobile-a11y-lens/blob/main/docs/SIMILAR.md)
- [What leaves your machine](https://github.com/msr2604/mobile-a11y-lens/blob/main/docs/what-leaves-your-machine.md) · [Responsible use](https://github.com/msr2604/mobile-a11y-lens/blob/main/docs/responsible-use.md)
- One README per check in [`src/a11y_lens/`](https://github.com/msr2604/mobile-a11y-lens/tree/main/src/a11y_lens)

## 🤝 Help

- Using it? [Tell us](https://github.com/msr2604/mobile-a11y-lens/issues/new?template=using-this.yml), and tick the box to join [ADOPTERS.md](https://github.com/msr2604/mobile-a11y-lens/blob/main/ADOPTERS.md).
- [CONTRIBUTING.md](https://github.com/msr2604/mobile-a11y-lens/blob/main/CONTRIBUTING.md) · [SECURITY.md](https://github.com/msr2604/mobile-a11y-lens/blob/main/SECURITY.md)
- Cite: [CITATION.cff](https://github.com/msr2604/mobile-a11y-lens/blob/main/CITATION.cff), DOI [10.5281/zenodo.25038407](https://doi.org/10.5281/zenodo.25038407). Author: Mayuresh Raut ([ORCID](https://orcid.org/0009-0009-4209-4029)).
- Shared types: [mobile-journey-core](https://github.com/msr2604/mobile-journey-core). Walks: [mobile-journeys](https://github.com/msr2604/mobile-journeys).

Not affiliated with, or endorsed by, any other tool or product called "A11y Lens".

## 📜 Licence

Apache-2.0: [LICENSE](https://github.com/msr2604/mobile-a11y-lens/blob/main/LICENSE), [NOTICE](https://github.com/msr2604/mobile-a11y-lens/blob/main/NOTICE).
