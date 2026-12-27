"""Offline regression checks using only throwaway RGB images."""
from concurrent.futures import ThreadPoolExecutor
import importlib.util
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

import cutout


class CutoutValidation(unittest.TestCase):
    def test_distributed_graph(self):
        self.assertEqual(len(cutout._weights()), 4574861)

    def test_unavailable_or_tampered_graph(self):
        with TemporaryDirectory() as root:
            path = Path(root) / 'model.onnx'
            with patch.object(cutout, 'MODEL', path):
                with self.assertRaises(cutout.Unavailable):
                    cutout._weights()
                for data in (b'bad', bytes(cutout.MODEL_SIZE), bytes(cutout.MODEL_SIZE + 1)):
                    path.write_bytes(data)
                    with self.assertRaises(cutout.Unavailable):
                        cutout._weights()

    def test_reject_non_rgb_or_excessive_size(self):
        for source in (None, Image.new('L', (12, 12)), Image.new('RGB', (1, 8193))):
            with self.assertRaises(ValueError):
                cutout.mask(source)

    def test_missing_runtime(self):
        with patch.dict(sys.modules, {'cv2': None}):
            with self.assertRaisesRegex(cutout.Unavailable, 'OpenCV'):
                cutout.mask(Image.new('RGB', (30, 30)))


@unittest.skipUnless(importlib.util.find_spec('cv2') and importlib.util.find_spec('numpy'),
                     'OpenCV DNN and NumPy are required for local inference')
class OfflineCutout(unittest.TestCase):
    def test_alternating_inputs_share_a_single_model(self):
        image = Image.new('RGB', (360, 240), (104, 132, 120))
        ImageDraw.Draw(image).ellipse((97, 40, 234, 211), fill=(252, 228, 198))
        before = image.tobytes()
        blank = Image.new('RGB', (77, 108))
        with ThreadPoolExecutor(max_workers=2) as pool:
            subject, dark = pool.map(cutout.mask, [image, blank])
        self.assertEqual((subject.mode, subject.size), ('L', image.size))
        self.assertGreater(subject.getpixel((176, 102)), 200)
        self.assertLess(subject.getpixel((3, 2)), 50)
        self.assertEqual(dark.size, blank.size)
        self.assertLess(max(dark.getextrema()), 128)
        self.assertEqual(before, image.tobytes())

    def test_invalid_prediction(self):
        import numpy as np
        pic = Image.new('RGB', (48, 48))
        for result in (np.zeros((320, 320)), np.full((1, 1, 320, 320), np.nan)):
            with patch.object(cutout, '_infer', return_value=result):
                with self.assertRaises(cutout.Unavailable):
                    cutout.mask(pic)


if __name__ == '__main__':
    unittest.main()
