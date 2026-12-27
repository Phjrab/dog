"""Local portrait tests use synthetic color cards, never a household album."""
import json
import unittest

from PIL import Image, ImageDraw

try:
    import numpy as np
except ImportError:
    np = None
else:
    import paint


def card(coat=(171, 133, 82), wide=False):
    size = (240, 180)
    matte = Image.new('L', size, 0)
    box = (20, 38, 220, 142) if wide else (65, 10, 175, 170)
    ImageDraw.Draw(matte).ellipse(box, fill=255)
    rgb = Image.new('RGB', size, '#25e908')
    rgb.paste(coat, (0, 0, *size), matte)
    pencil = ImageDraw.Draw(rgb)
    pencil.rectangle((112, 39, 128, 127), fill='ivory')
    pencil.ellipse((91, 83, 105, 97), fill='#130908')
    return rgb, matte


@unittest.skipIf(np is None, 'local portrait rendering needs NumPy')
class PortraitBrush(unittest.TestCase):
    def test_pose_retains_shape_marking_and_dark_features(self):
        first, a = card(wide=True)
        second, b = card()
        portrait, meta = paint.render([first, second], [a, b], pose=1)
        self.assertEqual(meta['pose'], 1)
        self.assertEqual(portrait.mode, 'RGBA')
        self.assertEqual(portrait.size, (900, 900))
        left, top, right, bottom = portrait.getbbox()
        self.assertGreater(bottom-top, right-left)
        self.assertGreater(min(left, top, 900-right, 900-bottom), 18)
        pixels = np.asarray(portrait)
        self.assertTrue((pixels[pixels[:, :, 3] == 0] == 0).all())
        self.assertGreater(pixels[450, 450, 1], 200)  # white blaze
        self.assertLess(pixels[450, 334, 1], 55)     # eye
        self.assertTrue(1 <= len(meta['colors']) <= 4)
        self.assertIn('#ab8552', meta['colors'])
        for color in meta['colors']:
            self.assertRegex(color, r'^#[0-9a-f]{6}$')
        self.assertEqual(json.loads(json.dumps(meta)), meta)

    def test_secondary_coats_change_tint_not_silhouette(self):
        first, a = card()
        second, b = card((225, 98, 38), wide=True)
        original, _ = paint.render([first], [a])
        other, meta = paint.render([first, second], [a, b])
        self.assertEqual(meta['used'], [0, 1])
        self.assertEqual(meta['skipped'], [])
        x, y = np.asarray(original), np.asarray(other)
        self.assertTrue(np.array_equal(x[:, :, 3], y[:, :, 3]))
        delta = y[400:470, 535:590].astype(float) - x[400:470, 535:590]
        self.assertGreater(delta[:, :, 0].mean(), 3)
        self.assertLess(delta[:, :, 2].mean(), -3)
        self.assertLess(np.abs(delta).max(), 13)

    def test_bad_references_are_reported_without_contaminating_output(self):
        first, a = card()
        full = Image.new('L', first.size, 255)
        solo, _ = paint.render([first], [a])
        with_bad, meta = paint.render([first]*6, [None, full, a, None, full, None], pose=2)
        self.assertEqual(meta['used'], [2])
        self.assertEqual(meta['skipped'], [0, 1, 3, 4, 5])
        self.assertEqual(solo.tobytes(), with_bad.tobytes())

    def test_reject_invalid_ambiguous_or_unusable_subjects(self):
        first, a = card()
        for count, pose in ((0, 0), (7, 0), (1, -1), (1, True), (1, 1)):
            with self.assertRaises(ValueError):
                paint.render([first]*count, [a]*count, pose)
        with self.assertRaises(ValueError):
            paint.render([first], [])
        two = Image.new('L', a.size)
        ImageDraw.Draw(two).rectangle((32, 30, 80, 120), fill=255)
        ImageDraw.Draw(two).rectangle((151, 30, 199, 120), fill=255)
        tiny = Image.new('L', a.size)
        ImageDraw.Draw(tiny).ellipse((30, 20, 42, 33), fill=255)
        for bad in (None, Image.new('L', (40, 40)), Image.new('L', a.size, 255),
                    a.convert('RGB'), tiny, two, Image.new('L', a.size, 156)):
            with self.assertRaisesRegex(ValueError, '기준 사진'):
                paint.render([first], [bad])


if __name__ == '__main__':
    unittest.main()
