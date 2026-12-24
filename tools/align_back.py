"""Cuts the head out of the back view, scaled and placed to line up with the face close-up."""
from pathlib import Path

from PIL import Image

REF = Path(__file__).resolve().parent.parent / "references"
face, back = (Image.open(REF / f"{n}.webp").convert("RGB") for n in ("face", "back"))
# Measured: middle and top of the hair, and centre of the choker, in each picture.
(fx, ftop, fy), (bx, btop, by) = (631, 12, 946), (467, 15, 252)
k = (fy - ftop) / (by - btop)
left, top = bx - (face.width - fx) / k, btop - ftop / k
back.transform(face.size, Image.Transform.EXTENT, (left, top, left + face.width / k, top + face.height / k),
               Image.Resampling.BICUBIC).save(REF / "face-back.png")
