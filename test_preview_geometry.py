import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'pi-four'))
from preview_geometry import preview_box, validate_geometry


class PreviewBoxTests(unittest.TestCase):
    # A view in the top-left corner of the unrotated sensor frame.
    CORNER = (0, 0, 0.1, 0.2)

    def test_each_rotation_moves_the_corner_clockwise(self):
        self.assertEqual(preview_box((1000, 500), 0, self.CORNER), (0, 0, 100, 100))
        self.assertEqual(preview_box((500, 1000), 90, self.CORNER), (400, 0, 500, 100))
        self.assertEqual(preview_box((1000, 500), 180, self.CORNER), (900, 400, 1000, 500))
        self.assertEqual(preview_box((500, 1000), 270, self.CORNER), (0, 900, 100, 1000))

    def test_default_view_is_the_centre_of_a_portrait_photo(self):
        self.assertEqual(preview_box((2592, 4608)), (432, 1152, 2160, 3456))

    def test_invalid_geometry_is_rejected(self):
        full = (0, 0, 1, 1)
        for rotation, crop in ((45, full), (True, full), (90, (0, 0, 1)),
                               (90, (0.5, 0, 1, 1)), (90, (0, 0, float('nan'), 1))):
            with self.assertRaises(ValueError):
                validate_geometry(rotation, crop)


if __name__ == '__main__':
    unittest.main()
