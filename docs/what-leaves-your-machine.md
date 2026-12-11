# What leaves your machine

```mermaid
flowchart LR
    F[PNG and screen file] --> L[a11y-lens]
    L -->|--no-model| X[nothing sent]
    L -->|default| C[claude command] --> A[Anthropic]
    L -->|--backend api| A
```

## 🛡️ Where it goes

| Mode | Sent to |
|---|---|
| `--no-model` | nothing, nowhere |
| default | the `claude` command, signed in to your Claude plan, which sends it to Anthropic |
| `--backend api` | the Anthropic API, billed to the key in `ANTHROPIC_API_KEY` |

The package's own code opens no network connection and starts no program; a test checks
every import. The model call is made by mobile-journey-core.

## 📤 What each check sends

| Check | Sent to the model |
|---|---|
| `reader` | only the text a screen reader would say, and the goal. No picture |
| `colours` | the screenshot, four colour-vision copies, the measured contrast |
| `layout` | the screenshot, and what code found |
| `words` | the screen's texts. No picture |
| `localization` | the screenshot, its texts, the language |
| `keys`, `motion`, `by-ear` | nothing |

Pictures are shrunk to at most 1200 pixels on the longest side, as JPEG, when possible.
A screenshot shows all that is on screen. Texts can include what was typed into fields.
Do not judge screens you would not share with Anthropic.

## 💾 Written to disk

a11y-lens writes no files: results go to the terminal. With the `claude` command, each
call uses a temporary folder that is removed after it. What the `claude` command itself
keeps depends on its own settings.
