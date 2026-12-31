# Every check

Some checks run on code alone. Others need a model to look at the picture or read the
words. With `--no-model`, a check that needs a model says "not checked".

## 📋 The list

| Check | What it finds | Needs a model? |
|---|---|---|
| `reader` | what a screen reader would say (predicted); controls with no name, vague or repeated names, small targets, jumpy reading order | No for the audit. Yes to pick by ear (`--want`, or replaying a walk). With `--heard`, also what the real TalkBack said |
| `by-ear` (opt-in, walks) | whether a walk made with no picture got to the end, and which nameless controls it had to guess | No call here; the walk it reads was made with a model |
| `keys` | controls that do not say they can take focus; finger-only gestures | No |
| `colours` | text, icon and field contrast from the pixels; meaning by colour alone; faint text | Contrast: no (needs Pillow). Colour-only meaning: yes |
| `layout` | at the largest text: text cut off, clipped, overlapping; controls out of reach | Text past the screen edge: no. The rest: yes |
| `motion` (walks) | content that keeps moving; messages that vanish | No |
| `words` | jargon, unclear buttons and errors | Yes |
| `localization` (opt-in) | untranslated words, raw placeholders, text that does not fit, no mirroring | Yes |

Each check has a README under `src/a11y_lens/` with the detail.

## 🔢 Which run by default

| Command | With no `--check` |
|---|---|
| `shot` | `reader`, `keys`, `colours`, `words`. Name `layout` to add it. `--language fr` adds `localization` |
| `walk` | every check for that kind of walk (light, dark, large-text, motion, by-ear, a language), read from `run.json` |

`mobile-a11y-lens list` prints the same list.

## 📏 Which WCAG 2.2 rules

| Check | Rules its findings bear on |
|---|---|
| `reader` | 1.1.1, 1.3.2, 2.4.6, 2.5.8, 4.1.2 |
| `by-ear` | 4.1.2 |
| `keys` | 2.1.1, 2.5.1 |
| `colours` | 1.4.1, 1.4.3, 1.4.11 |
| `layout` | 1.4.4 |
| `motion` | 2.2.1, 2.2.2 |
| `words` | 2.4.6, 3.3.3 |
| `localization` | none: no single WCAG rule covers a poor translation |

With `--json`, `shot` and `walk` put the rules on each finding (`rules`), and `list` gives
them for each kind of finding (`rules_by_kind`). Some hints have none.
