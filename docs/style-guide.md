# Illustrating the stories

[Compare character illustrations](character-art.html#market) · [Explore all 209 scenes](https://nseducation.github.io/storygames/docs/quest-art.html) · [Storyline guide](development-record.md#storyline-links)

The book illustration establishes the place. Students notice details, read the passage and can choose to walk through the scene before making a decision. Every 3D activity is optional. Keep the same location, clothing, season and point of view when moving between the two.

## Building the view

- Use dark teal (#193731), warm paper (#fffdf8) and a restrained ochre (#c39c5d) for the frame, map marks and controls. Keep each book’s own colour accents. Use Atkinson Hyperlegible for actions and long text, IM Fell English for location headings.
- Draw with a darker shade of each local colour. Use a stronger edge on an object in reach, softer edges on the far shore and less contrast in the distance. Use a single direction for window light and place a shadow directly below objects in contact with the floor.
- Keep faces distinct with proportion, expression, hair and age. Follow each character’s existing references. Check the head, wrists, hands and feet during turns. A tool meets the hand, a seated person rests on the seat, and someone wading meets the waterline at the depth in the story.
- Show the clothing appropriate to that character at that moment. Mary at home and Mary working in a hospital need different clothes. Check uniforms, cultural details, buildings and objects with reviewers. Do not invent an emblem or use an illustration as proof of a historical detail. Leave the original painted portraits in place.
- Build the scene only when opened. Keep the geometry static while moving the character. Draw at a lower pixel count during motion, then restore detail when the camera settles. Use the same 16 by 9 view for the WebGL fallback. Respect reduced motion, provide a text view and keep the story choices accessible.

![Angus and his parents at Kinloch](plates/croft.webp)

*Kinloch, Isle of Rum. The croft, shoreline and parents give Angus three places to look. The specific layout is illustrative.*

## Character studies

Use the [cast comparisons](cast-review.md) to match a person’s build in the story, the adventure and the 3D walk. Vary stature, shoulder width, torso, hips and depth. Keep a character recognizable when they turn, change clothes or sit. Check the hand against the handle or line, the seat against the chair and the feet against the ground.

Use the passage to decide when to draw a change in someone’s appearance. A period of hunger can affect people of different builds. Keep the effects specific to the people, time and branch described. Never assign a body type by culture, occupation or income. Show the surrounding conditions through objects, portions and actions where the story supports them.

Keep a speaker’s hairline, age, skin tone and clothing consistent between the walk and the conversation. Frame children and adults according to their height. Leave enough room for headwear and keep light on the eyes. Test the darkest scene in the [river interview](character-art.html#river). Check for objects blocking the speaker when switching from a walk to a conversation. Compare the shoulders and sleeves in both standing and seated poses.

Keep the 19 original opening compositions and the hand-drawn milling table separate from the regular figure revisions. Review new character illustrations with community readers and record the affected passages. When rebuilding a 3D character, update the still pictures with [the scene renderer](../review-tests/render_art.py), then check the walking view, text view and gallery together.

When replacing a drawing or model, carry its proportions forward. In each story page, `castFit8` gives the ratios used by the illustrations. For an adventure, `figureCuts` also gives front-to-back depth. In the 3D scenes, `playerFits` applies to the character’s original setting across later walks. Review changes at each age and on each route, especially after a change of clothes.

## Walking camera and field book

Use [Angus at Kinloch](quest-art.html#croft) as the reference for the walking view. Keep the person the student controls recognizable at both camera distances. A small gold pointer identifies the player. Hold a clear line of sight to all three subjects in the opening view and leave enough space for a 44 pixel touch target. Place each number over the person or object it identifies. Put the walking stop on accessible ground nearby.

Use light and shadow to show the time of day and the contact between people, objects and the ground. Keep figures recognizable in dark scenes. A night river can stay dark and a person alone on a dyke can stay alone. Check the story before adding people, buildings, objects or spoken claims. Treat the arrangement of an interior as an illustration. Share depictions of people with community readers.

A task gives the student a reason to move. Ground each action and its response in the passage. Let the student record something at one stop and apply it at a second. A sketch, observation or reminder in the field book belongs to this activity only. Keep all three stops available in any order, make the hint progressively more specific, and allow a student to leave before finishing. Verify the same task through text view and with local storage blocked.

## Navigation and discoveries

- Place walks at choices and moments that give students something to notice. Write each observation from the actual passage. A short walk has three details. A perspective quest also offers a conversation, evidence selection and a reflection. Keep all quiz questions, story choices and authored endings separate.
- Keep the path from the starting point to each numbered stop clear. Check the reverse route and the route between stops. Test direct taps, destination buttons, arrow keys, WASD, E and Escape. Use the same labels in the view, route buttons and notes. Make the touch target at least 44 CSS pixels. Never require hover to advance.
- In the 2D illustration keep the original hover and tap labels, including their pronunciation information. Keep decorative texture out of the text and preserve hotspot positions when the illustration scales.
- Use the existing coastline and river coordinates for maps. Distinguish approximate territories from routes. Keep labels clear at the map’s edges and check the coastline after zooming or panning. An illustrated map gives context. It does not establish exact boundaries.

![The Words We Carry map of Mi’kma’ki](plates/atlas.png)

*The opening atlas uses the existing geography and marks the approximate extent of Mi’kma’ki.*
