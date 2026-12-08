import unittest

from catcam_species_names import (
    common_name_for, format_species_name, javascript, title_name)


class SpeciesNameTests(unittest.TestCase):
    def test_detector_labels_have_common_names(self):
        self.assertEqual(common_name_for('Thryothorus ludovicianus'), 'Carolina Wren')
        self.assertEqual(common_name_for('Baeolophus bicolor'), 'Tufted titmouse')
        self.assertIsNone(common_name_for('Not a bird'))

    def test_curated_names_group_with_detector_synonyms(self):
        self.assertEqual(common_name_for('Sturnus vulgaris'), 'European starling')
        self.assertEqual(common_name_for('Picoides pubescens'), 'Downy woodpecker')

    def test_display_is_common_then_scientific(self):
        self.assertEqual(format_species_name('Tufted titmouse'),
                         'Tufted Titmouse (Baeolophus bicolor)')
        self.assertEqual(format_species_name('Carolina Wren'),
                         'Carolina Wren (Thryothorus ludovicianus)')
        self.assertEqual(format_species_name('Finch'), 'Finch')
        self.assertEqual(title_name('great blue heron'), 'Great Blue Heron')

    def test_browser_script_includes_detector_names(self):
        self.assertIn('"carolina wren":"Thryothorus ludovicianus"', javascript())


if __name__ == '__main__':
    unittest.main()
