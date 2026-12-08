
## This package is the family's small set, never a store of each app's look

Every color, icon, font, size and spacing an app draws with comes from
what is here, chosen from a deliberately short list so the apps read as one
family. An app that needs something this package lacks takes the nearest thing
it has; bringing an app's look here replaces the app's own values with these,
and never copies them in to keep them as they were, under names of their own or
any other way. A new value is added only as a step every app may use, and the
palette's tests cap how many grays and hues it holds, so a new one is a
deliberate change to the cap rather than a slip. Each app's suite runs
`shared_ui.look_guard` over its own source, so a color or a typed symbol it
spells itself turns that suite red.

## Test fixtures must be fabricated, never copied from the real library

Every fixture value that stands in for library data — a video title, a filename,
a performer or studio name, prompt text — must be **invented**. Never paste a
real one out of the media library to make a test feel realistic.

This is not a style note. It is the single thing that has actually leaked private
data into these repos: an agent writing a test reached for a real filename or
performer name because it was handy, and it rode into a public commit. Nothing in
the app's *design* pulls library text into source — the library lives outside
every repo, read at runtime through the git-ignored overlays — so this habit is
the only remaining path for a real name to get committed, and the only thing
stopping it is you following this rule.

Do not lean on the sanitize guard to catch it. `app_support.sanitize` fails
the suite when a **known** blocked term appears in the tracked tree, but a brand-
new performer name it has never seen passes every check and lands. The guard is a
backstop for names already known; it cannot see the next one.

So fabricate fully. Use `Jane Doe`, `Example Studio`, `video one`, the
`alpha`/`beta`/`gamma` action placeholders the family's committed overlay examples
use. The near miss that still counts: taking a real filename and
changing a character or two — it is still that clip, still that performer. Make
it up from scratch, don't lightly edit a real one.

## No pane's contents touch its edges — every pane takes the standard inner margin

Every pane an app builds with this package gets the family's standard inner
margin, and that margin comes from the one shared constant,
`shared_ui.spacing.MARGIN_STANDARD` — never a number typed in at the call site,
which drifts from every other pane the first time either changes. Content flush
against a splitter handle or a window edge reads as cut off. A splitter adds no
margin of its own, so a scroll area or a panel handed straight to one lands hard
against the handle although no line of code ever set a margin of zero: apply the
margin wherever the app makes its panes, in every app that draws panes with this
package.

## The loading screen answers the click — every wait before an app is up is a step on it

The loading screen exists so that a click on a launcher is answered at once with
what is happening and how far along it is. So it comes up the moment the
launcher is clicked, and everything the launch waits on before the app is usable
is a step on it with the bar moving: an update the launcher waits out, a hosted
app's boot, a check before the first window. A wait with nothing on screen reads
as a click that did nothing, and gets clicked again. The near miss that still
counts: a note or message box of the launcher's own for the wait, which says
apart from the loading screen what the loading screen is for. And only a click
gets one: an app the machine starts by itself -- at sign-in, from another app,
again to take an update -- shows none, which is why an app opens its own with
`Loading.at_the_click`, and why a launcher something other than his click runs
carries no `loading-screen`.

## A window is an error or a warning, and the kind decides its buttons

Every app opens these windows through `shared_ui.alert`, as one of two kinds:

- **`show_error`** for an error in the program -- something failed, usually with
  a reason, a path or a log -- the kind of window a person takes to a Claude
  session. It offers Copy error message, and Work on this where the app passes one.
- **`show_warning`** for a window that is part of the app's normal use -- a
  reminder, a "do this first" -- whose words never change and which says
  plainly what to do. It offers neither button.
- **`warn_offering`** for such a window that also offers one thing to do about
  it, on a button left of Dismiss: the "already running" window's End other and
  retry (`shared_ui.second_copy`).

An error whose message asks the user to do something only he can do (power the
headset on, sign in to Topaz, start the right launcher) passes no Work on this: a
Claude session opened from it has nothing to work on. That is his ruling on
Evolver's windows (2026-11-18); the change that gave every app's errors the
button missed it on three windows in Fun Time VR and Origenerator (2026-12-02).
So an app that passes Work on this reads every window it covers first.

The kind also decides the icon: an error shows the red X and a warning the
yellow triangle, and neither takes a `level` from an app. The kind is the
code's to choose by that test: never ask the user which kind a window is, and
never call `show_alert` from an app.

## Its words

- **`glossary.json` lists the things this library draws and their words, and `tests/test_glossary.py` holds the code to it.** A noun for a drawn thing is a row there before it is a word in the code; a rename moves the old word from the row's `code_today` to its `retired`.

## Landing — GitHub merge queue, not local ff-merge

This repo is public at `github.com/haglio/shared_ui` with a merge-queue ruleset on
`main`, so the global "ff-merge into the primary checkout under
`.git/agent-merge.lock`" flow does NOT apply here:

- **Land through a pull request.** From your worktree: commit, `git fetch origin
  && git rebase origin/main`, `git push -u origin <branch>`, then
  `gh pr create --fill`. Auto-merge arms itself; the queue rebases your PR onto
  `main`, runs the required check, and merges it when green. Don't ff-merge into
  the primary checkout, don't push `main` directly, and never force-push `main`.
- **The `.git/agent-merge.lock` is retired here** — the GitHub queue serializes.
- **The production updater moves the primary checkout; never pull it yourself.**
  `main` advances only on origin (via the queue), and app_support's production
  updater brings the primary checkout up to it within a few minutes, so
  worktrees update with `git rebase origin/main` and the primary is never
  pulled, reset or merged into by hand.
- **A red required check** (`.github/workflows/merge-gate.yml`) can't land.
- **app_support is pinned only in the dev extra, for this repo's own suite**:
  every app pins it itself, and a pin where installing this asks for one held
  every app to this repo's copy until this repo released again.
- **A landing that changes code an app installs tags a version**
  (`app_support.releases`), **and once an hour each app is offered a pull request
  taking it** (`app_support.newest_pins`), which ships by itself once that app's
  checks pass; an `Urgent: <what broke>` trailer on a landed commit has it
  offered at once.
- **A change that takes out a module or a name another repo's main or open pull
  request still uses is refused at the gate** (`app_support.taken_out`): keep it
  until that work has moved off it, then take it out.

Everything else in the global CLAUDE.md — work in a worktree, green tests before
you push, clean handoff — still applies.
