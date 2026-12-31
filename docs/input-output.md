# Input and output

```mermaid
flowchart LR
    A[PNG] --> S[shot]
    B[uiautomator XML or screen JSON] -.->|--screen| S
    R[run folder] --> W[walk --journey ID]
    S --> C[checks] --> O[table or JSON, exit code]
    W --> C
```

## 📥 Input

| Command | What you give |
|---|---|
| `shot PICTURE.png [--screen FILE]` | one PNG. `FILE`: XML from `adb shell uiautomator dump`, or JSON from `journey_core.screen.screen_to_dict`. Without it, checks that need elements say "not checked" |
| `walk RUN --journey ID` | a run folder: `steps.jsonl`, and `shots/0001.png` + `shots/0001.json` per step. Give `--ended` if the folder does not say how the walk ended |

| Flag | What it does |
|---|---|
| `--check a,b` | which checks run; `colours:dark`, `localization:fr` name the walk |
| `--no-model` | ask no model |
| `--want TEXT` | `reader` looks for this by ear (model) |
| `--language fr` | adds `localization` |
| `--backend plan\|api` | the `claude` command (default), or the Anthropic API with `ANTHROPIC_API_KEY` |
| `--platform`, `--model`, `--effort` | platform, Claude model, effort |
| `--strict` | exit 1 on "check" too |
| `--model-fails` | let model findings set exit 1 |
| `--json` | JSON instead of a table |

## 📤 Output

`--json` per check gives `module`, `label`, `walk`, `version`, and:

| Field | Values |
|---|---|
| `verdict` | `no problem found`, `check` (worth a look), `fails`, `not checked` (reason in `summary`) |
| `findings` | each with `kind`, `severity`, `where`, `detail`, `by_model`, `rules` (WCAG 2.2, such as `["4.1.2"]`; empty when no single rule fits) |
| `severity` | `blocks` and `serious` fail; `minor` asks for a look; `hint` counts for nothing |
| `facts` | numbers worth keeping, such as the stops read out |
| `cost_usd` | model calls at API list prices |

The top also has `a11y_lens` (version), `input` and `note` (the same sentence every time).

## 🚦 Exit codes

| Code | Means |
|---|---|
| 0 | nothing failed |
| 1 | something code found fails (`--strict`: also "check") |
| 2 | bad input, or a check crashed. Reason on stderr |
| 3 | nothing failed, but the model could not answer, or nothing was judged |

A model finding sets exit 1 only with `--model-fails`: the same picture can get another
answer next time.
