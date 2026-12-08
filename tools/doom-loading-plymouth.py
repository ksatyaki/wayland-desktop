#!/usr/bin/env python3
"""Render the DOOM loading boot splash (a Plymouth script theme) into boot/plymouth/doom-loading/.

The modern DOOM games' loading indicator, drawn from scratch here: a point-down pentagram traced one stroke at a
time inside a broken ring of fire, each new stroke a white-hot streak that overshoots the ring and cools to
orange, then the star burns out and is traced again. "LOADING" sits to its left in the bottom-right corner of a
black screen. The same red-orange fire in every game, so there is one palette, not one per desktop theme.

usage: doom-loading-plymouth.py OUTDIR [--font FILE] [--preview PREVIEW.webp]
Needs Python with Pillow and numpy. Sizes are for a 1600 px tall screen; the script scales once at start-up.
"""
import argparse, math, os, random, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REF_H = 1600
R = 76                # ring radius; the star's points touch it
BOX = 340             # square frame, room for the overshooting streak and the glow
FPS = 25
CYCLE = 3.0           # seconds per trace-hold-burn-out loop
FRAMES = round(FPS * CYCLE)
SS = 3                # supersampling
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_FONT = os.path.expanduser("~/.fonts/cormorant/Cormorant-Medium.otf")

# heat ramp, sampled from the in-game indicator: deep red glow, orange body, yellow-white core
RAMP = [(0.00, "000000"), (0.10, "3a0000"), (0.25, "7a0800"), (0.45, "c02800"),
        (0.65, "e85a00"), (0.82, "ff9a20"), (1.00, "ffd450"), (1.30, "fff0a8")]

# point-down pentagram, vertex k at 180 + 72k degrees clockwise from the top (k = 0 is the bottom point).
# Traced unicursally: upper right -> bottom -> upper left -> right -> left -> upper right
PATH = [3, 0, 2, 4, 1, 3]
T_FIRST, T_STEP, T_TRACE = 0.10, 0.36, 0.20   # stroke e starts at T_FIRST + e*T_STEP and takes T_TRACE
T_FADE0, T_FADE1 = 2.45, 2.9                  # the star burns out between these


def vertex(k):
    a = math.radians(180 + 72 * k)
    return np.array([math.sin(a), -math.cos(a)]) * R


def ramp(e):
    xs = np.array([x for x, _ in RAMP], np.float32)
    out = np.zeros(e.shape + (3,), np.float32)
    for ch in range(3):
        ys = np.array([int(h[2 * ch:2 * ch + 2], 16) / 255 for _, h in RAMP], np.float32)
        out[..., ch] = np.interp(e, xs, ys)
    return out


def ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 2


class Canvas:
    def __init__(self):
        self.S = BOX * SS
        self.c = self.S / 2

    def P(self, v):
        return (self.c + v[0] * SS, self.c + v[1] * SS)

    def new(self):
        return Image.new("L", (self.S, self.S), 0)

    def line(self, m, a, b, w, val=1.0, taper=False):
        d = ImageDraw.Draw(m)
        a, b = np.array(a, float), np.array(b, float)
        if not taper:
            d.line([self.P(a), self.P(b)], fill=int(255 * val), width=max(1, round(w * SS)))
            return
        # streak: full width at the head (b), a needle at the tail (a)
        L = np.linalg.norm(b - a)
        if L < 1e-3:
            return
        u = (b - a) / L
        n = np.array([-u[1], u[0]])
        pts = [a, b + n * w / 2, b + u * w * 1.5, b - n * w / 2]
        d.polygon([self.P(p) for p in pts], fill=int(255 * val))

    def arc(self, m, r, a0, a1, w, val):
        rr = r * SS
        bb = [self.c - rr, self.c - rr, self.c + rr, self.c + rr]
        # PIL angles: degrees clockwise from 3 o'clock
        ImageDraw.Draw(m).arc(bb, a0 - 90, a1 - 90, fill=int(255 * val), width=max(1, round(w * SS)))


def f32(m, r=0):
    if r:
        m = m.filter(ImageFilter.GaussianBlur(r * SS))
    return np.asarray(m, dtype=np.float32) / 255.0


def ring_arcs(seed=13):
    """Broken ring: arcs of uneven length with uneven gaps, as the game draws it. One 72-degree sector repeated
    five times (like the star), so turning the ring by 72 degrees per loop wraps without a jump."""
    rnd = random.Random(seed)
    sector, a = [], 0.0
    while True:
        ln = rnd.uniform(20, 44)
        if a + ln > 64:
            ln = 64 - a
        sector.append((a, a + ln))
        a += ln + rnd.uniform(6, 13)
        if a >= 60:
            break
    arcs = []
    for k in range(5):
        for a0, a1 in sector:
            arcs.append((a0 + 72 * k, a1 + 72 * k, rnd.uniform(0.45, 1.0), rnd.choice((1, 2, 3)), rnd.uniform(0, 6.28)))
    return arcs


def frame(t, cv, arcs):
    """Heat field for time t (seconds into the loop)."""
    star, hot, streak, ring = cv.new(), cv.new(), cv.new(), cv.new()
    burn = 1 - ease((t - T_FADE0) / (T_FADE1 - T_FADE0)) if t > T_FADE0 else 1.0
    for e in range(5):
        a, b = vertex(PATH[e]), vertex(PATH[e + 1])
        t0 = T_FIRST + e * T_STEP
        if t < t0:
            continue
        age = t - t0
        d = b - a
        # the streak: a white-hot bar that shoots along the stroke as it is drawn and reaches 30 % out past
        # whichever end is higher on screen (out through the ring), holds, then shrinks away
        x = ease(age / T_TRACE)
        cv.line(star, a, a + d * x, 2.4, 0.85 * burn)
        heat = math.exp(-max(0.0, age - T_TRACE) / 0.5) * burn
        if heat > 0.02:
            cv.line(hot, a, a + d * x, 3.2, heat)
        if age < 0.60:
            u0 = -0.30 if a[1] < b[1] else 0.0                 # overshoot behind the start ...
            u1 = 1.30 if b[1] <= a[1] else 1.0                 # ... or past the end
            head = u0 + (u1 - u0) * ease(age / T_TRACE)
            tail = u0 + (u1 - u0) * ease((age - 0.40) / 0.20) if age > 0.40 else u0
            fade = 1.0 - 0.6 * ease((age - 0.40) / 0.20)
            if head - tail > 0.02:
                cv.line(streak, a + d * tail, a + d * head, 6.0, fade)
    spin = 72 * t / CYCLE                               # the ring repeats every 72 degrees, so the loop is seamless
    for a0, a1, v, k, ph in arcs:
        flick = 0.7 + 0.3 * math.sin(2 * math.pi * t / CYCLE * k + ph)   # whole cycles per loop: seamless
        cv.arc(ring, R + 3, a0 + spin, a1 + spin, 4.6, v * flick)
    S, H, K, G = f32(star), f32(hot), f32(streak), f32(ring)
    e = (S * 0.50 + f32(star, 1.5) * 0.40 + f32(star, 5) * 0.50
         + H * 0.35 + f32(hot, 2) * 0.30
         + K * 0.95 + f32(streak, 2.5) * 0.55 + f32(streak, 9) * 0.55
         + G * 0.62 + f32(ring, 2) * 0.50 + f32(ring, 7) * 0.65)
    # the deep red halo the whole sign sits in
    haze = Image.fromarray(np.clip(e * 160, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(17 * SS))
    e = e + np.asarray(haze, dtype=np.float32) / 160.0 * 1.25
    return e


def render_frames(outdir):
    cv, arcs = Canvas(), ring_arcs()
    n = FRAMES
    for i in range(n):
        t = i / FPS
        e = frame(t, cv, arcs)
        rgb = ramp(e)
        im = Image.fromarray((rgb * 255 + 0.5).astype(np.uint8), "RGB").resize((BOX, BOX), Image.LANCZOS)
        im.save(f"{outdir}/loader-{i}.png", optimize=True)
    return n


def text_png(outdir, font, word, name, size=54, track=0.06):
    ft = ImageFont.truetype(font, size * SS)
    sp = size * SS * track
    widths = [ft.getlength(ch) for ch in word]
    W = int(sum(widths) + sp * (len(word) - 1)) + 40 * SS
    asc, desc = ft.getmetrics()
    m = Image.new("L", (W, asc + desc + 20 * SS), 0)
    d, x = ImageDraw.Draw(m), 20 * SS
    for ch, w in zip(word, widths):
        d.text((x, 10 * SS), ch, font=ft, fill=255)
        x += w + sp
    m = m.crop(m.getbbox())
    m = m.resize((round(m.width / SS), round(m.height / SS)), Image.LANCZOS)
    pad = 12
    full = Image.new("L", (m.width + 2 * pad, m.height + 2 * pad), 0)
    full.paste(m, (pad, pad))
    # off-white letters with a soft grey bloom, like the game's
    a = np.asarray(full, dtype=np.float32) / 255
    bloom = np.asarray(full.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255 * 0.35
    alpha = np.clip(a + bloom * (1 - a), 0, 1)
    out = np.zeros(a.shape + (4,), np.uint8)
    out[..., :3] = 236
    out[..., 3] = (alpha * 255).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(f"{outdir}/{name}.png", optimize=True)


def entry_png(outdir, w=520, h=48):
    """Passphrase field: a thin ember-red frame."""
    S = SS
    m = Image.new("L", (w * S, h * S), 0)
    ImageDraw.Draw(m).rectangle([S, S, w * S - S - 1, h * S - S - 1], outline=255, width=2 * S)
    m = m.resize((w, h), Image.LANCZOS)
    e = f32(m) * 0.7 + np.asarray(m.filter(ImageFilter.GaussianBlur(4)), dtype=np.float32) / 255 * 0.5
    rgb = ramp(e)
    out = np.dstack([rgb, np.clip(e * 1.6, 0, 1)])
    Image.fromarray((out * 255).astype(np.uint8), "RGBA").save(f"{outdir}/entry.png", optimize=True)
    b = Image.new("L", (14 * S, 14 * S), 0)
    ImageDraw.Draw(b).ellipse([0, 0, 14 * S - 1, 14 * S - 1], fill=255)
    b = b.resize((14, 14), Image.LANCZOS)
    Image.merge("RGBA", (*Image.new("RGB", (14, 14), "#ffd27a").split(), b)).save(f"{outdir}/bullet.png")


def build(outdir, font):
    if os.path.isdir(outdir):
        for f in os.listdir(outdir):
            if f.startswith("loader-") and f.endswith(".png"):
                os.remove(os.path.join(outdir, f))
    os.makedirs(outdir, exist_ok=True)
    n = render_frames(outdir)
    text_png(outdir, font, "LOADING", "text-boot")
    text_png(outdir, font, "SHUTTING DOWN", "text-shutdown")
    text_png(outdir, font, "RESTARTING", "text-reboot")
    entry_png(outdir)
    body = open(os.path.join(HERE, "..", "boot", "plymouth", "doom-loading.script.in")).read()
    with open(f"{outdir}/doom-loading.script", "w") as f:
        f.write("# DOOM loading boot splash. Generated by tools/doom-loading-plymouth.py from "
                "boot/plymouth/doom-loading.script.in; edit those.\n")
        f.write(f"FRAMES = {n};\nFPS = {FPS};\nREF_H = {REF_H};\nRING_R = {R};\n\n")
        f.write(body)
    with open(f"{outdir}/doom-loading.plymouth", "w") as f:
        f.write("""[Plymouth Theme]
Name=DOOM Loading
Description=A pentagram traced in fire inside a broken ring, LOADING in the corner
ModuleName=script

[script]
ImageDir=/usr/share/plymouth/themes/doom-loading
ScriptFile=/usr/share/plymouth/themes/doom-loading/doom-loading.script
""")
    return n


def preview(outdir, path, n, width=1280):
    """A 16:10 screen with the loader where the script puts it (same maths as doom-loading.script.in)."""
    H = width * 10 // 16
    s = H / REF_H
    frames = [Image.open(f"{outdir}/loader-{i}.png").convert("RGB") for i in range(n)]
    text = Image.open(f"{outdir}/text-boot.png").convert("RGBA")
    lw = round(BOX * s)
    text = text.resize((round(text.width * s), round(text.height * s)), Image.LANCZOS)
    cx, cy = width - 190 * s, H - 170 * s
    out = []
    for fr in frames:
        im = Image.new("RGB", (width, H), "black")
        im.paste(fr.resize((lw, lw), Image.LANCZOS), (round(cx - lw / 2), round(cy - lw / 2)))
        im.paste(text, (round(cx - (R + 46) * s - text.width), round(cy - text.height / 2)), text)
        out.append(im)
    out[0].save(path, save_all=True, append_images=out[1:], duration=int(1000 / FPS), loop=0, quality=85)
    # the bottom-right corner alone, for the README
    box = (width - 640, H - 280, width, H)
    corner = [o.crop(box) for o in out]
    corner[0].save(os.path.splitext(path)[0] + "-corner.webp", save_all=True, append_images=corner[1:],
                   duration=int(1000 / FPS), loop=0, quality=85)
    # close-ups at the screenshots' moments: the V with its streak, and the whole star
    strip = Image.new("RGB", (BOX * 4, BOX), "black")
    for j, t in enumerate((0.36, 0.60, 1.70, 2.2)):
        strip.paste(frames[round(t * FPS)], (j * BOX, 0))
    strip.save(os.path.splitext(path)[0] + "-frames.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("outdir")
    ap.add_argument("--font", default=DEFAULT_FONT)
    ap.add_argument("--preview")
    a = ap.parse_args()
    n = build(a.outdir, a.font)
    if a.preview:
        preview(a.outdir, a.preview, n)
