# words

Are the app's own words plain enough to follow?

| Item | What |
|---|---|
| **Takes in** | the texts on one screen, or on a walked journey's screens |
| **Gives back** | jargon, buttons that do not say what happens, unclear errors, one thing under two names |
| **Module** | `words` (default) |
| **Uses a model** | yes: it judges the wording (texts only, no picture); code sets the verdict |
| **Depends on** | `a11y_lens.module`; from `journey_core`: `screen`, `llm` |

```python
from pathlib import Path
from journey_core.llm import ClaudeCodeLLM
from a11y_lens.cli import load_screen
from a11y_lens.words import review, texts_of

screen = load_screen(Path("shot.xml"))
found = review(ClaudeCodeLLM("claude-opus-5-5", "medium"),
               [("Settings", texts_of(screen.elements))])
for seen in found.seen:
    print(seen.kind, seen.words, "->", seen.plainer)
```

## ⚠️ Limits

| Judged | Left alone |
|---|---|
| the app's own words: buttons, labels, messages | others' content: articles, product names |
| texts in the screen file | words only drawn in the picture |

No screen file, or no model: "not checked".

## 📦 Inside

`review.py` the review · `module.py` the module
