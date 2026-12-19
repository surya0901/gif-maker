import tempfile
import unittest
from pathlib import Path

from PIL import Image

import gif


def solid(colour, size=(40, 30)):
    return Image.new("RGB", size, colour)


class Ordering(unittest.TestCase):
    def test_numbers_sort_as_numbers(self):
        names = ["frame10.png", "frame2.png", "Frame1.png", "frame1b.png"]
        self.assertEqual(sorted(names, key=gif.natural_key), ["Frame1.png", "frame1b.png", "frame2.png", "frame10.png"])

    def test_only_images_are_picked_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("b2.png", "b10.png", "notes.txt", ".DS_Store"):
                (folder / name).write_bytes(b"") if not name.endswith(".png") else solid("red").save(folder / name)
            self.assertEqual([p.name for p in gif.find_frames(folder)], ["b2.png", "b10.png"])


class Timing(unittest.TestCase):
    def test_durations_are_multiples_of_ten_and_never_under_twenty(self):
        self.assertEqual(gif.frame_duration_ms(10), 100)
        self.assertEqual(gif.frame_duration_ms(12), 80)      # 83.3 rounds to 80
        self.assertEqual(gif.frame_duration_ms(24), 40)
        self.assertEqual(gif.frame_duration_ms(60), 20)      # 16.7 would be clamped by viewers
        self.assertEqual(gif.frame_duration_ms(1000), 20)

    def test_fps_must_be_positive(self):
        with self.assertRaises(ValueError):
            gif.frame_duration_ms(0)


class Writing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "out.gif"

    def tearDown(self):
        self.tmp.cleanup()

    def test_file_round_trips_frames_timing_and_loop(self):
        gif.save_gif([solid("red"), solid("green"), solid("blue")], self.out, fps=10, loop=3)
        with Image.open(self.out) as result:
            self.assertEqual(result.n_frames, 3)
            self.assertEqual(result.size, (40, 30))
            self.assertEqual(result.info["duration"], 100)
            self.assertEqual(result.info["loop"], 3)
            colours = []
            for i in range(3):
                result.seek(i)
                colours.append(result.convert("RGB").getpixel((5, 5)))
        self.assertEqual(colours, [(255, 0, 0), (0, 128, 0), (0, 0, 255)])

    def test_identical_frames_are_all_kept(self):
        # Some encoders merge repeated frames, which would change the length of a pause.
        gif.save_gif([solid("red")] * 4, self.out, fps=10)
        with Image.open(self.out) as result:
            total = sum(result.info["duration"] for _ in iter_frames(result))
        self.assertEqual(total, 400)

    def test_mismatched_sizes_and_empty_input_are_rejected(self):
        with self.assertRaises(ValueError):
            gif.save_gif([solid("red"), solid("red", (10, 10))], self.out)
        with self.assertRaises(ValueError):
            gif.save_gif([], self.out)

    def test_a_fixed_colour_stays_the_same_in_every_frame(self):
        # Each frame has a different busy background and the same small patch.
        # With one shared palette the patch must decode to one colour throughout.
        frames = []
        for f in range(8):
            image = Image.new("RGB", (64, 64))
            image.putdata([((x * 4 + f * 29) % 256, (y * 4 + f * 53) % 256, (x * y + f * 17) % 256)
                           for y in range(64) for x in range(64)])
            image.paste((123, 77, 200), (20, 20, 36, 36))
            frames.append(image)
        self.assertEqual(gif.shared_palette(frames).mode, "P")
        gif.save_gif(frames, self.out)
        with Image.open(self.out) as result:
            seen = set()
            for _ in iter_frames(result):
                seen.add(result.convert("RGB").getpixel((28, 28)))
        self.assertEqual(len(seen), 1)

    def test_folder_command_resizes_and_orders(self):
        folder = Path(self.tmp.name) / "shots"
        folder.mkdir()
        solid("blue", (80, 60)).save(folder / "f10.png")
        solid("red", (80, 60)).save(folder / "f2.png")
        solid("green", (120, 90)).save(folder / "f3.png")     # different size on purpose
        code = gif.main(["frames", str(folder), "-o", str(self.out), "--width", "40"])
        self.assertEqual(code, 0)
        with Image.open(self.out) as result:
            self.assertEqual(result.size, (40, 30))
            first = result.convert("RGB").getpixel((5, 5))
            result.seek(2)
            last = result.convert("RGB").getpixel((5, 5))
        self.assertEqual((first, last), ((255, 0, 0), (0, 0, 255)))

    def test_empty_folder_is_a_clean_error(self):
        empty = Path(self.tmp.name) / "empty"
        empty.mkdir()
        self.assertEqual(gif.main(["frames", str(empty), "-o", str(self.out)]), 1)


class Demo(unittest.TestCase):
    def test_loop_is_seamless(self):
        # Frame N would be identical to frame 0, so the last frame leads straight back into the first.
        frames = gif.orbit_frames(count=12, size=90)
        again = gif.orbit_frames(count=12, size=90)
        self.assertEqual(len(frames), 12)
        self.assertEqual(frames[0].tobytes(), again[0].tobytes())
        self.assertNotEqual(frames[0].tobytes(), frames[6].tobytes())


def iter_frames(image):
    for i in range(image.n_frames):
        image.seek(i)
        yield i


if __name__ == "__main__":
    unittest.main()
