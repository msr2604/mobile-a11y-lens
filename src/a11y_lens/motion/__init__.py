"""Motion and time: does a screen move by itself, or show messages that vanish?

- `watch(look, ...)`: look at a screen repeatedly for a few seconds without touching it,
  and report content that keeps moving with no way to pause it, and messages that came and
  went by themselves (code, no model)

Input is a way to look at the screen (a function returning its elements) and a clock, so
it runs on any phone or on recorded screens.

- `MOTION`: all of it as a module (a11y_lens.module), with the probe a walk runs

Depends on: journey_core.screen and a11y_lens.module only.
"""

from a11y_lens.motion.module import MOTION
from a11y_lens.motion.watch import Finding, Motion, watch

__all__ = ["MOTION", "Finding", "Motion", "watch"]
