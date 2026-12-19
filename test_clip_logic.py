"""CLIP second-opinion logic tests (need numpy and Pillow; skipped without them)."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "pi-four"))
try:
    import numpy as np
    from PIL import Image
    import clip_logic
    HAVE = True
except ImportError:  # the camera's own Python has neither; the Pi 4 does
    HAVE = False


@unittest.skipUnless(HAVE, "numpy/Pillow not installed")
class ClipLogicTests(unittest.TestCase):
    def setUp(self):
        dim = 12
        eye = np.eye(dim, dtype=np.float32)
        self.names = list(clip_logic.CLASS_PROMPTS)
        self.axis = {name: eye[i] for i, name in enumerate(self.names)}
        self.species = ["Northern cardinal", "Tufted titmouse", "Mourning dove"]
        self.assets = clip_logic.Assets(
            self.names, eye[:len(self.names)], self.species, eye[6:9])
        self.photos = [Path(f"{n:02d}.jpg") for n in range(1, 7)]

    def embedder(self, plan):
        """plan: photo name -> class name (or a ready vector)."""
        def embed(photo):
            what = plan.get(photo.name, "empty")
            return self.axis[what] if isinstance(what, str) else what
        return embed

    def test_a_bird_stops_the_scan_at_the_first_bird_photo(self):
        scan = clip_logic.scan_burst(self.photos, self.embedder({"03.jpg": "bird"}), self.assets)
        self.assertEqual((scan["verdict"], scan["bird_photo"], scan["photos_checked"]),
                         ("bird", "03.jpg", 3))
        self.assertTrue(scan["stopped_early"])

    def test_fur_counts_as_a_squirrel(self):
        scan = clip_logic.scan_burst(self.photos, self.embedder({"02.jpg": "fur"}), self.assets)
        self.assertEqual((scan["verdict"], scan["animal_photo"]), ("animal", "02.jpg"))
        self.assertGreaterEqual(scan["animal"], clip_logic.ANIMAL_CUTOFF)

    def test_empty_bursts_are_scanned_fully_with_no_verdict(self):
        scan = clip_logic.scan_burst(self.photos, self.embedder({}), self.assets)
        self.assertEqual((scan["verdict"], scan["photos_checked"], scan["stopped_early"]),
                         ("none", 6, False))

    def test_shadow_mode_never_changes_the_yolo_result(self):
        yolo = {"classification": "no_bird", "photo": None, "photos_checked": 6}
        scan = clip_logic.scan_burst(self.photos, self.embedder({"01.jpg": "bird"}), self.assets)
        merged = clip_logic.merge(yolo, scan, "shadow")
        self.assertEqual(merged["classification"], "no_bird")
        self.assertEqual(merged["clip"]["verdict"], "bird")
        self.assertNotIn("clip", yolo)

    def test_active_mode_rescues_a_missed_bird_in_camera_compatible_form(self):
        yolo = {"classification": "no_bird", "photo": None, "photos_checked": 6}
        scan = clip_logic.scan_burst(self.photos, self.embedder({"04.jpg": "bird"}), self.assets)
        merged = clip_logic.merge(yolo, scan, "active")
        # The camera requires photos_checked to be the bird photo's position.
        self.assertEqual((merged["classification"], merged["photo"], merged["photos_checked"]),
                         ("bird", "04.jpg", 4))
        self.assertIsNone(merged["species"])

    def test_active_mode_keeps_a_squirrel_burst_as_animal(self):
        yolo = {"classification": "no_bird", "photo": None, "photos_checked": 6}
        scan = clip_logic.scan_burst(self.photos, self.embedder({"01.jpg": "squirrel"}), self.assets)
        merged = clip_logic.merge(yolo, scan, "active")
        self.assertEqual((merged["classification"], merged["animal_label"], merged["photos_checked"]),
                         ("animal", "squirrel", 6))

    def test_active_mode_does_not_override_a_yolo_bird(self):
        yolo = {"classification": "bird", "photo": "02.jpg", "photos_checked": 2,
                "species": "Hirundo rustica"}
        scan = clip_logic.scan_burst([self.photos[1]], self.embedder({"02.jpg": "squirrel"}), self.assets)
        merged = clip_logic.merge(yolo, scan, "active")
        self.assertEqual((merged["classification"], merged["species"]), ("bird", "Hirundo rustica"))

    def test_active_mode_with_no_verdict_changes_nothing(self):
        yolo = {"classification": "no_bird", "photo": None, "photos_checked": 6}
        scan = clip_logic.scan_burst(self.photos, self.embedder({}), self.assets)
        self.assertEqual(clip_logic.merge(yolo, scan, "active")["classification"], "no_bird")

    def test_species_ranking_mixes_descriptions_with_confirmed_examples(self):
        # Equally close to cardinal and titmouse by description...
        vector = clip_logic.normalize(self.assets.species_emb[0] + self.assets.species_emb[1])
        plain = clip_logic.rank_species(vector, self.assets)
        self.assertAlmostEqual(plain[0][1], plain[1][1], places=2)
        # ...but the user's confirmed bursts say this looks like a titmouse.
        learned = clip_logic.Assets(self.names, self.assets.class_emb, self.species,
                                    self.assets.species_emb, ["Tufted titmouse"],
                                    [self.assets.species_emb[1]])
        self.assertEqual(clip_logic.rank_species(vector, learned)[0][0], "Tufted titmouse")

    def test_preprocess_letterboxes_to_the_model_input(self):
        pixels = clip_logic.preprocess(Image.new("RGB", (100, 200), (255, 0, 0)))
        self.assertEqual(pixels.shape, (3, 224, 224))
        self.assertEqual(pixels.dtype, np.float32)

    def test_committed_text_assets_match_the_prompts_and_are_unit_vectors(self):
        text = np.load(HERE / "pi-four" / "models" / "clip_text.npz", allow_pickle=False)
        self.assertEqual(list(text["class_names"]), list(clip_logic.CLASS_PROMPTS))
        self.assertEqual(list(text["species_names"]),
                         [clip_logic.species_label(s) for s in clip_logic.SPECIES_CANDIDATES])
        for key in ("class_emb", "species_emb"):
            self.assertEqual(text[key].shape[1], 512)
            np.testing.assert_allclose(np.linalg.norm(text[key], axis=1), 1.0, atol=1e-4)


if __name__ == "__main__":
    unittest.main()
