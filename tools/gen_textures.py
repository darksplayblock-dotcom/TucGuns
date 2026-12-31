#!/usr/bin/env python3
"""Текстуры: атлас материалов, вспышка выстрела, прицелы, иконка мода."""
import math, os
import numpy as np
from PIL import Image, ImageDraw
from gen_models import MATERIALS

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TEX = os.path.join(ROOT, "src/main/resources/assets/tacguns/textures")
rng = np.random.default_rng(7)

# цвет, зерно, "царапины", цвет кромки
STYLE = {
    "gunmetal": ((52, 55, 62), 5, 14, (102, 108, 118)),
    "black": ((34, 35, 38), 4, 5, (68, 70, 76)),
    "steel": ((112, 116, 124), 6, 22, (175, 180, 188)),
    "chrome": ((168, 171, 178), 4, 26, (232, 235, 240)),
    "wood": ((132, 70, 32), 5, 0, (178, 106, 56)),
    "darkwood": ((86, 45, 24), 4, 0, (126, 72, 40)),
    "tan": ((158, 133, 94), 5, 6, (196, 172, 130)),
    "olive": ((86, 94, 58), 4, 5, (124, 132, 90)),
    "brass": ((192, 152, 62), 6, 16, (244, 212, 120)),
    "copper": ((180, 104, 62), 5, 10, (232, 156, 108)),
    "red": ((150, 30, 28), 5, 4, (204, 64, 52)),
    "lens": ((40, 70, 120), 2, 0, (130, 180, 235)),
    "white": ((225, 228, 225), 3, 0, (250, 250, 250)),
    "rubber": ((24, 25, 27), 9, 0, (44, 46, 50)),
    "glow": ((255, 40, 30), 0, 0, (255, 90, 70)),
    "lead": ((100, 100, 106), 7, 8, (146, 146, 154)),
}


def strip_tex(name, w=256, h=64):
    base, grain, scratches, edge = STYLE[name]
    img = np.zeros((h, w, 3), float)
    split = int(h * 0.75)
    img[:split] = base
    img[split:] = edge
    if name != "glow":
        shade = np.linspace(1.16, 0.86, split)[::-1]
        img[:split] *= shade[:, None, None]
    img += rng.normal(0, grain, (h, w))[:, :, None]
    if "wood" in name:
        x = np.arange(w)
        for y in range(h):
            wav = np.sin(y * 0.55 + 2.2 * np.sin(x * 0.035 + y * 0.09) + x * 0.012)
            fine = np.sin(y * 1.9 + 1.3 * np.sin(x * 0.08))
            img[y] *= (1 + 0.17 * wav + 0.07 * fine)[:, None]
    for _ in range(scratches):
        y, x0, ln = rng.integers(0, h), rng.integers(0, w), rng.integers(3, 18)
        img[y, x0:x0 + ln] += rng.uniform(8, 28)
    return np.clip(img, 0, 255).astype(np.uint8)


def atlas():
    a = np.concatenate([strip_tex(n) for n in MATERIALS], axis=0)
    Image.fromarray(a).convert("RGBA").save(os.path.join(TEX, "misc/atlas.png"))


def flash():
    n = 128
    y, x = np.mgrid[0:n, 0:n]
    dx, dy = (x - n / 2) / (n / 2), (y - n / 2) / (n / 2)
    r, a = np.hypot(dx, dy), np.arctan2(dy, dx)
    rays = 0.45 + 0.35 * np.abs(np.cos(a * 3)) ** 6 + 0.2 * np.abs(np.cos(a * 5 + 1)) ** 10
    i = np.clip(1 - r / rays, 0, 1) ** 0.8
    core = np.clip(1 - r / 0.3, 0, 1)
    img = np.zeros((n, n, 4), np.uint8)
    img[..., 0] = np.clip(255 * (i * 1.4 + core), 0, 255)
    img[..., 1] = np.clip(255 * (i * 0.85 + core), 0, 255)
    img[..., 2] = np.clip(255 * (i * 0.25 + core * 0.8), 0, 255)
    img[..., 3] = np.clip(255 * (i * 1.6 + core), 0, 255)
    Image.fromarray(img).save(os.path.join(TEX, "misc/flash.png"))
    Image.new("RGBA", (4, 4), (255, 255, 255, 255)).save(os.path.join(TEX, "misc/white.png"))


def scope(name, kind):
    n = 512
    img = Image.new("RGBA", (n, n), (0, 0, 0, 255))
    y, x = np.mgrid[0:n, 0:n]
    r = np.hypot(x - n / 2, y - n / 2) / (n / 2)
    arr = np.array(img)
    alpha = np.clip((r - 0.80) / 0.16, 0, 1) * 255
    arr[..., 3] = alpha.astype(np.uint8)
    img = Image.fromarray(arr)
    d = ImageDraw.Draw(img)
    c, k = n // 2, (0, 0, 0, 255)
    if kind == "mil":
        d.line([(20, c), (n - 20, c)], fill=k, width=2)
        d.line([(c, 20), (c, n - 20)], fill=k, width=2)
        for a, b in ((20, 130), (n - 130, n - 20)):
            d.line([(a, c), (b, c)], fill=k, width=8)
        d.line([(c, n - 130), (c, n - 20)], fill=k, width=8)
        for i in range(1, 6):
            for s in (-1, 1):
                d.ellipse([c + s * i * 20 - 3, c - 3, c + s * i * 20 + 3, c + 3], fill=k)
                d.ellipse([c - 3, c + s * i * 20 - 3, c + 3, c + s * i * 20 + 3], fill=k)
        d.ellipse([c - 2, c - 2, c + 2, c + 2], fill=(220, 20, 20, 255))
    else:  # ПСО-1
        for i, off in enumerate((0, 30, 56, 80)):
            s = 14 if i == 0 else 10
            d.line([(c - s, c + off + s), (c, c + off), (c + s, c + off + s)], fill=k, width=3)
        for i in range(1, 11):
            for s in (-1, 1):
                d.line([(c + s * i * 16, c), (c + s * i * 16, c - (14 if i % 5 == 0 else 8))], fill=k, width=2)
        d.line([(30, c), (c - 176, c)], fill=k, width=5)
        d.line([(c + 176, c), (n - 30, c)], fill=k, width=5)
    img.save(os.path.join(TEX, f"gui/{name}.png"))


def main():
    for sub in ("misc", "gui"):
        os.makedirs(os.path.join(TEX, sub), exist_ok=True)
    atlas()
    flash()
    scope("scope_mil", "mil")
    scope("scope_pso", "pso")


if __name__ == "__main__":
    main()
