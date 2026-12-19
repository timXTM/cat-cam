#!/usr/bin/env python3
"""Build the CLIP assets for the Pi 4 detector. Run on a Mac or PC, not the Pi.

The Pi 4's 32-bit OS cannot install onnxruntime, so the model is converted here
to a fixed-size form that the Pi's OpenCV can load, and everything that needs a
tokenizer is precomputed.

    pip install onnx onnxsim onnxruntime numpy pillow "tokenizers>=0.20,<0.23"

    # 1. Download the model, fix its shapes, and write the text embeddings:
    python3 scripts/build_clip_assets.py --out-dir clip-assets --download

    # 2. Learn species prototypes from confirmed bursts (optional, repeatable):
    python3 scripts/build_clip_assets.py --out-dir clip-assets --prototypes \\
        --truth confirmed.json --photos PHOTO_ROOT

Outputs: clip-assets/vision_fixed.onnx and clip-assets/prototypes.npz (copy both
to /mnt/494USB/bird-models/clip/ on the Pi 4) and pi-four/models/clip_text.npz
(committed to git). confirmed.json is a list of [ "YYYY-MM-DD/HH-MM-SS", "Species" ].
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pi-four"))
import clip_logic  # noqa: E402
from preview_geometry import DEFAULT_PREVIEW_CROP, DEFAULT_ROTATION, preview_box  # noqa: E402

BASE_URL = "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/main"
FILES = {"vision_model.onnx": "onnx/vision_model.onnx",
         "text_model.onnx": "onnx/text_model.onnx",
         "tokenizer.json": "tokenizer.json"}
TEXT_OUT = ROOT / "pi-four" / "models" / "clip_text.npz"


def download(directory):
    for name, remote in FILES.items():
        target = directory / name
        if not target.is_file():
            print("downloading", name, flush=True)
            urllib.request.urlretrieve(f"{BASE_URL}/{remote}", target)


def fix_vision(directory):
    """Fixed 1x3x224x224 input and constant-folded shapes, so OpenCV can parse it."""
    import onnx
    from onnxsim import simplify
    target = directory / "vision_fixed.onnx"
    if target.is_file():
        return target
    model = onnx.load(str(directory / "vision_model.onnx"))
    for dim, value in zip(model.graph.input[0].type.tensor_type.shape.dim, (1, 3, 224, 224)):
        dim.ClearField("dim_param")
        dim.dim_value = value
    simplified, ok = simplify(model, overwrite_input_shapes={"pixel_values": [1, 3, 224, 224]})
    if not ok:
        sys.exit("onnxsim could not simplify the vision model")
    onnx.save(simplified, str(target))
    return target


def text_embeddings(directory, prompts):
    tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
    encoded = [tokenizer.encode(text) for text in prompts]

    def pad(values, fill):
        return (list(values)[:77] + [fill] * 77)[:77]

    ids = np.array([pad(e.ids, 0) for e in encoded], dtype=np.int64)
    mask = np.array([pad([1] * len(e.ids), 0) for e in encoded], dtype=np.int64)
    session = ort.InferenceSession(str(directory / "text_model.onnx"),
                                   providers=["CPUExecutionProvider"])
    feed = {i.name: {"input_ids": ids, "attention_mask": mask}[i.name] for i in session.get_inputs()}
    vectors = session.run(None, feed)[0]
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def build_text(directory):
    classes = list(clip_logic.CLASS_PROMPTS)
    species = [clip_logic.species_label(s) for s in clip_logic.SPECIES_CANDIDATES]
    class_emb = text_embeddings(directory, [clip_logic.CLASS_PROMPTS[c] for c in classes])
    species_emb = text_embeddings(
        directory, [clip_logic.SPECIES_PROMPT.format(s) for s in clip_logic.SPECIES_CANDIDATES])
    TEXT_OUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez(TEXT_OUT, class_names=np.array(classes), class_emb=class_emb.astype(np.float32),
             species_names=np.array(species), species_emb=species_emb.astype(np.float32))
    print("wrote", TEXT_OUT, f"({len(classes)} classes, {len(species)} species)")


def build_prototypes(directory, truth_file, photo_root):
    """Mean embedding per confirmed species, from each burst's two most bird-like photos."""
    text = np.load(TEXT_OUT)
    assets = clip_logic.Assets(text["class_names"], text["class_emb"],
                               text["species_names"], text["species_emb"])
    session = ort.InferenceSession(str(directory / "vision_fixed.onnx"),
                                   providers=["CPUExecutionProvider"])
    groups, used = {}, 0
    for entry in json.loads(Path(truth_file).read_text()):
        folder, species = entry[0], clip_logic.species_label(entry[1])
        photos = sorted((Path(photo_root) / folder).glob("0?.jpg"))
        if not photos:
            continue
        crops = []
        for photo in photos:
            with Image.open(photo) as image:
                crops.append(clip_logic.preprocess(
                    image.crop(preview_box(image.size, DEFAULT_ROTATION, DEFAULT_PREVIEW_CROP)).convert("RGB")))
        # The converted model has a fixed batch size of one.
        vectors = np.concatenate([session.run(None, {"pixel_values": c[None]})[0] for c in crops])
        vectors = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
        bird = [clip_logic.class_probabilities(v, assets)["bird"] for v in vectors]
        best = np.argsort(bird)[::-1][:2]
        groups.setdefault(species, []).append(clip_logic.normalize(vectors[best].mean(axis=0)))
        used += 1
    names = sorted(groups)
    embeddings = np.stack([clip_logic.normalize(np.mean(groups[n], axis=0)) for n in names])
    target = directory / "prototypes.npz"
    np.savez(target, names=np.array(names), embeddings=embeddings.astype(np.float32),
             counts=np.array([len(groups[n]) for n in names]))
    print("wrote", target, {n: len(groups[n]) for n in names}, f"from {used} bursts")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--download", action="store_true", help="fetch the model files if missing")
    parser.add_argument("--prototypes", action="store_true", help="build prototypes.npz instead")
    parser.add_argument("--truth", help="confirmed.json for --prototypes")
    parser.add_argument("--photos", help="photo root (DATE/TIME/01.jpg ...) for --prototypes")
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    if args.prototypes:
        if not (args.truth and args.photos):
            parser.error("--prototypes needs --truth and --photos")
        build_prototypes(args.out_dir, args.truth, args.photos)
        return
    if args.download:
        download(args.out_dir)
    fix_vision(args.out_dir)
    build_text(args.out_dir)


if __name__ == "__main__":
    main()
