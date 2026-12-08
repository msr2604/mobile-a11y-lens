# localization

Is a screen properly shown in the language it was asked for?

| Item | What |
|---|---|
| **Takes in** | one screenshot of the app in a language, the screen's elements, and (when known) the texts of the same journey in the app's first language |
| **Gives back** | words left untranslated, translations that do not fit, placeholders shown raw, wrong formats, a screen not mirrored for right-to-left languages |
| **Module** | `localization:CODE` (opt-in): `localization:fr`, `localization:ar` |
| **Uses a model** | to look at the picture; raw placeholders and unchanged texts are found by code |
| **Depends on** | `a11y_lens.module`; from `journey_core`: `screen`, `llm` (the model interface) |

## Use it alone

```bash
a11y-lens shot shot.png --screen shot.json --check localization --language fr
a11y-lens walk walks/language-fr/runs/RUN --journey search --check localization:fr
```

```python
from a11y_lens.localization import leftovers, same_as

print(leftovers(["Bonjour %1$s", "settings_title", "Rechercher"]))
# [('placeholder', 'Bonjour %1$s'), ('raw_key', 'settings_title')]
print(same_as(["Rechercher", "Settings"], {"Settings", "Search"}))   # ['Settings']
```

## Where the pictures come from

Something else shows each screen in the language and takes the picture. In mobile-journeys
no journey is walked in another language (its safety guard reads words, and in another
language it cannot): the app's own language is switched for a moment on each screen of the
saved route, the screen is photographed, and the language is put back.

## Inside

`texts.py` what code can tell · `review.py` one screenshot reviewed · `module.py` the
module
