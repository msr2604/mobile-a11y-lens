# motion

Does a screen move by itself, or show messages that vanish before they can be read?

| Item | What |
|---|---|
| **Takes in** | a way to look at a screen (a function that returns its elements) and a clock |
| **Gives back** | content that keeps moving with no way to pause it; messages that came and went |
| **Module** | `motion`, on a motion walk: each new screen is watched, untouched |
| **Uses a model** | no: code only |
| **Depends on** | `a11y_lens.module`; `journey_core.screen` |

```python
from a11y_lens.motion import watch

motion = watch(look)        # look() returns the screen as it is now; nothing is touched
for finding in motion.findings:
    print(finding.kind, finding.detail)    # moves, vanishing_message
```

## ⚠️ Limits

| What | Why |
|---|---|
| no single screenshots | one picture says nothing about movement |
| it compares the list of elements, not the picture | a video, GIF or animation that plays inside one element is **not seen**. "Nothing in the list of elements changed" does not mean nothing moved: look for yourself |
| needs a motion walk | mobile-journeys watches during the walk; this tool reads it |

## 📦 Inside

`watch.py` watching one screen · `module.py` the module and the probe a walk runs
