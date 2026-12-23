# Wear on a used fume hood, painted as two textures 64 x 32 scene units: the bench (x, y from -20 to 12) and the back liner (x, height above the bench)
import numpy as np
W, H = 2048, 1024
def noise(q, beta, w=W, h=H):              # cloudy 1/f noise, zero mean, unit spread
    k = np.hypot(np.fft.fftfreq(h)[:, None] * h, np.fft.rfftfreq(w)[None] * w / 2); k[0, 0] = 1; F = np.fft.rfft2(q.normal(size=(h, w))) * k ** -beta; F[0, 0] = 0; a = np.fft.irfft2(F, (h, w)); return a / a.std()
def paint(kind, out):
    q = np.random.default_rng(12 if kind == "bench" else 31); X, Y = np.meshgrid(np.linspace(-32, 32, W), np.linspace(-20, 12, H) if kind == "bench" else np.linspace(0, 32, H)); n1, n2, n3 = noise(q, 1.5), noise(q, 1.5), noise(q, .9); s = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
    C = np.ones((H, W, 3)) * ((.034, .034, .036) if kind == "bench" else (.275, .268, .238))
    def lay(col, a): nonlocal C; a = np.clip(a, 0, 1)[..., None]; C = C * (1 - a) + np.array(col) * a
    def bloom(x, y, r, body, rim, a, ar, sx=1.0, warp=.30):      # a spill that dried: ragged edge, a tide line where the solids collected, a faint halo soaked outward
        d = np.hypot((X - x) / sx, Y - y) / r * (1 + warp * n1 * .6 + warp * .45 * n2 + .035 * n3)
        lay(body, a * (.55 + .30 * n2 + .12 * n3) * (1 - s(d, .72, 1.06))); lay(rim, ar * np.exp(-((d - .97) / .055) ** 2) * (.65 + .35 * n2)); lay(rim, ar * .45 * np.exp(-((d - .70) / .05) ** 2) * s(n1, -.2, 1)); lay(body, a * .30 * (1 - s(d, .95, 1.75)))
    if kind == "bench":
        lay((.115, .078, .046), .34 * s(n1 + .35 * n3, -.5, 1.6)); lay((.16, .125, .085), .26 * s(n2 + .3 * n3, .1, 2.0))      # the brown film that never quite wipes off
        w = noise(q, 1.1, W, H); lay((.15, .12, .09), .16 * s(np.roll(w, 40, 1) * .5 + np.sin(X * .7 + Y * 2.6 + 1.5 * n1) * .8, .5, 1.6))      # wipe marks
        for x, y, r, c, e, a, ar in ((-6.5, -5.2, 2.7, (.13, .070, .032), (.060, .026, .010), .62, .75), (-2.6, -8.2, 1.5, (.17, .105, .055), (.085, .040, .016), .5, .6), (8.3, -5.4, 2.3, (.19, .15, .10), (.095, .055, .026), .5, .6), (14.2, -4.2, 2.1, (.165, .070, .024), (.090, .028, .008), .62, .8), (12.6, 1.8, 2.8, (.13, .085, .05), (.07, .034, .014), .5, .55), (-9.6, 1.6, 2.4, (.15, .062, .022), (.085, .026, .008), .55, .7), (-11.4, -7.6, 1.8, (.15, .10, .06), (.07, .035, .015), .5, .55), (3.4, -9.6, 1.9, (.12, .068, .032), (.06, .027, .011), .5, .6), (-1.5, 2.6, 2.6, (.12, .08, .05), (.06, .03, .013), .45, .5), (18.6, -8.0, 2.6, (.13, .08, .045), (.065, .03, .012), .5, .6), (-19.5, -8.6, 2.4, (.14, .07, .03), (.07, .028, .01), .5, .6)): bloom(x, y, r, c, e, a * 1.1, min(1, ar * 1.35), 1.25, .15)
        for x, y, r in ((-3.4, .9, 1.75), (11.4, -2.6, 1.9), (6.4, -8.0, 1.3)): d = np.hypot(X - x, Y - y) / r * (1 + .012 * n3 + .010 * n1); lay((.17, .115, .065), .60 * np.exp(-((d - 1) / .040) ** 2) * s(n2, -1.1, .6))      # rings left by wet glassware
        for _ in range(150): x, y, r = q.uniform(-26, 26), q.uniform(-12, 8), .05 + .20 * q.random() ** 3; d = np.hypot(X - x, Y - y) / r * (1 + .15 * n3); lay([(.15, .08, .035), (.20, .165, .12), (.07, .028, .010)][q.integers(3)], q.uniform(.35, .8) * (1 - s(d, .7, 1.15)))      # spatter
    else:
        lay((.20, .145, .082), .62 * s(n1 + .35 * n3 + (7 - Y) * .09, -.3, 1.9)); lay((.20, .13, .065), .40 * np.exp(-Y / 2.6) * (.75 + .3 * n2))      # yellowed film, worst near the bench
        for x, y, r, c, e, a, ar, bleach in ((-9.4, 6.8, 2.5, (.150, .070, .025), (.085, .032, .010), .75, .75, 1), (-1.6, 4.4, 2.0, (.19, .105, .040), (.105, .045, .015), .66, .65, 0), (4.6, 7.6, 2.9, (.17, .075, .025), (.095, .034, .010), .68, .70, 1), (10.6, 15.2, 2.0, (.20, .12, .05), (.12, .055, .02), .55, .55, 0), (16.4, 5.6, 2.4, (.155, .066, .022), (.090, .030, .009), .72, .75, 1), (-3.4, 14.8, 2.2, (.21, .135, .06), (.125, .06, .022), .5, .5, 0), (-16.2, 13.6, 2.6, (.18, .09, .035), (.10, .04, .013), .6, .6, 1), (13.4, 9.6, 1.3, (.12, .05, .017), (.07, .022, .007), .7, .7, 1), (-20.6, 5.0, 2.2, (.19, .10, .04), (.10, .04, .015), .6, .6, 0)):
            if bleach: d = np.hypot(X - x, Y - y) / (r * 1.32) * (1 + .18 * n1 + .14 * n2 + .03 * n3); lay((.50, .49, .44), .50 * np.exp(-((d - 1) / .16) ** 2) * s(n2, -1.4, .6))      # acid strips the liner pale round the burn
            bloom(x, y, r, c, e, a, ar, 1.0, .36)
            for _ in range(4):             # runs
                x0 = x + q.uniform(-.65, .65) * r; L = q.uniform(1.5, 4.5); w_ = q.uniform(.06, .16); xx = X - x0 - .10 * np.sin(Y * 1.3 + x0) - .05 * n1; t = (y - Y) / L; lay(c, .62 * np.exp(-(xx / w_) ** 2) * (t > .1) * (1 - s(t, .55, 1.0))); lay(e, .6 * np.exp(-((xx / .15) ** 2 + ((Y - (y - .8 * L)) / .22) ** 2)))
        for x in (-14.7, -12.3, 7.8, 10.2):
            for z in (2.6, 11.6, 14.9): lay((.17, .060, .016), .7 * np.exp(-np.hypot(X - x, Y - z) ** 2 / .16)); lay((.18, .070, .020), .55 * np.exp(-((X - x - .03 * n1) / .13) ** 2) * (Y < z) * np.exp(-(z - Y) / 1.5))      # rust weeping from the screws
        lay((.16, .062, .018), .55 * np.exp(-np.abs(Y - 13.6) / .30) * s(n1, -.6, 1)); lay((.16, .062, .018), .45 * (Y < 12.8) * np.exp(-(12.8 - Y) / .9) * s(n2, .2, 1.4))      # and from the slot
    C = np.clip(C * (1 + .035 * n3[..., None]), 0, 1); S_ = np.where(C < .0031308, C * 12.92, 1.055 * np.maximum(C, 1e-6) ** (1 / 2.4) - .055)
    import bpy; im = bpy.data.images.new("t", W, H); im.pixels.foreach_set(np.dstack([S_[::-1], np.ones((H, W))]).astype(np.float32).ravel()); im.filepath_raw = out; im.file_format = "PNG"; im.save()      # Blender stores rows bottom-up: row 0 of S_ becomes the top of the file, v = 0 in Unreal
