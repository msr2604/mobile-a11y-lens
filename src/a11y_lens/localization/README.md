# localization

Is a screen properly shown in the language it was asked for?

| Item | What |
|---|---|
| **Takes in** | a screenshot of the app in a language, its elements, and (if known) the first language's texts |
| **Gives back** | untranslated words, text that does not fit, raw placeholders, wrong formats, no right-to-left mirroring |
| **Module** | `localization:CODE` (opt-in), such as `localization:fr` or `--language fr` |
| **Uses a model** | yes. Code spots raw placeholders, but the check runs only with a model |
| **Depends on** | `a11y_lens.module`; from `journey_core`: `screen`, `llm` |

```python
from a11y_lens.localization import leftovers, same_as

print(leftovers(["Bonjour %1$s", "settings_title", "Rechercher"]))
# [('placeholder', 'Bonjour %1$s')]
print(same_as(["Rechercher", "Settings"], {"Settings", "Search"}))
# ['Settings']
```

## 🧭 Who finds what

| Who | What |
|---|---|
| code | a placeholder shown raw: it fails |
| code, then model | text shaped like a key name, or the same as in the first language |
| model | anything else not properly in the language |

Something else switches the app's language and takes the picture.

## 📦 Inside

`texts.py` what code can tell · `review.py` one screenshot · `module.py` the module
