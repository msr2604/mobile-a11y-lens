"""Keys: can a journey be done with a keyboard, without touching the screen?

- `check(steps)`: for each step, can the control that was used take focus, and does the
  step need a gesture (a long press, a sideways swipe) that a key cannot make? (code)

- `out_of_reach(screen)`: the named controls on one screen that cannot take focus (code)

Input is a journey's steps as data (each screen's elements and the control used). No model.

- `KEYS`: all of it as a module (a11y_lens.module), for a walked journey or one screen

Depends on: journey_core.screen and a11y_lens.module only.
"""

from a11y_lens.keys.check import KeysResult, Step, StepResult, check, out_of_reach
from a11y_lens.keys.module import KEYS

__all__ = ["KEYS", "KeysResult", "Step", "StepResult", "check", "out_of_reach"]
