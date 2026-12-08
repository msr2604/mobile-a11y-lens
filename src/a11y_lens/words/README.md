# words

Are the app's own words plain enough to follow?

| Item | What |
|---|---|
| **Takes in** | the texts on one screen, or on the screens of a walked journey |
| **Gives back** | jargon, buttons that do not say what happens, unclear errors, one thing under two names |
| **Module** | `words` (default) |
| **Uses a model** | yes: it judges the wording; code sets the verdict |
| **Depends on** | `a11y_lens.module`; from `journey_core`: `screen`, `llm` (the model interface) |

## Use it alone

```bash
a11y-lens shot shot.png --screen shot.json --check words
a11y-lens walk runs/RUN --journey search --check words
```

```python
import json
from journey_core.llm import ClaudeCodeLLM
from journey_core.screen import screen_from_dict
from a11y_lens.words import review, texts_of

screen = screen_from_dict(json.load(open("shots/0003.json")))

found = review(ClaudeCodeLLM("claude-opus-5-5", "medium"),
               [("Settings", texts_of(screen.elements))])
for seen in found.seen:
    print(seen.kind, seen.words, "->", seen.plainer)
```

Only the app's own words are judged (buttons, labels, messages). Content written by others
that the app merely shows, such as an article or a product name, is left alone.

## Inside

`review.py` the review · `module.py` the module
