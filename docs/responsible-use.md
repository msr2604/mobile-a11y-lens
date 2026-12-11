# Responsible use

a11y-lens reads pictures and screen files. It never opens or drives an app, and it
downloads nothing from an app store. Care is about what you capture and how you read
the results.

## ✅ Do and don't

| Do | Don't |
|---|---|
| judge apps you own or may test | judge apps you have no right to test |
| capture on an emulator, signed out or with a test account | capture real people's data |
| use `--no-model` when screens must stay on your machine | send screens with secrets to a model |
| read results as places to look | call a clean result proof of accessibility or of WCAG |
| say the screen reader output is predicted | say it is what TalkBack said |
| check "(model)" findings by eye | treat a model finding as measured |
| test with the disabled people the app is for | use this tool instead of them |

## 🧭 Before you share

```mermaid
flowchart TD
    A[results] --> B{real people's data in the screenshots?}
    B -->|yes| C[remove it first]
    B -->|no| D{findings marked model?}
    C --> D
    D -->|yes| E[check them by eye]
    D -->|no| F[share, with the note every result carries]
    E --> F
```
