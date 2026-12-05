# breadcrumbs-spacegraph

Every viewer of breadcrumbs: the explorer page and its read-only server, the terminal viewers for Kitty and Ghostty, and the commands `serve`, `open`, `term` and `spacegraph`. The command `viz` (open the explorer where the user is) is in breadcrumbs-common: it asks this layer for the ports `explorer`, `term` and `term_argv`.

- Needs: breadcrumbs-common. A viewer for a window needs Kitty or Ghostty, or a browser.
- It imports no harness. A harness gives it data through the ports of breadcrumbs-common.
- The explorer opens in Calendar on a fresh visit, with the current week (or the most recent active week if this week is empty). The date button and arrows set the same window for all layouts, Context, Size, and Measures; the selected window is kept in the URL. In Calendar, Linear switches between one horizontal timeline and stacked local-day rows without changing the window. Long windows omit idle days in stacked mode.
- Test: `PYTHONPATH=../breadcrumbs-common:. python -m unittest discover -s tests`.

MIT licence. Part of breadcrumbs-agency.
