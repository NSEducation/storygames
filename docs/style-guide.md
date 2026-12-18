# Illustrating the stories

[Compare all 39 scenes](https://nseducation.github.io/storygames/docs/quest-art.html) · [Storyline guide](development-record.md#storyline-links)

The book illustration establishes the place. Students notice details, read the passage and can choose to walk through the scene before making a decision. Every 3D activity is optional. Keep the same location, clothing, season and point of view when moving between the two.

## Building the view

- Use dark teal (#193731), warm paper (#fffdf8) and a restrained ochre (#c39c5d) for the frame, map marks and controls. Keep each book’s own colour accents. Use Atkinson Hyperlegible for actions and long text, IM Fell English for location headings.
- Draw with a darker shade of each local colour. Use a stronger edge on an object in reach, softer edges on the far shore and less contrast in the distance. Use a single direction for window light and place a shadow directly below objects in contact with the floor.
- Keep faces distinct with proportion, expression, hair and age. Follow each character’s existing references. Check the head, wrists, hands and feet during turns. A tool meets the hand, a seated person rests on the seat, and someone wading meets the waterline at the depth in the story.
- Show the clothing appropriate to that character at that moment. Mary at home and Mary working in a hospital need different clothes. Check uniforms, cultural details, buildings and objects with reviewers. Do not invent an emblem or use an illustration as proof of a historical detail. Leave the original painted portraits in place.
- Build the scene only when opened. Keep the geometry static while moving the character. Draw at a lower pixel count during motion, then restore detail when the camera settles. Use the same 16 by 9 view for the WebGL fallback. Respect reduced motion, provide a text view and keep the story choices accessible.

![Angus and his parents at Kinloch](plates/croft.webp)

*Kinloch, Isle of Rum. The croft, shoreline and parents give Angus three places to look. The specific layout is illustrative.*

## Navigation and discoveries

- Place walks at choices and moments that give students something to notice. Write each observation from the actual passage. A short walk has three details. A perspective quest also offers a conversation, evidence selection and a reflection. Keep all quiz questions, story choices and authored endings separate.
- Keep the path from the starting point to each numbered stop clear. Check the reverse route and the route between stops. Test direct taps, destination buttons, arrow keys, WASD, E and Escape. Use the same labels in the view, route buttons and notes. Make the touch target at least 44 CSS pixels. Never require hover to advance.
- In the 2D illustration keep the original hover and tap labels, including their pronunciation information. Keep decorative texture out of the text and preserve hotspot positions when the illustration scales.
- Use the existing coastline and river coordinates for maps. Distinguish approximate territories from routes. Keep labels clear at the map’s edges and check the coastline after zooming or panning. An illustrated map gives context. It does not establish exact boundaries.

![The Words We Carry map of Mi’kma’ki](plates/atlas.png)

*The opening atlas uses the existing geography and marks the approximate extent of Mi’kma’ki.*
