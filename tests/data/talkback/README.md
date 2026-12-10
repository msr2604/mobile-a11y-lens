# TalkBack recordings

20 screens of the Wikipedia Android app (`org.wikipedia`), recorded on an API 37 emulator,
signed out, with a generic reading history. `tests/test_talkback.py` holds the simulated
screen reader to them. There are 40 files, two for each screen:

- `NAME.json`: the screen's elements as `journey_core.screen.screen_to_dict` saves them
  (read from the tree dump with TalkBack off).
- `NAME.talkback.txt`: what TalkBack 17 said at each stop, in order, stepping with swipes
  from the first item to the last (`left top right bottom<TAB>speech`, `-` when its focus
  box was not seen).

## Where the text comes from

- The app's own words (buttons, menus, settings) are from the
  [Wikipedia Android app](https://github.com/wikimedia/apps-android-wikipedia),
  © Wikimedia Foundation, under the Apache License 2.0.
- Article titles, extracts and descriptions are from [Wikipedia](https://www.wikipedia.org/),
  by Wikipedia's contributors, under the Creative Commons Attribution-ShareAlike 4.0
  licence ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)).

The words are as the app showed them. What was changed: each screen's tree was converted
to the JSON format above, and TalkBack's speech was written down as text.

These files keep their own licences. They are not relicensed under this project's
licence, and they are not part of the installed package.

They are here only as test data. mobile-a11y-lens is not affiliated with or endorsed by
the Wikimedia Foundation; "Wikipedia" is its trademark.
