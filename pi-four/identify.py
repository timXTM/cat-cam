import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
import tflite_runtime.interpreter as tflite

MODEL = "/mnt/494USB/bird-models/aiy_birds_v1.tflite"
LABELS = "/mnt/494USB/bird-models/bird-labels.txt"

with open(LABELS) as f:
    labels = [line.strip() for line in f]

interpreter = tflite.Interpreter(model_path=MODEL)
interpreter.allocate_tensors()

input_info = interpreter.get_input_details()[0]
output_info = interpreter.get_output_details()[0]

# Usage: identify.py PHOTO LEFT TOP RIGHT BOTTOM (pixels in the saved photo)
box = tuple(int(value) for value in sys.argv[2:6])

with Image.open(sys.argv[1]) as image:
    crop = image.crop(box).convert("RGB")

    resized = crop.resize((224, 224))
    array = np.expand_dims(np.asarray(resized, dtype=np.uint8), axis=0)

interpreter.set_tensor(input_info["index"], array)
interpreter.invoke()

raw = interpreter.get_tensor(output_info["index"])[0]
scale, zero_point = output_info["quantization"]
scores = (raw.astype(np.float32) - zero_point) * scale

best = int(np.argmax(scores))

print(json.dumps({
    "species": labels[best],
    "species_score": round(float(scores[best]), 4)
}))
