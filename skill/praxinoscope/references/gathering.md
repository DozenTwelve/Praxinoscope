# Gathering references

When the person names a game, an artist or a look ("like X's portraits") instead of handing over pictures, find the references yourself:

1. Search the web for the look; prefer sources that serve image files directly (a game wiki's file pages and API, museum and public-domain collections, press kits). Wikimedia Commons serves thumbnails only at standard widths (e.g. 1280px).
2. `prax.py ref PROJECT URL NAME --note "what it is"` downloads one picture into `refs/NAME.png` and records the source in `refs/sources.tsv`. It is an honest client: when a site refuses (403, hotlink protection), take no for an answer and use another source, or ask the person for pictures. Never disguise the client to get past a refusal.
3. Pictures that are grids (a contact sheet, a screenshot of a card grid): `prax.py cut PROJECT IMAGE --grid 6x4 --box x0,y0,x1,y1 --inset 0.03` cuts them into single references. Crop away interface, labels and numbers; text in a reference leaks into the drawings.
4. `sheet` the references and let the person confirm which ones are the look (gate 2).
5. `prax.py describe PROJECT refs/a.png refs/b.png … --ask "Write a style guide …"` has Codex write the style description (it draws nothing; without Codex, look at them and write it yourself); cut it down into `## style`.

References are for learning a hand, not for copying: new subjects, names and world, nothing lifted from the source's characters or interface. Use them as style references (no `keep`).

Then reverse a style pack from them: [flows.md](flows.md).
