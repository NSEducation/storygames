# AGENTS.md: Story Games of Mi'kma'ki and Nova Scotia

Read this whole file before doing any work in this repository.

Read the [Storygames development record](docs/development-record.md) for sitewide coverage, changes and open work. When a change affects the record, update the relevant entries with the pull request or commit, checks performed and outstanding review.

## Who this is for

- History story games for Grade 7 social studies students (ages 12 to 14) in Nova Scotia, made by teacher Mark MacFadyen.
- Published with GitHub Pages at https://nseducation.github.io/storygames/ and embedded in Google Sites by URL. Students play on school Chromebooks.
- Mark is a teacher, not a programmer. Explain every change in plain language, with no jargon.
- These games are being shared with Grade 7 social studies teachers across Nova Scotia, so quality and accuracy matter more than speed.

## What is in the repository

- `index.html` (root): the main page that links every game.
- Five story games, each one self-contained `index.html`:
  - `words-we-carry/`: The Words We Carry (Mi'kmaq)
  - `day-the-soldiers-came/`: The Day the Soldiers Came (Acadians)
  - `milling-table/`: The Milling Table (Gaels)
  - `what-the-box-remembers/`: What the Box Remembers (African Nova Scotians)
  - `world-war-one/`: World War One (Vimy Ridge, the Somme, a nurse, and the home front)
- Each story has character adventure pages in subfolders (`*-adventure/index.html`, plus `words-we-carry/adventure/` for Lizzie). There are 19. They are labelled as prototypes, not ready for play. Keep that label unless Mark says otherwise.
- `fonts/`: Atkinson Hyperlegible and IM Fell English, served locally.
- `growing-futures/` and `slides-and-cue-cards/` are separate projects. Do not touch them unless asked.
- Every page carries its own copy of the game engine. A fix or improvement to shared code has to be made in each page that has it, and the pages should stay consistent with each other.

## How the pictures are made

- Story pages draw scenes, people and maps as SVG built in JavaScript (drawing functions such as `head`, `torso`, `stand`, `sit`, `elder`, `drawRoutes`, `animateRoute`).
- Adventure pages paint their scenes on `<canvas>` and include walking, paths, hint boxes and talking characters.
- Some scenes combine an embedded painting with interactive outlines and movement in the surroundings. Keep the painting and the areas students can select aligned.
- Hover and tap labels use `data-tip` attributes. Keep every existing label, and add more for places, animals, plants and objects where they help students learn.

## Read the big files efficiently

- About a third to half of each story page is base64 sound (`data:audio/ogg;base64,...`) on very long lines. Adventure pages also have single lines over 500,000 characters.
- Never print or read those lines whole. Search with `rg` or `grep` for the code you need, and read small line ranges.

## Never break these

- Saved progress and class sharing: the `localStorage` keys and the `CLOUD` object (a Google Form and a published sheet). Do not rename keys, list names or form entry IDs.
- Accessibility controls: text size buttons, read aloud, the motion toggle, the sound toggle, and keyboard and touch play.
- Self-contained pages: no new outside libraries, CDNs or downloads.
- Story text, facts, quizzes and dialogue: do not change these during art work unless Mark asks.
- When a page changes, update its `VERSION` and `VERSION_LABEL`.

## Content standards (the most important section)

- Across all five games, every new or revised character illustration must meet or exceed [Sam and Hannah outside Fraunces Tavern](docs/review-pictures/opening-what-the-box-remembers-1-after.jpg) in What the Box Remembers, passage 1 (#180). Follow the [character illustration standard](docs/style-guide.md#character-illustration-standard).
- [Lantern Reach](docs/review-pictures/lantern-automatic.jpg) sets the minimum quality for **every environment**, including stills, paintings, 2D adventures, interiors, backgrounds, 3D quests and fallback images. Follow the [environment standard](docs/style-guide.md#environment-standard) for lighting, depth, materials, atmosphere and scale.
- Open the [full-size references](docs/art-standards.html) before starting. Apply both when a scene contains people and a setting. Compare actual game captures at phone and Chromebook sizes. Record the comparison and any shortfalls in the review notes. Keep a view open for revision if it falls short.
- Every story takes place in Mi'kma'ki, the unceded land of the Mi'kmaq.
- Hold a very high bar on bias, stereotypes and tropes. Never caricature any people.
- Draw clothing, tools, homes and boats as historically accurately as possible for the place and the year, including what people might actually have worn, not generic or stereotyped "costume" dress. If you are unsure, say so in the pull request. Do not guess silently.
- Never trivialize war. Keep it respectful, and avoid gore.
- Humour is welcome for middle schoolers where it fits a scene, but never at the expense of a culture or of anyone's suffering.
- Put animals, birds and plants only where they really belong (place, season, habitat).
- Maps should be detailed, showing the territories and towns of the time, not blank shapes.
- Sounds are real recordings that Mark uploads himself. Do not invent or swap sounds. Ask him for a recording when one is needed.
- The games are reviewed by people from the communities whose stories they tell. Any new or changed picture of people must be listed in the pull request so Mark can show it to those reviewers before it is final. Anything uncertain goes at the top of the pull request.

## How to work

- After each task, add one row to docs/time-log.md and update the running totals.
- One game per pull request, in small steps Mark can review.
- Every pull request includes:
  1. a plain-language summary,
  2. the pages that changed,
  3. anything uncertain or historically doubtful, at the top,
  4. what Mark should check, and where in the game to find it,
  5. before and after screenshots, if you can make them.
- Check that each changed page loads with no console errors, and that the opening scenes, a map and an adventure scene draw correctly, at Chromebook size (1366 × 768) and on a phone.
- Do not change pages you were not asked to change.

## Preview and publishing

- The site is plain files with no build step. To preview, run `python3 -m http.server 8000` in the repository root and open a page such as `http://localhost:8000/world-war-one/`.
- `main` is the live site. Merging into it publishes through GitHub Pages within a few minutes. Work on a branch and open a pull request. Never push straight to `main`.
- Mark wants requested Storygames changes published as part of the work unless he asks to hold them. After the checks pass, merge the pull requests for that update, verify the changed pages on the live site and share the links. Leave unrelated work alone.

## Current project: graphics upgrade (December 2026)

### Automatic artwork review across all five games

Mark has requested GPT-6.3 Astra for the following assignments. The scheduled coordinator checks the available models and delegates the work with explicit model and reasoning settings. These assignments apply equally to each game's story illustrations, adventure rooms, 3D quests and other artwork.

- **High** handles routine production, integration, animations, interaction checks and regression tests.
- **Ultra** handles difficult scenes, including complex faces, sensitive historical events, challenging lighting and 3D staging.
- **A separate Ultra reviewer** examines each batch before merge. Give the reviewer the actual game captures, relevant branches and sources. Check historical accuracy, bias and stereotypes, and have the reviewer check corrections. Follow the [review procedure](docs/graphics-review.md#review-before-publishing).
- Record the assignments actually run, sources, findings and open questions in the PR. If a requested setting is unavailable, report the limitation, leave affected changes pending and continue other available work. AI review leaves community review open.

First finish the [26 drawings identified in the gallery review](docs/graphics-review.md#gallery-check--22-december-2026), beginning with Angus 221 and Mary 520. Check the latest list to avoid repeating finished work. Replace the actual story or cover and every gallery copy together. Then return to Mark’s next classroom unit, Gaelic history. Finish **The Milling Table**, starting with Kirsty, Angus and Mary’s story illustrations, then their adventure environments and optional quests. Continue through the other games once the Gaelic work is complete. Show each new and corrected illustration directly in the chat as soon as it is ready. Embed each picture in the final reply using Markdown image syntax with its verified public HTTPS image URL. Tool previews alone can be hidden in the chat. Continue publishing checked work unless Mark asks to pause.

### Viewpoint and expression in story paintings

Use [photojournalistic framing](docs/style-guide.md#photojournalistic-framing) in all five games. In each brief, choose where an observer could stand, how close they are and what the student should notice. Give people their own lines of sight and reactions. A turned back, relaxed shoulders or hands at work can tell the story. Compare adjacent paintings along **each playable route** at phone size in both production and independent review. Check repeated close-ups, intense expressions, who gets to lead the eye and who keeps being hidden. Record the comparison and any corrections.

### Motion in story paintings

Across all five games, apply the [painting motion guide](docs/style-guide.md#motion-in-story-paintings) in every brief, implementation and independent review. Keep everyone in new and revised story illustrations still, including people in the background. Show action through pose and expression. No blinking, lip movements, breathing loops, nodding or moving limbs, clothes or tools in hand.

Animate the surroundings when they suit the story. Aim for two or three gentle details students can notice in the first seconds on a phone. Quiet scenes may stay still. Keep reduced motion, the motion switch, zoom and all interactive details working. When revisiting older paintings, replace character loops and update their tests and previews together. Keep character animation in playable adventures and 3D quests.

### Visual and technical standards

- For 3D quests across all five games, Mark wants the highest achievable realism in High mode, with a separate School Chromebook setting. Use the playable [Lantern Reach](lantern-reach/README.md) scene as the visual benchmark. Inspect the full-size opening, motion, close-ups and interaction in the actual game. Work one quest at a time when needed. Record which parts still use earlier graphics in the [development record](docs/development-record.md#graphics-in-the-209-quests).
- Goal: richer, more detailed illustrations and maps across all five games, with more things students can hover over or tap.
- Mark has requested automatic review and improvement across every story illustration, character adventure and quest, including people and interiors. Resume from [the graphics review](docs/graphics-review.md) and [inventory](docs/graphics-inventory.csv). Use the [style guide](docs/style-guide.md) for continuity. Compare actual rendered views to the harbour. Passing functional tests alone does not complete a visual review.
- Continue in reviewable batches, update the inventory and outstanding work, and use the publishing process above without routine confirmation.
