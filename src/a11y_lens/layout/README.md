# layout

Does a screen still work with the text at its largest size?

| Item | What |
|---|---|
| **Takes in** | one screenshot taken with large text, and the screen's elements if any |
| **Gives back** | text cut off, clipped or overlapping, controls out of reach, text that did not grow |
| **Module** | `layout`, on a `large-text` walk (text at 200%) or a named shot |
| **Uses a model** | to look at the picture. Text past the screen's edge is code, also with no model |
| **Depends on** | `a11y_lens.module`; from `journey_core`: `screen`, `llm` |

```python
from pathlib import Path
from a11y_lens.cli import load_screen
from a11y_lens.layout import fit

for problem in fit(load_screen(Path("large-text.xml"))):
    print(problem.kind, problem.detail, "certain" if problem.certain else "look here")
```

## 🧭 Who finds what

| Who | What |
|---|---|
| code, certain | a text or control whose box runs past the screen's side |
| code, then model | two texts' boxes overlap: the model checks the picture |
| model | cut off, clipped, did not grow, out of reach |

No model and nothing found by code: "not checked". Something else sets the text size.

## 📦 Inside

`fit.py` the elements alone · `review.py` one screenshot · `module.py` the module
