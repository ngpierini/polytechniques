# Re-encode a networks.py render PNG as the site WebP, under the 200 KB budget.
#   py -3 scripts/blender/networks_webp.py <render.png> <out.webp>
# The fading excerpt edges are semi-transparent everywhere, which makes Blender's
# quality-88 WebP (common.render) ~300 KB; most of that is alpha-channel noise.
import sys, os
from PIL import Image

src, dst = sys.argv[1], sys.argv[2]
Image.open(src).save(dst, "WEBP", quality=85, method=6, alpha_quality=30)
kb = os.path.getsize(dst) / 1024
print("%s %.0f KB" % (dst, kb))
assert kb <= 200, "over the 200 KB budget"
