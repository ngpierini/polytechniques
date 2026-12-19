# Encode rendered frames into the web formats the mechanisms page loads.
#   py -3 scripts/blender/encode.py <out>          (reads <out>_frames/####.png)
# Writes <out>.webm (VP9, CRF 34), <out>.mp4 (H.264, CRF 24, faststart, for
# Safari) and <out>.poster.webp (the final frame: the products, which is what
# a reduced-motion reader should see). Prints the sizes.
import subprocess, sys, os, glob

master = "--master" in sys.argv
args = [x for x in sys.argv[1:] if x != "--master"]
out = args[0]
fps = args[1] if len(args) > 1 else "30"
frames = os.path.join(out + "_frames", "%04d.png")
last = sorted(glob.glob(os.path.join(out + "_frames", "*.png")))[-1]
run = lambda *c: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *c], check=True)
if master:
    # Final encodes: two-pass VP9 at a higher quality target, H.264 at CRF 20.
    log = out + ".vp9log"
    for p in ("1", "2"):
        run("-framerate", fps, "-i", frames, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "28", "-row-mt", "1",
            "-deadline", "good", "-cpu-used", "1", "-pass", p, "-passlogfile", log, "-pix_fmt", "yuv420p", "-an",
            *(["-f", "null", "NUL"] if p == "1" else [out + ".webm"]))
    run("-framerate", fps, "-i", frames, "-c:v", "libx264", "-crf", "20", "-preset", "slower", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-an", out + ".mp4")
else:
    run("-framerate", fps, "-i", frames, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-row-mt", "1",
        "-pix_fmt", "yuv420p", "-an", out + ".webm")
    run("-framerate", fps, "-i", frames, "-c:v", "libx264", "-crf", "24", "-preset", "slow", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-an", out + ".mp4")
run("-i", last, "-c:v", "libwebp", "-quality", "86", out + ".poster.webp")
for ext in (".webm", ".mp4", ".poster.webp"):
    print(ext, round(os.path.getsize(out + ext) / 1024), "KB")
