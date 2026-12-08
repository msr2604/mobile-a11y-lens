"""Colours: does a screen work for people who see colour and contrast differently?

Three things, each usable on its own:

- `measure(png, elements)`: the WCAG contrast of every piece of text, from the pixels (code)
- `measure_parts(png, elements)`: the same for every icon and every text field's edge,
  against WCAG's 3 to 1 for the parts of a control (code)
- `simulate(png, kind)`: the screen as red-weak, green-weak, blue-weak and no-colour
  vision see it (code)
- `review(llm, png, elements)`: both of the above, plus a model looking at the original
  next to the four views for meaning carried by colour alone, states that look alike, and
  contrast the measurement cannot reach.

Input is one screenshot (with the screen's elements when there are any), never a phone.

- `COLOURS`: all of it as a module (a11y_lens.module), for a walked journey or one
  screenshot

Depends on: journey_core.screen, journey_core.platform (the platform profiles),
journey_core.llm (the model interface) and a11y_lens.module only.
Pillow is needed for the measuring and the views; without it the model reviews the
original alone.
"""

from a11y_lens.colors.contrast import TextContrast, measure
from a11y_lens.colors.module import COLOURS
from a11y_lens.colors.parts import PartContrast, measure_parts
from a11y_lens.colors.pixels import luminance, ratio
from a11y_lens.colors.review import ColourReview, Seen, review
from a11y_lens.colors.vision import KINDS, simulate

__all__ = [
           "COLOURS",
           "KINDS",
           "ColourReview",
           "PartContrast",
           "Seen",
           "TextContrast",
           "luminance",
           "measure",
           "measure_parts",
           "ratio",
           "review",
           "simulate",
]
