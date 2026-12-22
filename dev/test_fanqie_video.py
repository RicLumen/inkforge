"""Synthetic scroll tests. No reader credentials, videos or OCR model needed."""
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "short-story-skill/scripts"))
from fanqie_video import recognize, scroll_strips


class Capture:
    def __init__(self, frames):
        self.frames = frames
        self.index = -1

    def get(self, key):
        return 12 if key == cv2.CAP_PROP_FPS else len(self.frames)

    def grab(self):
        self.index += 1
        return self.index < len(self.frames)

    def retrieve(self):
        return True, cv2.cvtColor(self.frames[self.index], cv2.COLOR_GRAY2BGR)


class TestVideo(unittest.TestCase):
    def setUp(self):
        self.paper = np.random.default_rng(7).integers(80, 256, (1600, 200), dtype=np.uint8)

    def test_held_frames_dark_mode_crop_and_last_frame(self):
        offsets = [0, 20, 50, 80, 100, 150, 170, 170, 170, 210, 250, 271]
        frames = [np.pad(self.paper[y:y + 360], ((20, 20), (0, 0))) for y in offsets]
        for negative in (False, True):
            cap = Capture([255 - frame if negative else frame for frame in frames])
            stitched = np.vstack(list(scroll_strips(cap, 5, 5)))
            np.testing.assert_array_equal(stitched, self.paper[:360 + offsets[-1]])

    def test_jump_stops_instead_of_dropping_a_page(self):
        cap = Capture([self.paper[:400], self.paper[600:1000]])
        with self.assertRaisesRegex(ValueError, "秒"):
            list(scroll_strips(cap, 0, 0))

    def test_paragraphs_and_split_line(self):
        paper = np.full((200, 250), 255, dtype=np.uint8)
        for row, width in [(24, 220), (60, 90), (110, 220)]:
            paper[row:row + 20, 12:width] = 0
        outputs = iter(["雨越下", "越大。", "你看。"])

        def ocr(*args, **kwargs):
            return [(next(outputs), 1)], None

        self.assertEqual(recognize([paper[:32], paper[32:68], paper[68:]], ocr),
                         "雨越下越大。\n你看。")


if __name__ == "__main__":
    unittest.main(verbosity=2)
