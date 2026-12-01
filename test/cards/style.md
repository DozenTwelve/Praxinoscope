# Style pack: Exact Change (card game)

Version 5, 2026-12-01. Reversed from the person's references (`refs/user-skills-*`, `refs/user-portraits-*`, cut from two pictures they supplied; Codex's description in `describe.txt`). Same hand: every card a different subject, one painter. The person asked for it to be **as abstract as possible**, so the pack pushes past the references.

Setting (original satire): an unnamed grey European city. A self-appointed avenger pays strangers' bus fares and lectures them, monologues to camera, and becomes a streaming hit. A tired international police chief hunts him; a TV station, a producer, an algorithm and a sleepless audience feed on him. The satire is aimed at the vigilante fantasy and the machine that sells it. No real people.

Changes: v1 → v2: the two pilot portraits came out as realistic academic oil portraits, far less abstract than the references and the brief (agent's own check before the pilot gate); the char kind now says what to break.

v2 → v3: the kinds never said the format in words (2:3 was only in spec, which the model does not read): 6 of 30 came out landscape or square, the rest about 3:4. Each kind now says portrait 3:4; bake crops every card to 5:7.

v3 → v4: the person was not satisfied with the portraits (still realistic underneath) and chose "one hue, light and dark": characters now speak the ability cards' language, one governing hue per character from the suit they belong to.

v4 → v5: the person: one hue is for the ability cards only (four suits, four attributes); the references' portraits use bolder, clashing colour. The reversed description had made the portrait palette muted (sallow ochre, grey olive), which is why the portraits felt flat. Characters are now clashing saturated colour planes, abstraction kept.

Seen at: card art about 240 px wide in a hand, 480 px when inspected; dark table.

## style

Opaque oil-and-gouache painting: broad loaded strokes, thin dirty scumbles, dry-brush drag, palette-knife scrapes; marks stay visible and the surface looks rubbed, scraped and painted over many times. Forms are built from blunt interlocking planes of uneven colour, never smooth modelling. Only one or two places are sharp (an eye, a crease, fingertips); every other edge dissolves into darkness or into raw brushwork, and the edges of the picture are left unfinished, as underpainting and stray strokes. Push it toward abstraction: proportions stretched, depth compressed, a face or object half broken into flat shards of colour, readable only from its silhouette and one sharp detail. Light is selective and chalky, hitting a forehead, a cheekbone, a hand; broad shadow masses swallow the rest. Tight, asymmetric, tilted composition, the main form large and cropped by the frame. Never: polished gradients, clean vector lines, glossy rendering, tidy symmetry, detail spread evenly, photographic realism, any text, letters, numbers, logos or frames.

## kind: char

spec: {"ar": "3:4"}
bake: {"ar": "5:7", "w": 480}
Portrait format 3:4, taller than wide. A character card painting: one person, head and shoulders, large and cropped by the frame. Bold, clashing, saturated colour: the face built from flat planes of colours that fight each other (vermilion against cobalt, acid green next to hot orange, magenta shadows, cyan light), set against a loud flat field of one strong colour (cobalt blue, cadmium red, mustard yellow, deep violet) chosen to clash with the face, broken by drips, scrapes and bare gaps. Black only in the deepest shadows. The features are a few hard planes and one sharp eye, not a realistic portrait; the head may be stretched or skewed.

## kind: ability

spec: {"ar": "3:4"}
bake: {"ar": "5:7", "w": 480}
Portrait format 3:4, taller than wide. An ability card painting: one isolated symbolic gesture, body part or object, almost abstract, emerging from near-black. The whole picture is in ONE governing hue plus near-black, with muddy shadows of that hue, chalky tints and a few near-white accents; the black cuts into the coloured mass as active negative space. No face unless the subject says so.

## kind: event

spec: {"ar": "3:4"}
bake: {"ar": "5:7", "w": 480}
Portrait format 3:4, taller than wide. An event or item card painting: a place, an object or a moment, no portrait. Dim, compressed depth, the subject large and cropped, two or three muddy colours with one sharp accent of light.
