# Final ("master") renders, one clip at a time so nothing competes for the GPU.
#
#   py -3 scripts/blender/master_queue.py <out_dir> [clip names...]
#
# Reads scripts/blender/clips/master.json: one entry per clip, giving the mechanism's
# render wrapper (each one fits its own camera), the anim.py flags and environment the
# gauntlet-approved draft used, and an optional poster frame (default: the last frame).
# The clip itself is scripts/blender/clips/<name>.anim.json. For each clip: Blender
# <wrapper> --quality master, then encode.py --master, into <out_dir>/<name>.{webm,mp4,poster.webp}.
# A clip whose .webm already exists in <out_dir> is skipped, so an interrupted queue resumes.
# Timings go to <out_dir>/master_queue.log.
import subprocess, sys, os, time, json

BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
CLIPS = os.path.join(HERE, "clips")
out_dir = os.path.abspath(sys.argv[1])
only = set(sys.argv[2:])
os.makedirs(out_dir, exist_ok=True)
log = open(os.path.join(out_dir, "master_queue.log"), "a")

for c in json.load(open(os.path.join(CLIPS, "master.json"))):
    name = c["name"]
    if only and name not in only: continue
    work = os.path.join(out_dir, "_work", name)
    final = os.path.join(out_dir, name)
    if os.path.exists(final + ".webm"):
        print("skip", name); continue
    os.makedirs(os.path.dirname(work), exist_ok=True)
    t0 = time.time()
    subprocess.run([BLENDER, "-b", "-P", os.path.join(HERE, c["wrapper"]), "--",
                    "--clip", os.path.join(CLIPS, name + ".anim.json"), "--out", work,
                    "--quality", "master", *c.get("args", [])],
                   check=True, stdout=subprocess.DEVNULL, env={**os.environ, **c.get("env", {})})
    t1 = time.time()
    subprocess.run(["py", "-3", os.path.join(HERE, "encode.py"), work, "--master"], check=True)
    if "poster_frame" in c:   # a clip that loops back to its start shows its key state mid-clip
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(work + "_frames", "%04d.png" % c["poster_frame"]),
                        "-c:v", "libwebp", "-quality", "86", work + ".poster.webp"], check=True)
    for ext in (".webm", ".mp4", ".poster.webp"):
        os.replace(work + ext, final + ext)
    msg = "%s render %.0fs encode %.0fs" % (name, t1 - t0, time.time() - t1)
    print(msg); log.write(msg + "\n"); log.flush()
