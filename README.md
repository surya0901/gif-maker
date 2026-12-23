# GIF maker

**[Live demo](https://surya0901.github.io/gif-maker/)** Runs this repository's own Python in the browser with [Pyodide](https://pyodide.org).

A small command line tool that turns a folder of images into an animated GIF, plus a generated looping animation to show what it does.

![Four dots orbiting at different speeds with fading trails](docs/orbits.gif)

```
pip install -r requirements.txt
python gif.py frames shots/ -o out.gif --fps 12 --width 480
python gif.py demo -o orbits.gif
python -m unittest discover -s tests -t .
```

It starts from the [Codédex GIF tutorial](https://www.codedex.io/projects/create-a-gif-with-python), which stitches a list of images together. Doing that naively works until you look closely at the result. The rest of this README is the four things that go wrong and what the code does about each.

## 1. Frames play out of order

`sorted()` on file names puts `frame10.png` before `frame2.png`, because it compares character by character and `1` comes before `2`. `natural_key()` splits each name into text and number runs and compares the numbers as numbers.

## 2. A fast GIF plays slowly

GIF stores frame time in hundredths of a second, so 60 fps (16.7 ms) cannot be written down. Worse, browsers treat very short delays (10 ms or less) as an error and play the frame for 100 ms instead, so asking for a very fast GIF gets you a slow one. `frame_duration_ms()` rounds to the nearest 10 ms and never goes below 20.

## 3. Colours shimmer

A GIF frame can hold 256 colours. If each frame picks its own best 256, a flat area can come out a slightly different shade in each frame and the animation flickers. `shared_palette()` builds one palette from a contact sheet of every frame and all frames are mapped onto it. A test draws the same purple patch on eight different busy backgrounds and checks it decodes to one exact colour in all eight.

Dithering is switched off for the same reason. Simulating missing colours with a dot pattern looks good in a still image, but the dots fall differently on every frame and turn into visible noise.

## 4. The loop jumps

The demo has four dots on four rings. Each dot's speed is a whole number of laps per loop (3, 2, 1 and 1 backwards), so after the last frame every dot is exactly where it began. The trails are computed from the same periodic function, so they wrap correctly too.

Shapes are drawn at three times the output size and scaled down, which is how the edges come out smooth even though Pillow's drawing functions do not antialias.

## Notes

- Images of different sizes in one folder are scaled to match the first.
- `--loop 0` repeats forever, any other number plays that many times.
- Pillow merges consecutive identical frames into one longer frame. The total running time is unchanged, and a test checks that.
- The demo is 48 frames at 360 px and about 340 KB. GIF compresses poorly compared with video, so this tool suits short loops.
