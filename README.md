# One year: the life of a praying mantis

A 90 second 3D film, from the egg case in the snow to the first freeze, with the real story of what happens to the male.

Everything is made in code: the mantises, the plants, the light, the snow and the sound. No 3D models, no textures, no recordings.

**The prompt:** [PROMPT.md](PROMPT.md). Copy it, paste it into any model and see what you get.

**The film:** [one-year-mantis-x-1920x1080.mp4](media/one-year-mantis-x-1920x1080.mp4)

## What is in here

- `PROMPT.md` the full prompt
- `media/` the finished film
- `src/mlib.py` the mantis: body, legs, wings, eyes, and how she is posed
- `src/env.py` plants, twig, light and the far meadow
- `src/props.py` the egg case, the hatchlings and their threads
- `src/film.py` the 13 shots, each one a function of time
- `src/plate.py`, `src/blur.py` paint the meadow once per season, then blur it like a close-up lens
- `src/assemble.py` joins the shots and adds the captions
- `src/sound.py` every sound, from the wind to the strike
- `src/feet.py` measures the gap between each foot and the twig
- `src/make.sh` runs all of it in order
- `fonts/` Inter Tight, for the captions

## Make the film yourself

Needs Python 3.13, ffmpeg and a terminal. Tested on Linux. Blender comes in as a Python package, so there is no app to install.

```bash
python3.13 -m pip install bpy==5.3.1 scikit-image scipy pillow numpy
WIDTH=320 bash src/make.sh   # a small, quicker version first
bash src/make.sh             # the real one
```

The film lands in `build/`. It renders on the processor and the real one takes many hours. You can stop it and start it again, and it keeps the frames it has finished.

To try one moment, paint its season first, then ask for a few frames. This is the strike, frames 110 to 114:

```bash
cd src
python3.13 plate.py autumn && python3.13 blur.py autumn
python3.13 film.py turn 640 6 ../build/try 110 114 1
```

## What is known

- He is not always eaten. In the wild it happens in 13 to 28% of encounters, across mantis species that eat their mates, and what she eats of him goes into her eggs: [Brown and Barry 2016](https://pmc.ncbi.nlm.nih.gov/articles/PMC4936037)
- He approaches with great care, and mating takes more than three hours on average: [Brown and others](https://pmc.ncbi.nlm.nih.gov/articles/PMC3338837)
- Up to 600 eggs in a case, six or seven molts, a spring hatch: NC State Extension
- About 9 in 10 die before they grow up, and the adults die in the first frost: Animal Diversity Web

The species is the Chinese mantis, *Tenodera sinensis*. Colors, light, speed and every sound are modelled.

Uses [Blender](https://www.blender.org) as a Python package, and the Inter Tight typeface (OFL, in `fonts/`).
