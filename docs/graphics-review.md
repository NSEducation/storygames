# Story Games artwork review

[Lantern Reach](https://nseducation.github.io/storygames/lantern-reach/) sets the visual standard. Look at the way the lantern lights the wood, the changing reflections, the view across the water and the scale of nearby objects. Judge characters just as closely, including their proportions, expressions, hands, clothing, movement and shadows.

## Current work

**December 19, 2026** · [West Pubnico changes in #118](https://github.com/NSEducation/storygames/pull/118) · [Download the review list](https://nseducation.github.io/storygames/docs/graphics-inventory.csv)

[Start in the dory](https://nseducation.github.io/storygames/quest-preview/?graphics=high#day-the-soldiers-came/701) · [Walk into the shed](https://nseducation.github.io/storygames/quest-preview/?graphics=high&view=shed#day-the-soldiers-came/701) · [Ask Émile a question](https://nseducation.github.io/storygames/quest-preview/?graphics=high&view=talk#day-the-soldiers-came/701) · [Try the School setting](https://nseducation.github.io/storygames/quest-preview/?graphics=school&view=shed#day-the-soldiers-came/701)

| Phone view | Previous | Updated |
|---|---|---|
| Talking with Émile | [Earlier face](review-pictures/pubnico/emile-before.jpg) | [New interview](review-pictures/pubnico/emile-after.jpg) |
| Papa | [Earlier](review-pictures/pubnico/papa-before.jpg) | [New portrait](review-pictures/pubnico/papa-after.jpg) |
| Walking | [Earlier](review-pictures/pubnico/walk-before.jpg) | [Wharf and dory](review-pictures/pubnico/walk-after.jpg) |
| Waterside shed | [Earlier](review-pictures/pubnico/inside-before.jpg) | [Working wharf through the doors](review-pictures/pubnico/inside-after.jpg) |
| Fisher | [Earlier](review-pictures/pubnico/fisher-before.jpg) | [New portrait](review-pictures/pubnico/fisher-after.jpg) |

[Earlier opening picture](review-pictures/pubnico/story-1366-before.png) · [Émile hauling the trap with Papa](review-pictures/pubnico/story-1366-after.png)

The new portraits are illustrated stills. In motion, the people in the boat and shed are separate 3D models. They need another pass, especially up close. No complete quest has received a final visual sign-off. The other 208 quests still await their individual rebuilds.

## Coverage

The [CSV](graphics-inventory.csv) starts with 22,640 checks. Shared drawings appear for each use, including previews, alternate sizes and classroom materials. Some rows are checks on actions or camera positions. A single conversation or walk may expose additional angles and poses. Add those as they are discovered.

| Game | Story passages | Adventure rooms | Quests | Checks across all views |
|---|---:|---:|---:|---:|
| The Words We Carry | 292 | 117 | 55 | 5,808 |
| The Day the Soldiers Came | 454 | 173 | 44 | 6,177 |
| The Milling Table | 117 | 58 | 33 | 3,143 |
| What the Box Remembers | 145 | 45 | 33 | 3,031 |
| World War One | 200 | 91 | 44 | 4,457 |
| Home and Lantern Reach | — | — | — | 24 |
| **Total** | **1,208** | **484** | **209** | **22,640** |

The first comparison sheets show [all 19 story openings](review-pictures/story-first.jpg) and [all 19 adventure openings](review-pictures/adv-first.jpg) before this work. The adventure scenes generally use small sprites and sparse backgrounds. Angus has a separate 3D view. In the stories, compare the shoulders and hands in the First World War openings with the more natural figures in the first Acadian scenes. Three project icons are missing across the project and teacher pages. The Word Wall, Trench Model and Poppy Wreath are flagged in the list.

## Where to resume

1. Revisit the playable Émile in the shed and on the water. Check him from behind, walking, turning and talking. Follow the same person into later scenes, including the change into uniform. Revisit his separate portrait and the dory artwork in passages 702, 771 and 800.
2. Follow the storyline through the next unresolved stills, adventure rooms, quest views and alternate branches. Check repeated subjects wherever they appear. Tackle known missing images in their respective games. Keep a separate list of anything blocked and continue on another available scene.
3. Continue through all 19 paths. Include alternate endings, maps, objects, indoor views, neighbours, close-ups, replies, labels, thumbnails, gallery and fallback pictures. Keep prototype labels and preserve historical and community review notes.

## How to continue automatically

- Check the live result from the preceding change first. Read the latest main branch, outstanding PRs, [development record](development-record.md) and last progress notes. Work through related shots in one game at a time.
- Use the CSV key and area to identify a view. Story links open the character. The key gives the passage to reach. Adventure links open a chapter where supported. Quest keys begin with the originating page. Revisit all relevant states even when they share a picture.
- Compare full-size before and after captures at 390 × 844 and 1366 × 768. Exercise movement, both graphic settings, labels, keyboard, touch, reduced motion, interviews and text fallback. Compare the actual camera in motion with the harbour. Inspect the result visually even when all automated checks pass.
- Record evidence in the last three columns of the CSV. Use **open** for unchecked, **needs-work** for a visible shortfall, **updated** for a changed view awaiting review, **verified** for a published view that passes the visual comparison and **blocked** with a reason. Record the numeric PR and the check or remaining issue. Never mark a whole scene verified from its opening alone.
- Run `python3 review-tests/graphics_inventory.py` for totals and consistency. After changing what the games display, refresh the appropriate snapshot using `python3 review-tests/story_art.py --refresh` or `python3 review-tests/adventure_art.py --refresh` with Chromium and Python Playwright. Quest data is read directly. Inspect changes and run `python3 review-tests/graphics_inventory.py --write`. This preserves previous decisions, rejects duplicate targets and flags retired or changed reviewed keys for reconciliation.
- Publish tested changes by PR and verify the live pages. Update this note, the development record and time log. Record automated work separately from hands-on minutes. Continue without routine confirmation. Keep unfinished work visible until the whole list has been checked.
