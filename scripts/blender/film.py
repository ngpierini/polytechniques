# One continuous film per mechanism from its approved clips (driver; runs under py -3).
#
#   py -3 scripts/blender/film.py scripts/blender/films/<mech>.json --out <dir>
#        [--quality draft|master] [--preview] [--voice <dir of part wavs>] [--parts intro,<clip>,...]
#        [--size 1280x720] [--samples N] [--make-sapi] [--revoice <dir of finished films>]
#
# Parts: intro (the first step's reactants held, the camera pushing in through the solution while
# the title fades up), one part per step (the approved clip, its wrapper and master.json args,
# fitted into the step's slot by anim.py --slot), outro (the last step's final state held while
# the camera settles back). Every part is rendered by its own Blender run with --radical-sphere
# --env <spec> and --t0 = its first frame on the film clock, so the solution (film_env.py) is the
# same at a given film time whichever run draws it. Cuts: the intro ends on, and the outro starts
# from, exactly the neighbouring step's frame. Between two steps the camera glides sideways through
# the solution, so the cut falls on liquid alone; a DISSOLVE s cross-fade hides any last difference.
# Step labels ("3  Deactivation"), the activation cue beside them ("Δ heat" or "hν", from a step's
# "activation": "thermal" | "photo") and the intro title are burned in by ffmpeg.
#
# Writes <out>/<mech>.webm (VP9 + Opus), .mp4 (H.264 + AAC, faststart), .poster.webp, .vtt
# (narration cues timed to the parts) and <mech>.sheet.png (one frame per part). --preview renders
# stills only (the middle of every part plus the dissolve midpoint of every seam) and a sheet.
# Narration: <voice>/intro.wav, <clip>.wav, outro.wav, each placed at its part's start + 0.4 s (or the step's "lead"),
# mixed and loudness-normalised to -16 LUFS. A part's narration must end 0.3 s
# before its slot does; film.py reports any that does not.
# --revoice <dir>: new narration on the finished <dir>/<mech>.webm and .mp4 (their pictures copied untouched) plus a new .vtt; needs no frames.
import subprocess, sys, os, json, argparse, glob, re, time, wave, textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
FPS, DISSOLVE, LEAD = 30, 0.2, 0.4
FONT_DISPLAY = os.path.join(os.path.dirname(os.path.dirname(HERE)), "fonts", "space-grotesk-700.woff")
FONT_SERIF = r"C:\Windows\Fonts\pala.ttf"

ap = argparse.ArgumentParser()
ap.add_argument("spec"); ap.add_argument("--out", required=True)
ap.add_argument("--quality", default="draft", choices=["draft", "master"])
ap.add_argument("--preview", action="store_true"); ap.add_argument("--voice", default="")
ap.add_argument("--parts", default=""); ap.add_argument("--size", default=""); ap.add_argument("--samples", type=int, default=0)
ap.add_argument("--revoice", default="", help="folder with the finished .webm and .mp4: only replace their narration (from --voice) and write the .vtt")
ap.add_argument("--make-sapi", action="store_true", help="write placeholder SAPI narration wavs into --voice and stop")
A = ap.parse_args()
spec_path = os.path.abspath(A.spec); spec = json.load(open(spec_path, encoding="utf-8"))
mech = spec["mechanism"]; out = os.path.abspath(A.out); work = os.path.join(out, "_work"); os.makedirs(work, exist_ok=True)
W, H = map(int, (A.size or ("960x540" if A.preview else "1920x1080" if A.quality == "master" else "1280x720")).split("x"))
samples = A.samples or (24 if A.quality == "master" else 12)     # at 1080p 24 is within 56 dB of 96, at a quarter of the time
MASTER = {c["name"]: c for c in json.load(open(os.path.join(HERE, "clips", "master.json")))}

# ---- the parts on the film clock -------------------------------------------
steps = spec["steps"]
parts = [{"name": "intro", "kind": "intro", "clip": steps[0]["clip"], "hold": 0, **spec["intro"]}]
parts += [{"name": s["clip"], "kind": "step", "n": k + 1, **s} for k, s in enumerate(steps)]
parts += [{"name": "outro", "kind": "outro", "clip": steps[-1]["clip"], "hold": -1, **spec["outro"]}]
t = 0.0
for p in parts:
    p["start"] = t; p["f0"] = round(t * FPS); t += p["slot"]
for p, q in zip(parts, parts[1:] + [None]):
    p["tail"] = DISSOLVE if q else 0.0
    p["slot_f"] = (q["f0"] if q else round(t * FPS)) - p["f0"]       # whole frames on the film clock
    p["frames"] = p["slot_f"] + round(p["tail"] * FPS)
film_len = t
sel = [p for p in parts if not A.parts or p["name"] in A.parts.split(",")]

def wav_len(f):
    with wave.open(f) as w: return w.getnframes() / w.getframerate()

voice = os.path.abspath(A.voice) if A.voice else ""
if A.make_sapi:     # placeholder narration, for timing only (System.Speech, Microsoft David)
    os.makedirs(voice, exist_ok=True)
    for p in parts:
        if not p.get("text"): continue
        f = os.path.join(voice, ("intro" if p["kind"] == "intro" else "outro" if p["kind"] == "outro" else p["clip"]) + ".wav")
        ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "$s.SelectVoice('Microsoft David Desktop'); $s.SetOutputToWaveFile($env:WAVF); $s.Speak($env:TXT); $s.Dispose()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, env={**os.environ, "WAVF": f, "TXT": p.get("speak") or p["text"]})
        print("sapi", os.path.basename(f), round(wav_len(f), 2), "s")
    sys.exit(0)

def part_wav(p):
    if not voice: return None
    f = os.path.join(voice, ("intro" if p["kind"] == "intro" else "outro" if p["kind"] == "outro" else p["clip"]) + ".wav")
    return f if os.path.exists(f) else None

print("%-30s %6s %6s %6s %s" % ("part", "start", "slot", "voice", "fit"))
for p in parts:
    f = part_wav(p); d = wav_len(f) if f else None
    p["voice_s"] = d
    lead = p.setdefault("lead", LEAD)      # a step may hold its line back until the picture gets there
    ok = "" if d is None else ("ok" if lead + d <= p["slot"] - 0.3 else "TOO LONG: needs slot >= %.1f s" % (lead + d + 0.3))
    print("%-30s %6.1f %6.1f %6s %s" % (p["name"], p["start"], p["slot"], "" if d is None else "%.1f" % d, ok))

# ---- narration track and captions ---------------------------------------------
run = lambda *c: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *c], check=True)
T0 = sel[0]["f0"] / FPS; end = sel[-1]["start"] + sel[-1]["slot"] + sel[-1]["tail"] - T0; o = os.path.join(out, mech)
AUDIO = {".webm": ["-c:a", "libopus", "-b:a", "96k"], ".mp4": ["-c:a", "aac", "-b:a", "160k" if A.quality == "master" else "128k", "-movflags", "+faststart"]}
def narration(first):    # the part wavs as ffmpeg inputs (numbered from first) and the filter that mixes them into [a]
    wavs = [(p, part_wav(p)) for p in sel if part_wav(p)]; fl = []
    for n, (p, f) in enumerate(wavs):
        ms = round((p["start"] - T0 + p["lead"]) * 1000)
        fl.append("[%d:a]adelay=%d|%d,aformat=sample_rates=48000:channel_layouts=stereo[a%d]" % (first + n, ms, ms, n))
    if wavs:
        fl.append("%samix=inputs=%d:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,apad,atrim=0:%.3f[a]" % ("".join("[a%d]" % n for n in range(len(wavs))), len(wavs), end))
    else:
        fl.append("anullsrc=r=48000:cl=stereo,atrim=0:%.3f[a]" % end)
    return [x for _, f in wavs for x in ("-i", f)], ";".join(fl)
# WebVTT: each part's narration split into sentences, timed in proportion to their length
def ts(x): return "%02d:%02d:%06.3f" % (x // 3600, x % 3600 // 60, x % 60)
def write_vtt():
    cues = ["WEBVTT", ""]
    for p in sel:
        txt = (p.get("text") or "").strip()
        if not txt: continue
        a0 = p["start"] - T0 + p["lead"]; dur = p["voice_s"] or (p["slot"] - p["lead"] - 0.6)
        sents = [x for x in re.split(r"(?<=[.!?])\s+", txt) if x]; tot = sum(len(x) for x in sents); c = a0
        for x in sents:
            d = dur * len(x) / tot; cues += ["%s --> %s line:4%%" % (ts(c), ts(c + d)), textwrap.fill(x, 52, break_on_hyphens=False), ""]; c += d
    open(o + ".vtt", "w", encoding="utf-8").write("\n".join(cues))

if A.revoice:
    mute = [p["name"] for p in sel if not part_wav(p)]
    if mute or A.parts: sys.exit("--revoice needs --voice with a wav for every part (missing: %s) and no --parts" % ", ".join(mute))
    if os.path.abspath(A.revoice) == out: sys.exit("--revoice: --out must be another folder than the finished films'")
    wavs, af = narration(0); track = os.path.join(work, mech + ".narration.wav")
    run(*wavs, "-filter_complex", af, "-map", "[a]", "-c:a", "pcm_s16le", track)
    for ext in AUDIO: run("-i", os.path.join(A.revoice, mech + ext), "-i", track, "-map", "0:v", "-map", "1:a", "-c:v", "copy", *AUDIO[ext], o + ext)
    write_vtt()
    for ext in (".webm", ".mp4", ".vtt"): print(ext, os.path.getsize(o + ext), "bytes")
    sys.exit(0)

# ---- Blender ------------------------------------------------------------------
def blender(p, base, still=None):
    m = MASTER[p["clip"]]
    cmd = [BLENDER, "-b", "--python-exit-code", "1", "-P", os.path.join(HERE, m["wrapper"]), "--",
           "--clip", os.path.join(HERE, "clips", p["clip"] + ".anim.json"), "--out", base,
           "--width", str(W), "--height", str(H), "--samples", str(samples), "--quality", A.quality,
           "--radical-sphere", "--env", spec_path, "--t0", str(p["f0"]), "--part", p["kind"],
           "--slot", "%.4f" % (p["slot_f"] / FPS), "--tail", "%.4f" % p["tail"], *m.get("args", [])]
    if p.get("activation"): cmd += ["--activation", p["activation"]]
    if "hold" in p: cmd += ["--hold-state", str(p["hold"])]
    if still is not None: cmd += ["--still", str(still)]
    t0 = time.time()
    r = subprocess.run(cmd, env={**os.environ, **m.get("env", {})}, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-4000:], r.stderr[-4000:]); sys.exit("Blender failed on " + p["name"])
    return time.time() - t0

def sheet(images, labels, path, cols=4):
    from PIL import Image, ImageDraw
    if not images: return
    ims = [Image.open(f).convert("RGB") for f in images]; w, h = ims[0].size; w2, h2 = w // 2, h // 2
    rows = (len(ims) + cols - 1) // cols; S = Image.new("RGB", (w2 * cols, (h2 + 18) * rows), (12, 14, 20)); d = ImageDraw.Draw(S)
    for n, (im, lb) in enumerate(zip(ims, labels)):
        x, y = (n % cols) * w2, (n // cols) * (h2 + 18)
        S.paste(im.resize((w2, h2)), (x, y + 18)); d.text((x + 4, y + 3), lb, fill=(220, 225, 235))
    S.save(path); print("sheet", path)

if A.preview:
    shots, labels = [], []
    for k, p in enumerate(sel):
        base = os.path.join(work, "still_" + p["name"]); fr = p["slot_f"] // 2
        dt = blender(p, base, fr); shots.append(base + "_still.png"); labels.append("%s  frame %d (film %.2f s)  %.0f s" % (p["name"], fr, (p["f0"] + fr) / FPS, dt))
        print(labels[-1], flush=True)
    for p, q in zip(sel, sel[1:]):
        if q["f0"] != p["f0"] + p["slot_f"]: continue
        mid = round(p["tail"] * FPS) // 2
        a_, b_ = os.path.join(work, "seam_%s_out" % p["name"]), os.path.join(work, "seam_%s_in" % q["name"])
        blender(p, a_, p["slot_f"] + mid); blender(q, b_, mid)
        from PIL import Image
        Image.blend(Image.open(a_ + "_still.png").convert("RGB"), Image.open(b_ + "_still.png").convert("RGB"), 0.5).save(a_ + "_mix.png")
        shots += [a_ + "_still.png", b_ + "_still.png", a_ + "_mix.png"]
        labels += ["seam %s -> out (film %.2f s)" % (p["name"], (q["f0"] + mid) / FPS), "seam -> %s in" % q["name"], "seam dissolve 50/50"]
    sheet(shots, labels, os.path.join(out, mech + ".preview_sheet.png"), cols=3)
    sys.exit(0)

timing = []
for p in sel:
    base = os.path.join(work, p["name"]); fdir = base + "_frames"
    if len(glob.glob(os.path.join(fdir, "*.png"))) == p["frames"]:
        print("have", p["name"]); continue
    for f in glob.glob(os.path.join(fdir, "*.png")): os.remove(f)
    dt = blender(p, base); n = len(glob.glob(os.path.join(fdir, "*.png")))
    timing.append((p["name"], n, dt)); print("rendered %-28s %4d frames %6.0f s  %.2f s/frame" % (p["name"], n, dt, dt / max(1, n)), flush=True)
    assert n == p["frames"], "%s: %d frames, expected %d" % (p["name"], n, p["frames"])

# ---- compose: dissolves, labels, title, narration ------------------------------
def esc(s): return s.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
inputs, fl = [], []
for k, p in enumerate(sel):
    inputs += ["-framerate", str(FPS), "-i", os.path.join(work, p["name"] + "_frames", "%04d.png")]
v = "[0:v]"
for k, p in enumerate(sel[1:], 1):
    fl.append("%s[%d:v]xfade=transition=fade:duration=%.3f:offset=%.4f[x%d]" % (v, k, DISSOLVE, p["start"] - T0, k)); v = "[x%d]" % k
draws = []
disp_ttf = os.path.join(work, "space-grotesk-700.ttf")     # this ffmpeg's drawtext crashes on .woff: unwrap it once
if not os.path.exists(disp_ttf) and os.path.exists(FONT_DISPLAY):
    from fontTools.ttLib import TTFont
    f_ = TTFont(FONT_DISPLAY); f_.flavor = None; f_.save(disp_ttf)
disp = esc(disp_ttf if os.path.exists(disp_ttf) else r"C:\Windows\Fonts\palab.ttf"); serif = esc(FONT_SERIF)
def fade(a0, a1, b0, b1, peak):    # alpha: 0 -> peak over [a0, a1], hold, -> 0 over [b0, b1]
    return ("'%g*if(lt(t,%.3f),0,if(lt(t,%.3f),(t-%.3f)/%.3f,if(lt(t,%.3f),1,if(lt(t,%.3f),(%.3f-t)/%.3f,0))))'"
            % (peak, a0, a1, a0, a1 - a0, b0, b1, b1, b1 - b0))
for p in sel:
    s, e = p["start"] - T0, p["start"] - T0 + p["slot"]
    if p["kind"] == "step":
        al = fade(s + 0.5, s + 1.1, e - 0.6, e, 0.92)
        fs = round(H * 0.041)
        draws.append("drawtext=fontfile='%s':text='%d':fontsize=%d:fontcolor=white:alpha=%s:x=%d:y=%d:y_align=baseline:shadowcolor=black@0.45:shadowx=1:shadowy=1"
                     % (disp, p["n"], fs, al, round(W * 0.05), round(H * 0.92)))
        draws.append("drawtext=fontfile='%s':text='%s':fontsize=%d:fontcolor=white:alpha=%s:x=%d:y=%d:y_align=baseline:shadowcolor=black@0.45:shadowx=1:shadowy=1"
                     % (serif, esc(p["label"]), round(fs * 1.08), al, round(W * 0.05 + fs * 1.5), round(H * 0.92)))
        if p.get("activation"):            # the cue a chemist writes over the reaction arrow; gone once the bond has broken
            snap = json.load(open(os.path.join(work, p["name"] + ".meta.json")))["snap_s"]
            cue, col = {"thermal": ("Δ heat", "0xffb36b"), "photo": ("hν", "0x9dffc0")}[p["activation"]]
            from PIL import ImageFont
            x0 = W * 0.05 + fs * 1.5 + ImageFont.truetype(FONT_SERIF, round(fs * 1.08)).getlength(p["label"]) + fs * 1.1
            draws.append("drawtext=fontfile='%s':text='%s':fontsize=%d:fontcolor=%s:alpha=%s:x=%d:y=%d:y_align=baseline:shadowcolor=black@0.45:shadowx=1:shadowy=1"
                         % (serif, cue, round(fs * 1.08), col, fade(s + 1.2, s + 2.0, s + snap + 0.8, s + snap + 1.8, 0.95), round(x0), round(H * 0.92)))
    if p["kind"] == "intro" and spec.get("title"):
        al = fade(s + 0.7, s + 1.5, s + 0.48 * p["slot"], s + 0.48 * p["slot"] + 0.8, 0.95)     # gone before the molecules fill the frame
        draws.append("drawtext=fontfile='%s':text='%s':fontsize=%d:fontcolor=white:alpha=%s:x=(w-text_w)/2:y=h*0.80:shadowcolor=black@0.5:shadowx=2:shadowy=2"
                     % (disp, esc(spec["title"]), round(H * 0.052), al))
if sel[-1]["kind"] == "outro": draws.append("fade=t=out:st=%.3f:d=1.2" % (end - 1.2))
if sel[0]["kind"] == "intro": draws.append("fade=t=in:st=0:d=0.8")
grain = spec.get("look", {}).get("grain", 0)       # opt-in: strength 3 cost +8 % VP9 size on the ATRP draft, 6 cost +109 %
if grain: draws.append("noise=alls=%g:allf=t" % grain)
fl.append("%s%s[v]" % (v, ",".join(draws) or "null"))
wavs, af = narration(len(sel)); inputs += wavs; fl.append(af)
inter = os.path.join(work, mech + ".inter.mkv")
run(*inputs, "-filter_complex", ";".join(fl), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "12", "-preset", "veryfast",
    "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", inter)
if A.quality == "master":
    log = o + ".vp9log"
    for ps in ("1", "2"):
        run("-i", inter, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "28", "-row-mt", "1", "-deadline", "good", "-cpu-used", "1",
            "-pass", ps, "-passlogfile", log, *(["-an", "-f", "null", "NUL"] if ps == "1" else [*AUDIO[".webm"], o + ".webm"]))
    run("-i", inter, "-c:v", "libx264", "-crf", "20", "-preset", "slower", "-pix_fmt", "yuv420p", *AUDIO[".mp4"], o + ".mp4")
else:
    run("-i", inter, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-row-mt", "1", "-deadline", "good", "-cpu-used", "4",
        *AUDIO[".webm"], o + ".webm")
    run("-i", inter, "-c:v", "libx264", "-crf", "23", "-preset", "medium", "-pix_fmt", "yuv420p", *AUDIO[".mp4"], o + ".mp4")
last = sel[-1]
run("-ss", "%.3f" % max(0.0, end - (2.0 if last["kind"] == "outro" else 0.5)), "-i", inter, "-frames:v", "1", "-c:v", "libwebp", "-quality", "86", o + ".poster.webp")

write_vtt()
frames = [os.path.join(work, p["name"] + "_frames", "%04d.png" % (p["slot_f"] // 2)) for p in sel]
sheet(frames, ["%s (film %.1f s)" % (p["name"], (p["f0"] + p["slot_f"] // 2) / FPS) for p in sel], o + ".sheet.png")
for ext in (".webm", ".mp4", ".poster.webp", ".vtt"): print(ext, round(os.path.getsize(o + ext) / 1024), "KB")
for n, k, dt in timing: print("timing %-28s %.2f s/frame" % (n, dt / max(1, k)))
