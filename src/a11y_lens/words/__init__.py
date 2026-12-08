"""Words: are the app's own words plain enough to follow?

- `texts_of(elements)`: the distinct texts a screen shows (code)
- `review(llm, screens)`: a model judging the app's own words (not content
  written by others) for jargon, buttons that do not say what happens, errors with no way
  out, the same thing under two names, and unexplained abbreviations

Input is text: the words of one screen or of a journey's screens. No phone, no picture.

- `WORDS`: all of it as a module (a11y_lens.module), for a walked journey or one screen

Depends on: journey_core.screen, journey_core.llm (the model interface) and a11y_lens.module only.
"""

from journey_core.screen import texts_of

from a11y_lens.words.module import WORDS
from a11y_lens.words.review import Seen, WordsReview, review

__all__ = ["WORDS", "Seen", "WordsReview", "review", "texts_of"]
