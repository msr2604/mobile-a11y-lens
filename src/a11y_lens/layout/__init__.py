"""Layout: does a screen still work with the text at its largest size?

Two things, each usable on its own:

- `fit(screen)`: text or controls past the edge of the screen, texts running into each
  other, from the screen's elements (code)
- `review(llm, png, screen)`: the above, plus a model looking at the large-text
  screenshot for text cut short, clipped or overlapping, controls out of reach, and text
  that did not grow

Input is one screenshot taken with large text (with the screen's elements when there are
any), never a phone: something else sets the phone's text size and takes the picture.

- `LAYOUT`: all of it as a module (a11y_lens.module), for a walked journey or one
  screenshot

Depends on: journey_core.screen, journey_core.llm (the model interface) and a11y_lens.module only.
"""

from a11y_lens.layout.fit import Problem, fit
from a11y_lens.layout.module import LAYOUT
from a11y_lens.layout.review import LayoutReview, Seen, review

__all__ = ["LAYOUT", "LayoutReview", "Problem", "Seen", "fit", "review"]
