"""Overlap check for a Remotion scene: render a frame with only its text and with only its drawing, and count
the pixels where text lies on drawing. A label touching a wire, a trace or a shape fails."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent
NPX = r"C:\Users\cis\tools\node\node-v24.22.3-win-x64\npx.cmd"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def still(frame: int, layer: str) -> np.ndarray:
    scene = json.loads((HERE / "src/scene.json").read_text(encoding="utf-8"))
    props = HERE / "out" / f"props_{layer}.json"
    props.write_text(json.dumps({"scene": scene, "layer": layer}), encoding="utf-8")
    png = HERE / "out" / f"check_{layer}_{frame}.png"
    subprocess.run([NPX, "remotion", "still", "src/index.ts", "OpAmpScene", str(png), f"--frame={frame}",
                    f"--props={props}", f"--browser-executable={EDGE}", "--log=error"], cwd=HERE, check=True,
                   env={**os.environ, "PATH": str(Path(NPX).parent) + os.pathsep + os.environ["PATH"]})
    return np.asarray(Image.open(png).convert("L"))


def main(frame: int) -> int:
    text = still(frame, "labels") < 200          # ink of the text
    drawing = still(frame, "drawing") < 215      # ink of the drawing (light panels and grids do not count)
    both = text & drawing
    ys, xs = np.nonzero(both)
    print(f"frame {frame}: {int(both.sum())} pixels of text on drawing")
    if both.sum():
        mask = Image.fromarray((both * 255).astype("uint8"))
        bands = {}
        for x, y in zip(xs // 80, ys // 80):   # where: 80 px cells
            bands[(int(x) * 80, int(y) * 80)] = bands.get((int(x) * 80, int(y) * 80), 0) + 1
        print("worst places (x, y): pixels", sorted(bands.items(), key=lambda kv: -kv[1])[:6])
        mask.save(HERE / "out" / f"overlap_{frame}.png")
    return int(both.sum())


if __name__ == "__main__":
    sys.exit(1 if main(int(sys.argv[1]) if len(sys.argv) > 1 else 380) > 40 else 0)
