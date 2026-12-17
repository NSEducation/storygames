# A world students can understand
## StoryGames visual and historical-perspective standard — proposal

**Status:** For Mark's approval. This is a design prototype only. No published game, saved progress, score, or dialogue has been changed.

The five games are The Words We Carry, The Day the Soldiers Came, The Milling Table, What the Box Remembers, and World War One. Their character adventures stay labelled prototypes until Mark approves them. MooreLand, the homepage, and the separate Growing Futures and slides projects are outside this upgrade.

### 1. The learning goal comes first

Students in Grades 7–8 should come away able to explain how people experienced the same historical situation differently, why their options were unequal, and what evidence supports an interpretation. A beautiful scene is not successful simply because it looks good or keeps students busy.

Every new visual and interactive element must do at least one useful job: establish place and time; show a material detail that matters; communicate a person's circumstances; support navigation; or help students ask a historical question. Avoid tasks that award points for suffering, collecting cultural objects, coercion, or choosing an allegedly correct identity or emotion.

### 2. The visual direction

**Target:** a richly textured, warm, naturalistic illustrated 3D diorama, with real spatial depth, readable characters, and a quiet storybook atmosphere. Aim for a strong authored art direction rather than photorealism or generic game assets. Use perspective and eye-level views when people speak, and an elevated view when students need to navigate. The story reading pages retain their carefully paced compositions; their 3D-informed illustrations can be rendered as stable scenes without an expensive real-time experience.

- **Palette:** oat paper `#EFE9DB`, ink `#1D2428`, deep water `#315867`, mist `#A9B9B8`, moss `#647652`, earth `#9B7958`, warm light `#E7D0A0`. Rust `#9A4A2C` marks an annotation, not a person's identity or morality. Every setting gets a season- and place-specific palette.
- **Lines:** avoid heavy black outlines on every edge. Use softened, darker local colours for silhouettes, restrained edges around interactive objects, and strong enough contrast to make characters distinguishable.
- **Light and shading:** one coherent soft daylight source, subtle contact shadows, atmospheric distance, and varied surface tones. Prefer inexpensive baked or procedural shading over real-time shadow maps, bloom or particle effects. Never make visibility depend on an effect.
- **Places:** use clear foreground, middle ground, and background; purposeful paths, textured land and water, vegetation appropriate to place and season, and carefully researched structures and boats. Do not add scenery simply to fill space. Keep movement and camera controls predictable.
- **People:** age-appropriate proportions, distinct silhouettes, natural skin tones and varied faces, nuanced posture and expressions. Include faces with readable eyes and mouths rather than exaggerated features. Hands should be anatomically plausible and positioned to communicate what a person is actually doing. Fabric folds, seams, fastenings, footwear and hair need period and community review. Do not use standardized “ethnic costumes,” racialized traits, or one costume for all people of a community.
- **Tone:** dignity in hardship. No gore, spectacle or playful rewards for violence, removal, hunger, racism, or loss. Stillness, distance, light and gesture can convey the seriousness of a scene without telling students how to feel.
- **Interface:** use the locally served Atkinson Hyperlegible and IM Fell English where available; readable labels and 44 px touch targets; familiar existing controls. Focus must be visible. Camera movement is optional, with reduced-motion and 2D modes retained.

### 3. The map standard

Use the same visual language as the scenes: subdued water, high-contrast land, fine coastline detail, consistent markers and clear routes. Retain the existing coordinate data, rather than inventing or tracing geography by eye. Show date, orientation, legend, and place names appropriate to the date and community, including Mi’kmaw names with appropriate spelling and context. Label modern reference names explicitly if included. Never imply a map of Mi’kma’ki is empty land or that a colonial land grant erased Indigenous sovereignty. Any boundary, territory depiction, translation or historical settlement location needs review; do not infer exact lines where evidence is unclear.

Use a regional inset when an overview would obscure an important community. Distinguish approximate routes from verified travel paths, and show origin and direction without implying an exact ship track. Every essential label must also be available as keyboard-accessible text. A route should communicate why geography matters for a person's choices.

### 4. Conversations and perspective-taking

The educational goal is understanding, not persuading a historical person to agree with the player. Conversations should feel like people talking to each other, not a quiz disguised as dialogue.

1. **Context:** establish what has happened, what this speaker knows at this moment, and what matters to them. Offer specific details connected to the visible scene.
2. **Listen:** provide an open invitation such as “What worries you most about leaving?” rather than making the player assert what someone feels.
3. **Compare:** offer a second perspective, with different relationships, power, constraints, priorities, or knowledge. Disagreement does not make all claims equally well supported or all actions equally justified.
4. **Evidence:** invite the student to point to something heard, seen or documented. Clearly distinguish sourced historical facts, documented testimony, plausible dramatization, and open questions. Never invent testimony and present it as authentic.
5. **Reflect:** ask one brief, age-appropriate question about how knowledge or circumstances shaped choices. Do not grade the student's empathy or force them to role-play suffering.
6. **Agency and safety:** allow listening, asking or leaving respectfully. Don't require disclosure of personal experiences; allow skip/return and quiet reading. Keep existing accessibility, original factual text, audio, questions and scoring intact until individual dialogue changes are expressly reviewed.

**Proposed example only (Angus, opening chapter; based on the existing story, not verbatim historical testimony):** Father sees the paid voyage as practical help. Mother questions whether payment makes forced departure fair. Angus can ask either parent what matters most to them, listen to both, then consider: “Why can two people disagree about the same paid voyage?” A useful answer identifies the difference between help with travel and having the freedom to stay. This is not a right-versus-wrong personality quiz. The decision-maker's power and the family's constrained choices should remain clear.

Arrival in Unama’ki should not automatically cast the newly arrived Gaelic family as the only people with a perspective. Mi’kmaw people must have their own lives, agency, knowledge and concerns. Invite community reviewers to confirm the representation rather than inventing a community spokesperson. Distinct historical experiences are not interchangeable.

### 5. Graphics and interaction standards for school Chromebooks

- Make a camera-independent 2D alternative available on every 3D adventure, preserving identical progression and input accessibility. Use feature detection and fail gracefully.
- Target a smooth 30 fps on representative school Chromebook hardware; measure actual play, not only a desktop simulation. Pause rendering when the scene is hidden or static. Limit canvas device-pixel ratio, geometry, draw calls, and texture size; provide simple lighting and a reduced-effects setting when appropriate.
- Ship local assets and no new third-party/CDN dependencies. Preserve existing localStorage keys and CLOUD settings. Do not re-encode or replace recordings.
- Keep keyboard and touch equivalent: no hover-only evidence. Hover, tap or focus reveal a short label; a nearby button or text list exposes the same information. Use accessible names, no colour-only state, and no flashing effects.
- Review every game independently: opening, map, adventure, touch and keyboard flows, save/restore, story links, class sharing, audio, text-size and motion controls. Check 1366 × 768 and phone layout, no console errors, and Chromium rendering performance. Update VERSION and VERSION_LABEL for every changed game page.

### 6. Samples for approval

[Open the scene and map prototype](style-preview.html). The page is standalone and changes no production code. Static scene and map previews: [3D scene](style-scene.jpg) · [map](style-map.jpg). These are low-poly proof-of-direction renders, not the final quality target. The character scene redraws Angus's opening at Kinloch from The Milling Table, with three original placeholder models posed at a shoreline. Use the camera buttons and select each person's perspective. The map redraw uses the existing story's coastline data and approximate route/locations, with a regional inset, explicit uncertainty, and accessible location details.

**Review needed:** These are visual concepts, not historical reconstruction. The three people (Angus, Father and Mother), clothing, building, boat, path, vegetation and arrangement all require period/community review before reuse. The map is an orientation map with modern geographic reference names and no territorial boundaries. Verify place names, period context, and any future territorial layers with community reviewers. The sample conversation is fictionalized and requires review.

### 7. Rollout after approval

One game per pull request, review each before merging. Start with The Milling Table story page and its character adventures as the pilot, coordinating with the open Angus adventure work rather than overwriting it. Then apply the approved standard to the remaining four games, each with its own character, landscape, objects, maps and culturally appropriate palette. No mass copy-and-paste of characters or scenery across communities. Keep before/after views, list all depicted people for community review, and state uncertain elements at the top of every pull request.

Approve the direction before any production pages are changed.
