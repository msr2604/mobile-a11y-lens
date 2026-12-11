# Contributing

## 🚀 Setup

```bash
make setup        # venv with the package, mobile-journey-core and dev tools
make check        # ruff, mypy --strict, pytest: what CI runs (Python 3.12 to 3.14)
```

Working on mobile-journey-core too? `make setup CORE=../mobile-journey-core`. Use the
standard library only, apart from mobile-journey-core. Pillow stays optional.

## 🧭 How the code is organised

| Part | What | May use |
|---|---|---|
| `module` | the contract: `Shot`, `Walked`, `Tools`, `Result`, `Finding`, `Module` | nothing here |
| one folder per check | one check | `module`; from core only `screen`, `platform`, `llm` |
| `modules` | the list of every check | the checks |
| `reading` | a walk read from a run folder | `module` |
| `cli` | the command | `modules`, `module`, `reading` |

`tests/test_architecture.py` fails when a part imports what it may not. Move the code;
do not loosen the rule.

## 🧩 Add a check

1. A folder under `src/a11y_lens/`. Code measures first; ask the model
   (`journey_core.llm.ask_with_retry`) only for what code cannot tell.
2. A `module.py` with a `Module`: `key`, `label`, `who`, `judge` and/or `judge_shot`,
   `uses_model`, WCAG `rules`. Nothing to judge? `not_checked(why)`, never a guess.
3. Add it to `modules.ALL`, and to `CHECKS` in `tests/test_architecture.py`.
4. A `README.md` with **Takes in**, **Gives back** and **Depends on** rows.
5. Tests with `journey_core.testing` (`FakeLLM`, `FakeClock`, `el()`). No test starts a
   model, a phone or the network.

Bump a check's `version` when it changes how it judges.

## 📦 Releasing

| When | Step |
|---|---|
| once | On PyPI, add a trusted publisher: project and repository `mobile-a11y-lens`, owner `msr2604`, workflow `release.yml`, environment `pypi` |
| once | In GitHub *Settings → Environments*, create `pypi` |
| each time | Set the version in `src/a11y_lens/__init__.py` and `CITATION.cff`; add a `CHANGELOG.md` section. A test checks they agree |
| each time | `make check`, push, then publish a GitHub release tagged `v` + version |

The `release` workflow checks the commit is on main, runs lint, types and tests, checks the
tag, builds and publishes. mobile-journey-core must be on PyPI first.
