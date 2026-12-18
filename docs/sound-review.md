# Storygames sound assignments

**Illustrated edition · 18 December 2026**

The five stories use 18 of Dot’s recordings. The 19 new object walks inherit the current passage’s sound. The older prototypes remain available to people with saved bookmarks. [Recording credits](https://nseducation.github.io/storygames/audio/credits.html) · [Storyline guide](development-record.md#storyline-links)

## Start with the pilots

- **Muin, 501** in *The Day the Soldiers Came*. Switch on Sound for running water. Try Read aloud, then the original Mi’kmaw pronunciation for the eel. The water should recede. Enter the 3D scene and return without restarting the river. Choosing the perched owl can add one short call.
- **Ruth, 509** in *What the Box Remembers*. Listen for a single oak floor creak, then open the first 3D clue for a page turn. The rest of the meeting stays quiet. There is no simulated conversation, singing or church recording.

Open the character from the storyline guide. On a phone, Sound is under Menu. Choose **Walk through the scene** to explore at the current passage, then **Return to the story** to continue.

## What changed

- All 1,208 stored passages were compared with the audit. **164 passages have 165 recording triggers**, including the two triggers at Seaview. Eighteen of 20 quests have cues. The two wards stay silent. No automatic cue was added to any of the 46 passages with an empty sound list or quiet flag, or to any of the 258 endings.
- Playback uses explicit assignments. Background loops, generated ambience and artillery have been removed. Earlier mini-game controls and optional interface tones remain separate. There is no synthesized replacement for a missing recording.
- Sound is optional. The main stories remember the setting, wait for a student gesture, and keep the original progress keys. The prototypes begin muted each visit. One entry recording and one detail or requested bird call can play together. The game fetches only a requested file, fades it and releases the buffer after playback. There is no continuous loop or decoded library cache.
- A change of passage, a hidden tab or muting cancels outstanding requests and prevents a late decode from playing. Leaving the embedded quest stops its detail. Read-aloud, word audio and video can each lower the mix without another voice restoring it early. Missing or invalid audio leaves the student able to read and choose.
- No combat samples, ward sounds, simulated testimony, ceremony or culturally specific songs were added. The earlier bookmarked selector remains silent. MooreLand was excluded. The story text, branching choices and endings remain intact.

## Recording provenance

The uploaded inventory and its copy inside the Audit and Integration ZIP matched byte for byte. All five ZIPs opened and passed integrity tests. The four Web ZIPs contained **243 distinct Ogg Opus files** totalling 32,583,450 bytes. Nature and Wildlife had 135, Movement and Props 52, Settlements and Maritime 47, and Rail, Wartime and Industry 9. Paths, byte counts, SHA-256 hashes, durations and credits matched the inventory. All 243 decoded in FFmpeg and Chromium. No Source ZIP was needed.

The 18 selected Web files are byte-for-byte copies under inventory IDs. Together they occupy **2,797,479 bytes**. The largest individual recording is 439,592 bytes. The [recording credits](../audio/credits.html) give creators, title links, licences, changes and playback limits. Each main game also lists its own sources. Fifteen files are CC0 and three are CC BY 4.0.

These modern recordings illustrate physical sounds. The stream is from the French Pyrenees and the small waves were recorded in Normandy. The Bay of Fundy recording dates to 2017. The owl was recorded in California. The rowing effect used a board in a tank. A pencil, creaking floor and page are illustrative details. None establishes a historical location, material, technology or cultural practice.

## Perspective quests

Passage numbers identify scenes in the corresponding story. A clue number refers to its order on screen.

| Game | Character or route | Passage | Cue |
|---|---|---|---|
| The Day the Soldiers Came | Anne | 5 | Calm waves and wind on entry |
| The Day the Soldiers Came | Pierre | 201 | Wind in tall grass on entry |
| The Day the Soldiers Came | Muin | 501 | Running water on entry |
| The Day the Soldiers Came | Émile | 701 | Small waves on entry |
| What the Box Remembers | Sam | 34 | Turning a page on clue 1 |
| What the Box Remembers | Isaac | 201 | Turning a page on clue 1 |
| What the Box Remembers | Ruth | 509 | Oak floor creak on entry, Turning a page on clue 1 |
| The Milling Table | Kirsty | 24 | A step in snow on the first step |
| The Milling Table | Angus | 201 | Small waves on entry |
| The Milling Table | Angus | 224 | Turning a page on clue 1 |
| The Milling Table | Mary | 522 | **Quiet** |
| The Words We Carry | Chickadee | 721 | Small waves on entry |
| The Words We Carry | Lizzie | 7 | Oak floor creak on the first step |
| The Words We Carry | Frank | 922 | Wind in tall grass on entry |
| The Words We Carry | Theresa | 220 | Turning a page on entry |
| The Words We Carry | Muin | 513 | Turning a page on clue 2 |
| World War One | Vimy Ridge | 3 | Turning a page on clue 1 |
| World War One | The Somme | 205 | A step in snow on entry |
| World War One | The Nursing Sister | 313 | **Quiet** |
| World War One | The Home Front | 407 | Oak floor creak on entry |

## All main story cues

Passage numbers are local to each game. Bird calls are separate and play only on request where a matching animal is offered. Visual discoveries and badges work with Sound off.

### The Day the Soldiers Came

| Character or route | Cue | Passages |
|---|---|---|
| Anne | Wind in tall grass on entry | 57, 63 |
| Anne | Small waves on entry | 110 |
| Anne | Running water on entry | 68 |
| Anne | Hearth fire on entry | 1 |
| Anne | Oak floor creak on entry | 25 |
| Anne | Calm waves and wind on entry | 5 |
| Muin | Wind in tall grass on entry | 512 |
| Muin | Running water on entry | 501, 504 |
| Muin | Hearth fire on entry | 526 |
| Muin | A step in snow on entry | 522 |
| Pierre | Wind in tall grass on entry | 201 |
| Pierre | Calm waves and wind on entry | 204 |
| Émile | Steam hiss on entry | 713 |
| Émile | Small waves on entry | 701, 720, 722, 744, 771 |
| Émile | Sliding rope on entry | 702 |
| Émile | Running water on entry | 781, 784 |
| Émile | Hearth fire on entry | 718 |
| Émile | Pencil on paper on entry | 774 |

**Optional calls** include Black-capped chickadee, Great horned owl.

### What the Box Remembers

| Character or route | Cue | Passages |
|---|---|---|
| Isaac | Turning a page on clue 1 | 201 |
| Isaac | Small waves on entry | 205, 215, 250 |
| Isaac | Hearth fire on entry | 214 |
| Ruth | Turning a page on clue 1 | 509 |
| Ruth | Small waves on entry | 501, 504, 519 |
| Ruth | Oak floor creak on entry | 509 |
| Sam | Turning a page on clue 1 | 34 |
| Sam | Small waves on entry | 1, 2, 4, 8, 18, 40 |
| Sam | Running water on entry | 9, 14 |
| Sam | Hearth fire on entry | 6, 11 |

**Optional calls** include Black-capped chickadee, Great horned owl.

### The Milling Table

| Character or route | Cue | Passages |
|---|---|---|
| Angus | Turning a page on clue 1 | 224 |
| Angus | Wind in tall grass on entry | 203 |
| Angus | Small waves on entry | 201, 205, 206, 207, 211, 212, 214 |
| Angus | Hearth fire on entry | 202, 204, 208, 218 |
| Kirsty | Small waves on entry | 1, 7, 9, 17, 19, 50 |
| Kirsty | Rowing water on entry | 4 |
| Kirsty | Hearth fire on entry | 2, 3, 6, 21, 23, 25, 29 |
| Kirsty | A step in snow on the first step | 24 |
| Mary | Turning a page on entry | 501 |
| Mary | Steam hiss on entry | 505 |
| Mary | Small waves on entry | 502, 508, 527 |

**Optional calls** include Black-capped chickadee.

### The Words We Carry

| Character or route | Cue | Passages |
|---|---|---|
| Chickadee | Small waves on entry | 705, 706, 708, 712, 713, 715, 719, 721, 729, 734, 736, 741, 742 |
| Chickadee | Running water on entry | 703, 711, 714, 728, 731 |
| Chickadee | Hearth fire on entry | 702, 709, 718, 720, 732, 740, 743 |
| Chickadee | A step in snow on entry | 701 |
| Chickadee | Calm waves and wind on entry | 722, 724, 727 |
| Frank | Steam hiss on entry | 957 |
| Frank | Wind in tall grass on entry | 922 |
| Frank | Small waves on entry | 907, 912, 913, 958 |
| Frank | Hearth fire on entry | 920, 921 |
| Lizzie | Steam hiss on entry | 2 |
| Lizzie | Small waves on entry | 1, 9, 10, 12, 13, 16, 29 |
| Lizzie | Running water on entry | 22, 24 |
| Lizzie | Hearth fire on entry | 4, 8, 14 |
| Lizzie | Oak floor creak on the first step | 7 |
| Muin | Turning a page on clue 2 | 513 |
| Muin | Small waves on entry | 507, 508, 535 |
| Muin | Sliding rope on entry | 509 |
| Theresa | Turning a page on entry | 220 |
| Theresa | Wind in tall grass on entry | 215 |
| Theresa | Running water on entry | 201 |
| Theresa | Hearth fire on entry | 214 |

**Optional calls** include Black-capped chickadee.

### World War One

| Character or route | Cue | Passages |
|---|---|---|
| Halifax nursing sister | Turning a page on entry | 320 |
| Halifax nursing sister | Small waves on entry | 304, 306, 326, 327 |
| Halifax nursing sister | A step in snow on entry | 303 |
| Middleton farmer | Turning a page on clue 1 | 3 |
| Middleton farmer | Turning a page on entry | 4 |
| Middleton farmer | Wind in tall grass on entry | 1 |
| Middleton farmer | Small waves on entry | 14, 15, 16 |
| Middleton farmer | Hearth fire on entry | 2 |
| Springhill miner | Turning a page on entry | 204 |
| Springhill miner | Small waves on entry | 212, 213, 214 |
| Springhill miner | A step in snow on entry | 205 |
| Springhill miner | Pencil on paper on entry | 206, 207 |
| Truro mother | Steam hiss on entry | 401 |
| Truro mother | Hearth fire on entry | 402, 412, 422 |
| Truro mother | Oak floor creak on entry | 407 |
| Truro mother | Pencil on paper on entry | 403 |

**Optional calls** include Black-capped chickadee, American crow, American robin, Blue jay, American herring gull.

## Earlier prototype bookmarks

The 19 prototype pages use 24 entry cues and one letter interaction. Puzzles, scoring, save keys and original story data are retained. A mini-game opened from a prototype uses the corresponding story page and pauses the prototype’s sound.

| Game | Prototype | Passage and sound |
|---|---|---|
| The Day the Soldiers Came | Anne | 68 · Running water |
| The Day the Soldiers Came | Pierre | 360 · Hearth fire |
| The Day the Soldiers Came | Muin | 501 · Running water, 526 · Hearth fire |
| The Day the Soldiers Came | Émile | 701 · Small waves |
| What the Box Remembers | Sam | 34 · Oak floor creak |
| What the Box Remembers | Isaac | 205 · Small waves |
| What the Box Remembers | Ruth | 501 · Small waves, 509 · Oak floor creak |
| The Milling Table | Kirsty | 1 · Small waves, 3 · Hearth fire |
| The Milling Table | Angus | 201 · Small waves, 224 · Oak floor creak |
| The Milling Table | Mary | 505 · Steam hiss |
| The Words We Carry | Chickadee | 721 · Small waves |
| The Words We Carry | Lizzie | 1 · Small waves, 4 · Turning a page when handling the letter |
| The Words We Carry | Frank | 922 · Wind in tall grass |
| The Words We Carry | Theresa | 201 · Running water |
| The Words We Carry | Muin | 507 · Small waves, 509 · Sliding rope |
| World War One | Vimy Ridge | 1 · Wind in tall grass |
| World War One | The Somme | 204 · Hearth fire |
| World War One | The Nursing Sister | 304 · Small waves |
| World War One | The Home Front | 401 · Steam hiss |

## What the tests cover

The audio review and illustrated edition checks used **Chromium 156 on Linux** at 1366 × 768 with keyboard and 390 × 844 with simulated touch. The student journeys and the checks that jump directly to a passage answer different questions.

- **Pilot journeys.** The actual character openings and Ruth’s choices led to the two pilot passages. Tests exercised walking, clues, evidence, follow-up conversation, text view, 3D return, unchanged choices, mute, save, reload, Continue, Undo and restored clues. Delayed audio was released after a mute or a move to another passage.
- **Audio checks.** The tests measured the playing river with the browser’s audio analyser. Holding the read-aloud control active reduced the river by about 21 dB. This controlled the timing of speech and did not test a human listener’s ability to understand narration. The original linked Mi’kmaw eel and Nukumi recordings played to completion with the mix reduced. These links require internet access.
- **Lifecycle checks.** Saved-on activation, first-action mute, simulated tab hiding, blocked browser storage, late clue completion, corrupt audio, overlapping speech priority, 48 silent passages including both wards and six World War One sea crossings were checked. The crossings previously referenced an undefined sound layer.
- **Breadth.** All 48 browser sessions passed on the full rerun. Both input modes covered 19 character openings, five maps, five sample prototypes and 20 embedded quests. For later quests the test used a direct passage jump, then the actual quest controls. It checked all three saved clue indices and the original choices after returning. A separate script triggered all 165 scene assignments and 11 game-to-bird mappings directly to verify the requested files decoded and started.
- **Standalone checks.** All 66 sessions passed on the full rerun. Both input modes covered 19 openings and 14 additional chapter links, including a quiet chapter. Spot checks also exercised Frank 922, the Somme 204, Lizzie’s letter, delayed loads and the return from Muin’s aboiteau mini-game.
- **Scope of verification.** The audit compared story and quest tables, teacher links, ending flags, original pronunciation data, prototype story tables and save keys with `main` at `9ed0d5d`. An initial parallel run exceeded screenshot and page-opening timeouts. The complete repeat runs used longer waits and less overlap. The tests did not play all possible branches or endings to completion. No class account or production save was used.

### Still to check in a classroom

Listen on a physical school Chromebook with built-in speakers and headphones. Try the two pilots on the school network, with the usual read-aloud voice and the linked Mi’kmaw audio. Check clarity, comfort, the short creak and page cue, muted play, touch, and switching while a clip loads. The browser checks cannot establish the right listening level, real network filtering or cultural suitability.

## Repeating the checks

The [earlier Actions run](https://github.com/NSEducation/storygames/actions/runs/50329496081) passed seven jobs on the pilot branch after the map and preview test fixes. This release was checked locally. It does not install the private review workflow.

Run the scripts from the checkout with Python, Playwright and Chromium. Set `CHROME_PATH` to the browser executable. These scripts do not deploy the site.

```sh
python review-tests/audit.py --base 9ed0d5d
python review-tests/pilot_test.py
python review-tests/priority.py
python review-tests/lifecycle_test.py
python review-tests/scene_test.py
python review-tests/matrix_test.py
python review-tests/standalone_test.py
python review-tests/walk_test.py . walk-results
python review-tests/walk_access.py
```

For source verification, add `--inventory PATH_TO_CSV --web DIRECTORY_CONTAINING_THE_FOUR_EXTRACTED_PACKS` to the audit command. For a local listening session, serve the checkout over HTTP, open the story and turn on Sound before entering the scene.
