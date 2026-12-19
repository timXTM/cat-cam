"""CLIP second opinion: scoring and decision logic (numpy + Pillow only).

The OpenCV model runner lives in clip_check.py. Everything here takes an
injected ``embed`` function, so it can be tested without OpenCV or the model.

What it does, per burst of six photos:
  * scores each photo against a few text descriptions (squirrel, bird, ...),
  * decides bird / animal / none from the best scores,
  * ranks likely bird species from the best bird photos, mixing text
    descriptions ("zero-shot") with prototypes learned from confirmed bursts.
"""
import numpy as np
from PIL import Image

INPUT_SIZE = 224
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)

LOGIT_SCALE = 100.0      # CLIP's own temperature for text/image similarity
PROTOTYPE_SCALE = 50.0   # sharpness of the match to confirmed-burst prototypes
BIRD_CUTOFF = 0.6        # bird probability needed to call a photo a bird
ANIMAL_CUTOFF = 0.4      # squirrel + fur probability needed to keep a burst
TOP_SPECIES = 3

# Photo descriptions. The names are the labels used in the scores.
CLASS_PROMPTS = {
    "squirrel": "a photo of a squirrel at a bird feeder",
    "bird": "a photo of a bird at a bird feeder",
    "other animal": "a photo of a cat, raccoon or other mammal",
    "person": "a photo of a person's hand refilling a bird feeder",
    "empty": "a photo of an empty bird feeder and a garden",
    # Extreme close-ups of a squirrel's body or tail at the lens.
    "fur": "a blurry close-up photo of an animal's fur",
}

# Birds the species guess can name: the yard's catalog plus likely visitors.
SPECIES_CANDIDATES = [
    "american goldfinch", "american robin", "black-capped chickadee",
    "blue jay", "brown-headed cowbird", "carolina chickadee", "carolina wren",
    "cedar waxwing", "chipping sparrow", "common grackle", "dark-eyed junco",
    "downy woodpecker", "eastern bluebird", "eastern towhee",
    "european starling", "gray catbird", "hairy woodpecker", "house finch",
    "house sparrow", "indigo bunting", "mourning dove", "northern cardinal",
    "northern mockingbird", "pine siskin", "purple finch",
    "red-bellied woodpecker", "red-winged blackbird",
    "rose-breasted grosbeak", "song sparrow", "tufted titmouse",
    "white-breasted nuthatch", "white-throated sparrow",
]
SPECIES_PROMPT = "a photo of a {}, a type of bird, at a bird feeder"


def species_label(name):
    """Catalog style: 'Northern cardinal'."""
    return name.capitalize()


def preprocess(crop):
    """PIL RGB crop -> normalized CHW float32, letterboxed so nothing is cut off."""
    width, height = crop.size
    side = max(width, height)
    square = Image.new("RGB", (side, side), (124, 116, 104))
    square.paste(crop, ((side - width) // 2, (side - height) // 2))
    pixels = np.asarray(square.resize((INPUT_SIZE, INPUT_SIZE), Image.BICUBIC),
                        dtype=np.float32) / 255.0
    return ((pixels - MEAN) / STD).transpose(2, 0, 1)


def normalize(vector):
    vector = np.asarray(vector, dtype=np.float32)
    return vector / np.linalg.norm(vector)


def softmax(logits):
    logits = np.asarray(logits, dtype=np.float64)
    exps = np.exp(logits - logits.max())
    return exps / exps.sum()


class Assets:
    """Text embeddings (and optional confirmed-burst prototypes)."""

    def __init__(self, class_names, class_emb, species_names, species_emb,
                 prototype_names=None, prototype_emb=None):
        self.class_names = list(class_names)
        self.class_emb = np.asarray(class_emb, dtype=np.float32)
        self.species_names = list(species_names)
        self.species_emb = np.asarray(species_emb, dtype=np.float32)
        self.prototype_names = list(prototype_names) if prototype_names is not None else []
        self.prototype_emb = (np.asarray(prototype_emb, dtype=np.float32)
                              if prototype_emb is not None else None)


def class_probabilities(embedding, assets):
    probs = softmax(LOGIT_SCALE * (assets.class_emb @ embedding))
    return dict(zip(assets.class_names, (float(p) for p in probs)))


def rank_species(embedding, assets, top=TOP_SPECIES):
    """Likely species as [(name, score)], best first. Scores add up to about 1."""
    scores = {}
    zero = softmax(LOGIT_SCALE * (assets.species_emb @ embedding))
    for name, p in zip(assets.species_names, zero):
        scores[name] = scores.get(name, 0.0) + float(p)
    if assets.prototype_emb is not None and len(assets.prototype_names):
        learned = softmax(PROTOTYPE_SCALE * (assets.prototype_emb @ embedding))
        for name, p in zip(assets.prototype_names, learned):
            scores[name] = scores.get(name, 0.0) + float(p)
    total = sum(scores.values()) or 1.0
    ranked = sorted(scores.items(), key=lambda item: -item[1])[:top]
    return [(name, round(value / total, 4)) for name, value in ranked]


def scan_burst(photos, embed, assets, stop_early=True):
    """Score photos in order. ``photos`` are Paths named 01.jpg..06.jpg.

    ``embed(photo)`` returns a normalized embedding. Scanning stops at the
    first photo that is clearly a bird or clearly a squirrel/animal.
    """
    per_photo, embeddings = [], {}
    stopped_early = False
    for photo in photos:
        vector = embed(photo)
        probs = class_probabilities(vector, assets)
        probs["animal"] = probs.get("squirrel", 0.0) + probs.get("fur", 0.0)
        per_photo.append((photo.name, probs))
        embeddings[photo.name] = vector
        if stop_early and (probs["bird"] >= BIRD_CUTOFF or probs["animal"] >= ANIMAL_CUTOFF):
            stopped_early = True
            break

    def first_or_best(key, cutoff):
        for name, probs in per_photo:
            if probs[key] >= cutoff:
                return name
        return max(per_photo, key=lambda item: item[1][key])[0] if per_photo else None

    best_bird = max((p["bird"] for _, p in per_photo), default=0.0)
    best_animal = max((p["animal"] for _, p in per_photo), default=0.0)
    verdict = ("bird" if best_bird >= BIRD_CUTOFF
               else "animal" if best_animal >= ANIMAL_CUTOFF else "none")

    species = []
    if per_photo:
        by_bird = sorted(per_photo, key=lambda item: -item[1]["bird"])[:2]
        mean = normalize(np.mean([embeddings[name] for name, _ in by_bird], axis=0))
        species = rank_species(mean, assets)
    return {
        "verdict": verdict,
        "bird": round(best_bird, 4),
        "animal": round(best_animal, 4),
        "bird_photo": first_or_best("bird", BIRD_CUTOFF),
        "animal_photo": first_or_best("animal", ANIMAL_CUTOFF),
        "squirrel": round(max((p["squirrel"] for _, p in per_photo), default=0.0), 4),
        "fur": round(max((p["fur"] for _, p in per_photo), default=0.0), 4),
        "photos_checked": len(per_photo),
        "stopped_early": stopped_early,
        "species": species,
    }


def merge(yolo_result, scan, mode):
    """Combine the YOLO result with the CLIP scan.

    shadow: the YOLO result is returned unchanged apart from a ``clip`` summary.
    active: CLIP can rescue a missed bird or keep a squirrel burst.
    """
    result = dict(yolo_result)
    result["clip"] = {"mode": mode, **scan}
    if mode != "active" or yolo_result.get("classification") == "bird":
        return result
    if scan["verdict"] == "bird" and scan["bird_photo"]:
        number = int(scan["bird_photo"].split(".")[0])
        result.update({"classification": "bird", "photo": scan["bird_photo"],
                       "photos_checked": number, "yolo_confidence": None,
                       "species": None, "species_score": None,
                       "source": "clip"})
        result.pop("animal_label", None)
        result.pop("animal_confidence", None)
    elif scan["verdict"] == "animal" and scan["animal_photo"]:
        result.update({"classification": "animal", "photo": scan["animal_photo"],
                       "photos_checked": 6, "animal_label": "squirrel",
                       "animal_confidence": scan["animal"], "species": None,
                       "source": "clip"})
    return result
