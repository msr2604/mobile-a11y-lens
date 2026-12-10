"""Localization: is a screen properly shown in the language it was asked for?

- `leftovers(texts)`: placeholders shown raw (code)
- `maybe_keys(texts)`: texts shaped like a string's key, for someone to look at (code)
- `same_as(texts, reference)`: texts that did not change from the app's first language (code)
- `review(llm, png, language, screen, reference)`: the above, plus a model looking at the
  screenshot for the app's own words left untranslated, mixed languages, translations cut
  off, dates and numbers written the wrong way, and screens not mirrored for languages
  written right to left
- `LOCALIZATION`: all of it as a module (a11y_lens.module), for a walked journey or one
  screenshot

Input is one screenshot of the app in a language (with the screen's elements when there
are any), never a phone: something else sets the app's language and takes the picture.

Depends on: journey_core.screen, journey_core.llm (the model interface) and a11y_lens.module only.
"""

from a11y_lens.localization.module import LOCALIZATION
from a11y_lens.localization.review import LocalizationReview, Seen, review
from a11y_lens.localization.texts import (
    leftovers,
    maybe_keys,
    maybe_placeholders,
    right_to_left,
    same_as,
)

__all__ = ["LOCALIZATION", "LocalizationReview", "Seen", "leftovers", "maybe_keys",
           "maybe_placeholders", "review", "right_to_left", "same_as"]
