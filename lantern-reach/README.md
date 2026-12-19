# Lantern Reach

[Play the short scene](https://nseducation.github.io/storygames/lantern-reach/) · [Watch ten seconds from the game](https://nseducation.github.io/storygames/lantern-reach/crossing.mp4)

Hold **W**, **↑** or **Hold to row**. The dory starts on a course toward the schooner. Steer freely with **A** and **D**, or tap the compass to follow the ship again. Drag to look around. Tap the schooner or light station for a closer look. Tap the lantern or press **F** when the ship is within 45 metres.

## School Chromebook mode

[Open the classroom link](https://nseducation.github.io/storygames/lantern-reach/?graphics=school). This link starts in School Chromebook mode on any device. The normal game link also starts in this mode on ChromeOS unless the player has selected a different graphics setting. You can change the setting mid-crossing under **Menu → Graphics**. The browser remembers manual choices on that device if it permits local storage.

The menu, lettering and buttons stay sharp as the game adjusts the 3D detail. The dory still rises and falls with the waves. You can steer, watch the gulls, use the spyglass and signal the ship. The water reflects the sky and samples the ship and coast already visible in the frame. Reflections near the edges can fade as their source leaves the view. The boat and rigging keep their shading, with fewer tiny fittings and simpler shadows.

[Compare the original opening](../docs/review-pictures/lantern-automatic.jpg) with [the School Chromebook opening](../docs/review-pictures/lantern-school.jpg). Both show the same instant at a 1366 × 768 window size.

### Performance check

Chromium's software renderer produced these results in one six-frame comparison covering the opening, rowing and spyglass views. The measurements include a synchronizing pixel read. Each mode stayed at its initial resolution for this test.

| Graphics setting | Initial 3D resolution | Average triangles per frame | Median draw time |
| --- | ---: | ---: | ---: |
| Automatic | 1366 × 768 | 402,763 | 1,103 ms |
| Faster | 888 × 499 | 211,183 | 318 ms |
| School Chromebook | 910 × 512 | 63,952 | 216 ms |

A physical Chromebook can produce very different results. During play the school mode aims for 30 frames per second, reduces detail if rendering falls behind and restores it gradually. If WebGL 2 is disabled, the [short clip](crossing.mp4) is available.

To repeat the same comparison with the local server running, use `python3 review-tests/lantern_performance.py`. Set `PICTURES` to a folder to save the results and matched pictures.

## The prompts behind the scene

The creators published starting prompts and accounts of how they refined their games. These excerpts were the starting points for the original scene above.

- Thomas Ricouard’s [Afterlight](https://developers.openai.com/showcase/afterlight) asks, “Work out what you can bake ahead of time and what needs to react as I move.” His [build diary](https://developers.openai.com/blog/building-afterlight-with-astra) explains which lighting effects were calculated in advance. Here, a ray tracer measures how much of the sky each surface can see. The moving shadows, highlights and reflections are calculated while you play.
- In [Sunwake](https://developers.openai.com/showcase/sunwake), Ricouard asked for “sunlight reflected on the water, sparkling blue spray, and droplets on the camera.” Lantern Reach takes the sunset reflections and the link between waves, wake and hull motion into a sheltered harbour.
- Eric Provencher and Katia Gil Guzman’s [Tidegarden](https://developers.openai.com/showcase/tidegarden) describes a shore where waves drive the wash. Here the water height, distance to the rocks and fine surface texture control the foam.

### Adapted prompt for this build

> Make a short, first-person browser game in an imagined harbour on the coast of Nova Scotia in 1908. Open in a wooden dory at sunset. Place the light station on the right and a working schooner under sail to the left. Frame the setting sun between them. Let the player row, steer, turn around, lift a spyglass, raise a lantern and watch for the reply. Make each of those choices visible in the world.
>
> Model the hull, oars, seams in the sails, rigging, rope, brass compass and glass lantern at real scale. Use the same waves for the sea surface and the dory’s pitch and roll. Let the sunset move across the ripples as the viewer turns. Check the reflections from water level, then inspect the station and the sails at magnification. Use real recordings, keyboard and touch controls, a steady camera option and a fallback for devices without 3D acceleration.

## Historical and artistic choices

This is a fictional cove in Mi’kma’ki, the unceded territory of the Mi’kmaq. The light exchange is an invented game mechanic. The boats, equipment and buildings are interpretations. The dory is viewed looking ahead, even while the player operates the oars. No people are depicted.

- The [Dory Shop in Lunenburg](https://www.doryshop.com/) and a [Mariners’ Museum collection entry](https://catalogs.marinersmuseum.org/object/CL408) informed the dory.
- The [Nova Scotia Archives](https://archives.novascotia.ca/piers/book/?ID=16) provided a reference for the proportions of the fishing schooner.
- The fictional light combines features of [Seal Island](https://www.historicplaces.ca/en/rep-reg/place-lieu.aspx?id=24375) and [Gabarus](https://www.historicplaces.ca/en/rep-reg/place-lieu.aspx?id=16106).

## Materials and recordings

The models, animation and WebGL 2 renderer are original code. The browser loads all the media and code needed to play from Storygames.

[Poly Haven's CC0 materials](https://polyhaven.com/license) are packed into the local sky and surface textures.

- Sergej Majboroda and Jarod Guest, [Industrial Sunset 02, Pure Sky](https://polyhaven.com/a/industrial_sunset_02_puresky).
- Rob Tuytel, [Rough Wood](https://polyhaven.com/a/rough_wood), [Blue Painted Planks](https://polyhaven.com/a/blue_painted_planks), [Denim Fabric](https://polyhaven.com/a/denim_fabric) and [Roof Slates 02](https://polyhaven.com/a/roof_slates_02).
- Amal Kumar, [Rusty Metal Sheet](https://polyhaven.com/a/rusty_metal_sheet) and [Sparse Grass](https://polyhaven.com/a/sparse_grass).
- Dario Barresi and Rico Cilliers, [Rock Face 03](https://polyhaven.com/a/rock_face_03).

The [existing recording library](https://nseducation.github.io/storygames/audio/credits.html) supplies [Bay of Fundy waves and wind by starvingpony](https://freesound.org/s/411792/), [rowing by Joseph Sardin](https://bigsoundbank.com/rowing-slowly-s1514.html) and [a herring gull by Kalvin Chan](https://www.inaturalist.org/observations/304325761). All three are CC0. The clip combines two game captures with a cut to the approach and excerpts of these sounds.

## Rebuilding the lighting

The published files run without a build. When changing mesh positions or vertex ordering, run the following from the repository root to update the precomputed light.

```sh
g++ -std=c++17 -O3 -fopenmp review-tests/lantern-ao.cpp -o /tmp/lantern-ao
node review-tests/bake-lantern.cjs /tmp/lantern-ao
```

To repeat the checks, serve the repository locally on port 8217 and run `python3 review-tests/lantern_reach.py` with Playwright and Chromium installed. The test advances the game clock between actions. It does not measure frame rate.
