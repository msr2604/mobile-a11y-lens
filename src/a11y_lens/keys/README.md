# keys

Can a journey be done with a keyboard, without touching the screen?

| Item | What |
|---|---|
| **Takes in** | one screen, or a walked journey's steps |
| **Gives back** | controls that do not say they can take focus; steps that need a finger gesture |
| **Module** | `keys` (default) |
| **Uses a model** | no: code only |
| **Depends on** | `a11y_lens.module`; `journey_core.screen` |

```python
from pathlib import Path
from a11y_lens.cli import load_screen
from a11y_lens.keys import out_of_reach

print(out_of_reach(load_screen(Path("home.xml"))))   # [] on the main README example
```

## ⚠️ Not looked at

| What | Why |
|---|---|
| focus order, visible focus, traps | it reads flags; it presses no keys |
| Switch Access | that works through screen reader actions |
| iOS | it never says what can take keyboard focus: the answer is always "not checked" |
| a real keyboard on Flutter | there the flag means the screen reader |

## 📦 Inside

`check.py` the check · `module.py` the module
