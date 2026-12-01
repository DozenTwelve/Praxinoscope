# Accessibility

Praxinoscope has two surfaces: the `prax.py` command line, which an agent mostly runs for you, and the local review page that `prax.py serve` opens in your browser.

## What we know

- The command line prints plain text, with no colour codes or animations, so screen readers and logs read it as is.
- The review page is plain HTML. Pictures are buttons, and keep, reject and accept are buttons with text labels; a reject reason is typed into a text field. It has keyboard shortcuts: arrow keys move between pictures, `y` keeps, `n` jumps to the reason field and Enter rejects, Escape closes the panel.
- The work itself is visual: the gates ask a person to look at pictures and choose. A person who cannot see the pictures can still run the commands and read each picture's prompt (`out/<id>.json`), but cannot judge the art without help.

## What we have not tested

- The review page with a screen reader, with keyboard only from start to finish, or at high zoom.
- Colour contrast of the page against WCAG.
- Alt text: pictures on the review page carry their ids as alt text, not a description.

## Reporting a barrier

Open an issue with the Bug form and say what you were doing, what you use (screen reader, magnifier, keyboard only, ...) and where you got stuck. Barriers are treated as bugs.
