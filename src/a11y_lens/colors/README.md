# colors

Does a screen work for people who see colour and contrast differently?

| Item | What |
|---|---|
| **Takes in** | one screenshot, the screen's elements if any, the platform's profile |
| **Gives back** | measured contrast of text, icons and field edges; four colour-vision views; what stops working |
| **Module** | `colours` (default); `colours:dark` on a dark-mode walk |
| **Uses a model** | to look at the picture. Contrast and the views are code |
| **Depends on** | `a11y_lens.module`; from `journey_core`: `screen`, `platform`, `llm`; Pillow (optional) |

```python
from pathlib import Path
from a11y_lens.cli import load_screen
from a11y_lens.colors import measure, simulate

png = Path("shot.png").read_bytes()
for text in measure(png, load_screen(Path("shot.xml")).elements):
    if text.passes is False:                 # None: not measured
        print(text.text, text.ratio, "needs", text.needed)
Path("red-weak.png").write_bytes(simulate(png, "protan") or b"")
```

## 🧭 How it judges

| Who | What | Rule |
|---|---|---|
| code | text contrast from the pixels: 4.5:1, large text 3:1 | 1.4.3 |
| code | icon and text-field edge contrast: 3:1 | 1.4.11 |
| code | the screen for red-weak, green-weak, blue-weak, no-colour vision | |
| model | meaning by colour alone, states that look alike | 1.4.1 |
| model | faint text, icons or outlines code cannot reach | 1.4.3, 1.4.11 |

A part with something drawn over it is not measured. Over an open sheet or dialog, a
contrast that would fail goes to the model, never fails.

## 📦 Inside

`contrast.py` text · `parts.py` icons and fields · `pixels.py` pixel maths · `vision.py`
views · `review.py` one screenshot · `module.py` the module
