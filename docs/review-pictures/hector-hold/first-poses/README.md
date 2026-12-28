# The hold at 8 and 10

Use cast.webp and cast.js inside the same game scope as drawLochKirsty. Preload shore.girl as well as cast.webp. Draw the entire room with the existing fallback if either or the painted props and room have failed. Gate the whole call in the integrator to these two painted visits only.

Call drawHoldPerson(ctx,atlas,who,x,y,dir,f,pose,fx,t) from drawFig. Atlas is a decoded Image. Use the existing engine values without multiplying by scaleAt. Pass t as elapsed seconds since entering the hold, normally tAmb minus the value saved on entering. Set t to 0 on reset. motionOff, msgCur, at, untold, hero, HERO, shore.girl, lochKirstyFeet and ORIG are taken from inside the game. The renderer supplies contact and cast shadows, all scaling, blinking, gaze, grip, and the opened linen at 10. No need to add cakes to the prop layer.

Paths use a 320 by 190 room. Keep supports planted. Positions are sole anchors, not top left. Use a fixed spot for each bystander and avoid idle turn or wander. Draw all behind Kirsty unless she walks distinctly behind them. Keep feet away from front plank crossing.

| Actor | Anchor | Outer bounds for targeting | Action |
| --- | --- | --- | --- |
| kmother | 30,156 right sit | 9,86,40,72 | Folding a blanket on the lower bunk |
| piper only at 8 | 91,147 right sit | 71,78,42,73 | Watching and acknowledging the girl. No playing |
| annie | 248,158 left | 233,94,28,66 | Curious, then grins and lifts her hand towards the braid |
| donald at 8 | 59,164 right | 49,115,21,51 | Points up at the bunk. Keep 64,112 for the bunk |
| donald at 10 | 53,156 right | 45,105,18,53 | Watches, then pokes the cake when the joke is told |
| HERO at 8 | 158,174 right | ±12, height 68 | Looks to Annie |
| HERO at 10 | 102,165 left | ±12, height 66 | Facing Donald. Use bunk and Talk Donald approaches below |

The lower bunk at 10 carries the revealed food. Include the rectangle 63,116,22,11 with the bunk target when 10 paragraph index 1 is told. For Use bunk and Talk Donald on 10, walk Kirsty to (104,156) facing left. This is deliberately to the right of the cake so she can touch the far side. For this body to register, keep this point clear, even after an earlier save. If movement is off, use the same position. There should be free spots along y156 at x100 to 112. The illustrator will check exact contacts against the gameplay captures. Do not walk the girl on top of the food.

At 10 the trigger for leaning is the Q10 first Use line, or the 2nd paragraph being told. In this stage Donald has not yet made contact. With paragraph index 2 he extends his forearm and touches a cake, with Kirsty glancing between his gesture and the wrapped provisions. Neither is eating. TOLD is consulted for restored progress. Ensure the active 10 Use action reaches the designated location. Keep the original words, timing, saves, people and control flows.

Placement and API as of 20:54, pending renders.

## Resume after the first pose studies

Work from [the save repair](https://github.com/NSEducation/storygames/pull/331) or later on main. This folder holds reusable studies only. Do not merge this branch into the game. Make the people and the props part of the playable adventure once checked. The sheets pair with the two-tier room one folder up. The painter worked at GPT-6.3 Astra Ultra and the prop assembly and capture checks used High. There was a usage interruption before gameplay integration. These poses still need corrections, independent Ultra review, and review by people. They are historical interpretations.

Look underneath the cakes in 10. The cloth needs to lie visibly on a board or in a hand. Check what supports the seated piper in 8. Look at the faces and hands on each side of the ladder with the lantern in place. Compare the routes from 7 through 8 to 9, 10 and 11 at phone size, including the action and choices before 12. Keep the original drawing for visits still awaiting their paintings and for failed image loads. Recheck Restore and Chapters with the new positions. Keep the moving people in the adventure. Leave the people still in the book.
