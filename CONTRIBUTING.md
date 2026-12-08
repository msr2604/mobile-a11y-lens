# Contributing

## Setup

```bash
make setup        # a virtual environment with the package, mobile-journey-core and the dev tools
make check        # lint (ruff), types (mypy --strict), tests (pytest)
```

`mobile-journey-core` is not on PyPI yet, so `make setup` installs it from GitHub. Working
on both at once? `make setup CORE=../mobile-journey-core` installs your local copy.

`make check` is exactly what CI runs, on Python 3.12, 3.13 and 3.14. A change is ready
when it passes. Apart from `mobile-journey-core`, the package uses the standard library
only; keep it that way. Pillow stays optional and is loaded by name (`importlib`).

## How the code is organised

| Part | What | May use here |
|---|---|---|
| `module` | the contract: `Shot`, `Walked`, `Tools`, `Result`, `Finding`, `Module` | nothing |
| `colors/`, `keys/`, `layout/`, `localization/`, `motion/`, `screenreader/`, `words/` | one check each | `module` only |
| `modules` | the one list of every check, and picking one by name | the checks, `module` |
| `reading` | a walked journey read back from a run folder | `module` |
| `cli` | the `a11y-lens` command | `modules`, `module`, `reading` |

From `mobile-journey-core` a check may use `screen`, `platform` and `llm` and nothing else:
never a phone, a journey list or a run folder. That is what lets any check be lifted out
on its own. These rules are tests, not only words: `tests/test_architecture.py` reads
every import and fails when a part uses something it may not. If a change trips it, move
the code rather than loosen the rule.

## Adding a check

1. **A folder** under `src/a11y_lens/`, say `focus/`, with the logic in plain functions
   that take screens and pictures and return data (`check.py`, `review.py`). Code
   measures first; ask the model (`journey_core.llm.ask_with_retry`) only for what code
   cannot tell, and say so in the result.
2. **A `module.py`** in it that describes the check as a `Module`: its `key`, `label`,
   `who` it helps, `judge` (a `Walked`) and/or `judge_shot` (a `Shot`), `uses_model`, and
   the WCAG `rules` each kind of finding bears on. Answer with a `Result`; when there is
   nothing to judge, `not_checked(why)` rather than a guess. Use `unfinished(walked)` so
   a walk that never got to an end is not held against the app.
3. **One line** in `modules.ALL`, and the folder's name in `CHECKS` in
   `tests/test_architecture.py`.
4. **A short `README.md`** in the folder with **Takes in**, **Gives back** and
   **Depends on** rows, how to use it alone, and what it does not look at.
5. **Tests** with the stand-ins from `journey_core.testing` (`FakeLLM`, `FakeClock`,
   `el()`): no test starts a model, a phone or the network. `tests/test_modules.py`
   already hands every check the same input and checks the shape of what comes back.

When a check changes how it judges, bump its `version`, so saved results judged the old
way are judged again.

## Tests

- No test needs a phone, a model or the network.
- Name a test for the behaviour it protects: `test_a_control_with_no_name_blocks...`.
- A wrong verdict fixed comes with the small screen that showed it.

## Releasing

`mobile-journey-core` must be on PyPI before this package can be: PyPI refuses a
dependency it does not have.

One-time setup, by a maintainer:

1. On <https://pypi.org>, under *Publishing*, add a pending publisher for GitHub:
   project `mobile-a11y-lens`, owner `msr2604`, repository `mobile-a11y-lens`,
   workflow `release.yml`, environment `pypi`. No password or token is stored anywhere.
2. In the repository's *Settings → Environments*, create `pypi` with yourself as a
   required reviewer, so nothing is published without your approval.

Each release:

1. Set the version in `src/a11y_lens/__init__.py` and `CITATION.cff` (`version`,
   `date-released`), and give `CHANGELOG.md` a section for it. A test fails when they
   disagree.
2. `make check`, commit, push.
3. On GitHub, publish a release with the tag `v` plus the version (`v0.1.0`). The
   `release` workflow checks the tag, tests, builds and, once approved, publishes to PyPI.
