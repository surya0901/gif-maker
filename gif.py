"""Make animated GIFs: from a folder of images, or a generated demo.

    python gif.py frames shots/ -o out.gif --fps 12 --width 480
    python gif.py demo -o docs/orbits.gif
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def natural_key(name: str) -> list:
    """Sort key that orders frame2 before frame10.

    Plain string sorting compares character by character, so "frame10" comes
    before "frame2" and the animation plays out of order. Splitting out the
    digit runs and comparing them as numbers fixes that.
    """
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def find_frames(folder: Path) -> list[Path]:
    files = [p for p in folder.iterdir() if p.suffix.lower() in IMAGE_TYPES]
    return sorted(files, key=lambda p: natural_key(p.name))


def frame_duration_ms(fps: float) -> int:
    """Milliseconds per frame, as a GIF can actually store it.

    GIF timing is in hundredths of a second, so 60 fps (16.7 ms) cannot be
    represented. Browsers also treat a delay of 10 ms or less as a mistake
    and play the frame for 100 ms instead, which makes a fast GIF look slow.
    So the value is rounded to the nearest 10 ms and never goes below 20.
    """
    if fps <= 0:
        raise ValueError("fps must be positive")
    return max(20, round(1000 / fps / 10) * 10)


def fit_width(image: Image.Image, width: int | None) -> Image.Image:
    if width is None or image.width == width:
        return image
    height = max(1, round(image.height * width / image.width))
    return image.resize((width, height), Image.LANCZOS)


def shared_palette(frames: list[Image.Image], colors: int = 256) -> Image.Image:
    """One palette for the whole animation.

    A GIF frame holds at most 256 colours. If every frame picks its own 256,
    the same object can come out in slightly different shades from frame to
    frame and the result shimmers. Building a single palette from a sample
    of every frame, and mapping every frame onto it, keeps colours stable.
    """
    thumb = 64
    sheet = Image.new("RGB", (thumb * len(frames), thumb))
    for i, frame in enumerate(frames):
        sheet.paste(frame.convert("RGB").resize((thumb, thumb), Image.BILINEAR), (i * thumb, 0))
    return sheet.quantize(colors=colors, method=Image.Quantize.MEDIANCUT)


def save_gif(frames: list[Image.Image], path: Path, fps: float = 12, loop: int = 0) -> None:
    """Write `frames` as an animated GIF. loop=0 repeats forever."""
    if not frames:
        raise ValueError("no frames to write")
    size = frames[0].size
    if any(frame.size != size for frame in frames):
        raise ValueError("all frames must be the same size")

    palette = shared_palette(frames)
    # Dithering fakes missing colours with a dot pattern. In a still image
    # that helps. In an animation the dots land differently on every frame
    # and read as noise, so it is turned off.
    indexed = [frame.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    indexed[0].save(
        path, save_all=True, append_images=indexed[1:],
        duration=frame_duration_ms(fps), loop=loop, optimize=False, disposal=1,
    )


def from_folder(folder: Path, output: Path, fps: float, width: int | None, loop: int) -> int:
    paths = find_frames(folder)
    if not paths:
        raise ValueError(f"no images found in {folder}")
    frames = [fit_width(Image.open(p).convert("RGB"), width) for p in paths]
    # Frames of different sizes are scaled to match the first, so mixed input still works.
    frames = [f if f.size == frames[0].size else f.resize(frames[0].size, Image.LANCZOS) for f in frames]
    save_gif(frames, output, fps=fps, loop=loop)
    return len(frames)


# ---------------------------------------------------------------- demo

def orbit_frames(count: int = 48, size: int = 360) -> list[Image.Image]:
    """Dots circling at different speeds, with fading trails.

    Every dot's speed is a whole number of laps per loop, so after `count`
    frames each one is back where it started and the GIF loops with no jump.
    """
    BG, INK = (17, 19, 21), (232, 228, 218)
    COLOURS = [(227, 164, 60), (63, 181, 163), (224, 102, 90), INK]
    scale = 3                               # draw large and shrink, for smooth edges
    big = size * scale
    centre = big / 2
    rings = [(0.16, 3), (0.26, 2), (0.36, 1), (0.44, -1)]   # (radius as share of size, laps per loop)
    trail = 14

    frames = []
    for f in range(count):
        image = Image.new("RGB", (big, big), BG)
        draw = ImageDraw.Draw(image)
        for (radius, _), colour in zip(rings, COLOURS):
            r = radius * big
            faint = tuple(round(BG[c] + (colour[c] - BG[c]) * 0.16) for c in range(3))
            draw.ellipse((centre - r, centre - r, centre + r, centre + r), outline=faint, width=scale)
        for (radius, laps), colour in zip(rings, COLOURS):
            r = radius * big
            for back in range(trail, -1, -1):          # oldest first so the head is drawn on top
                t = (f - back * 0.6) / count
                angle = 2 * math.pi * laps * t - math.pi / 2
                x, y = centre + r * math.cos(angle), centre + r * math.sin(angle)
                strength = (1 - back / (trail + 1)) ** 2
                dot = (3.2 + 6.5 * strength) * scale / 2
                shade = tuple(round(BG[c] + (colour[c] - BG[c]) * strength) for c in range(3))
                draw.ellipse((x - dot, y - dot, x + dot, y + dot), fill=shade)
        frames.append(image.resize((size, size), Image.LANCZOS))
    return frames


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make animated GIFs.")
    sub = parser.add_subparsers(dest="command", required=True)

    frames = sub.add_parser("frames", help="combine the images in a folder")
    frames.add_argument("folder", type=Path)
    frames.add_argument("-o", "--output", type=Path, default=Path("out.gif"))
    frames.add_argument("--fps", type=float, default=12)
    frames.add_argument("--width", type=int, help="resize to this width, keeping the aspect ratio")
    frames.add_argument("--loop", type=int, default=0, help="times to repeat, 0 for forever")

    demo = sub.add_parser("demo", help="write a generated looping animation")
    demo.add_argument("-o", "--output", type=Path, default=Path("orbits.gif"))

    args = parser.parse_args(argv)
    try:
        if args.command == "frames":
            count = from_folder(args.folder, args.output, args.fps, args.width, args.loop)
        else:
            images = orbit_frames()
            save_gif(images, args.output, fps=24)
            count = len(images)
    except (ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"wrote {args.output} ({count} frames, {args.output.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
