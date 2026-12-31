# desk-board

A small weather and to-do board for an e-ink screen. `build.py` draws it, and a GitHub Action republishes it about every half hour.

Tap the board to see a picture from `photos/`, and tap again to come back. Tap **Sleep** to turn it black for the night, then tap anywhere to wake it.

## The lists

Edit `board.json` to change them.

- `updated`: when the lists were last checked, with the UTC offset.
- `todo`: in the order shown. About three fit. Each has `text`, and can have:
  - `due`: the day to do it.
  - `hard`: `true` only for a real deadline. Only these ever say "Overdue".
  - `until`: the last day it makes sense. It disappears after that.
- `events`: `text` and `at`, in local time. Past ones disappear, and the next two show.

This page is public, so keep the wording vague: no names, companies, places or contact details. Keep each `text` under about 22 characters.

To check a change: `pip install pillow tzdata`, then `python3 build.py --sample`, and look at `site/board.png` (it is drawn sideways).
