# Review helper: composite a transparent render over both site themes.
#   py -3 scripts/blender/preview.py path/to/render.png [more.png ...]
# Writes <name>.preview.png beside each input: left half on the light card
# (#ffffff), right half on the dark card (#1f1e24). A render must read on both.
import sys
from PIL import Image

for path in sys.argv[1:]:
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    out = Image.new("RGBA", (w * 2 + 24, h), (128, 128, 128, 255))
    for i, bg in enumerate(((255, 255, 255, 255), (31, 30, 36, 255))):
        card = Image.new("RGBA", (w, h), bg)
        card.alpha_composite(im)
        out.paste(card, (i * (w + 24), 0))
    out.convert("RGB").save(path.rsplit(".", 1)[0] + ".preview.png")
    print("preview", path)
