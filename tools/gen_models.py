#!/usr/bin/env python3
"""Генератор 3D-моделей оружия и патронов для мода TacGuns.

Все размеры в сантиметрах (примерно как у настоящего оружия).
f - вперёд (к дулу), y - вверх, x - вправо. Начало координат - рукоять (там правая рука).
В игре 1 см = 0.01 блока, дуло смотрит в -Z.

Запуск:  python3 tools/gen_models.py
"""
import json, math, os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "src/main/resources/assets/tacguns/meshes")

# порядок материалов = порядок полос в текстуре (см. gen_textures.py)
MATERIALS = ["gunmetal", "black", "steel", "chrome", "wood", "darkwood", "tan",
             "olive", "brass", "copper", "red", "lens", "white", "rubber", "glow", "lead"]
M = {n: i for i, n in enumerate(MATERIALS)}


def norm(v):
    l = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / l for c in v)


def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


class Mesh:
    def __init__(self):
        self.parts = {}
        self.cur = "body"
        self.anchors = {}

    def part(self, name):
        self.cur = name
        return self

    def anchor(self, name, f, y, x=0.0):
        self.anchors[name] = [round(x / 100, 4), round(y / 100, 4), round(-f / 100, 4)]

    # --- низкоуровневое: точки в (x, y, f) ---
    def quad(self, mat, pts, normals, edge=False):
        out = self.parts.setdefault(self.cur, [])
        row = M[mat]
        n_rows = len(MATERIALS)
        for (x, y, f), n in zip(pts, normals):
            u = min(0.995, max(0.005, (f + 40.0) / 140.0))
            t = min(1.0, max(0.0, (y + x * 0.6 + 22.0) / 44.0))
            # нижняя четверть полосы - "потёртые" светлые кромки
            if edge:
                v = (row + 0.78 + 0.18 * t) / n_rows
            else:
                v = (row + 0.03 + 0.69 * t) / n_rows
            out.extend([round(x / 100, 4), round(y / 100, 4), round(-f / 100, 4),
                        round(n[0], 3), round(n[1], 3), round(-n[2], 3),
                        round(u, 4), round(v, 4)])

    def flat(self, mat, pts, outward, edge=False):
        a, b, c = pts[0], pts[1], pts[2]
        n = cross(sub(b, a), sub(c, a))
        if sum(i * i for i in n) < 1e-9 and len(pts) > 3:
            n = cross(sub(c, a), sub(pts[3], a))
        n = norm(n)
        if sum(i * j for i, j in zip(n, outward)) < 0:
            n = tuple(-i for i in n)
        if len(pts) == 3:
            pts = pts + [pts[2]]
        self.quad(mat, pts, [n] * 4, edge)

    # --- выдавленный боковой профиль с фаской ---
    def ext(self, mat, poly, w, bevel=0.25, x=0.0):
        P = [(float(f), float(y)) for f, y in poly]
        if area(P) < 0:
            P.reverse()
        n = len(P)
        half = w / 2.0
        b = min(bevel, half * 0.6)
        enorm = []
        for i in range(n):
            d = (P[(i + 1) % n][0] - P[i][0], P[(i + 1) % n][1] - P[i][1])
            l = math.hypot(*d) or 1.0
            enorm.append((d[1] / l, -d[0] / l))
        Q = []
        for i in range(n):
            n1, n2 = enorm[i - 1], enorm[i]
            k = max(0.45, 1.0 + n1[0] * n2[0] + n1[1] * n2[1])
            Q.append((P[i][0] - b * (n1[0] + n2[0]) / k, P[i][1] - b * (n1[1] + n2[1]) / k))
        tris = earclip(Q)
        for side in (1, -1):
            for t in tris:
                pts = [(x + side * half, Q[i][1], Q[i][0]) for i in t]
                self.flat(mat, pts, (side, 0, 0))
        for i in range(n):
            j = (i + 1) % n
            out = (0, enorm[i][1], enorm[i][0])
            inner = half - b
            self.flat(mat, [(x - inner, P[i][1], P[i][0]), (x - inner, P[j][1], P[j][0]),
                            (x + inner, P[j][1], P[j][0]), (x + inner, P[i][1], P[i][0])], out)
            if b > 0:
                for side in (1, -1):
                    self.flat(mat, [(x + side * inner, P[i][1], P[i][0]), (x + side * inner, P[j][1], P[j][0]),
                                    (x + side * half, Q[j][1], Q[j][0]), (x + side * half, Q[i][1], Q[i][0])],
                              (side, out[1], out[2]), edge=True)

    def box(self, mat, f0, f1, y0, y1, w, bevel=0.2, x=0.0):
        self.ext(mat, [(f0, y0), (f1, y0), (f1, y1), (f0, y1)], w, bevel, x)

    # --- цилиндр/конус вдоль оси ствола ---
    def cyl(self, mat, f0, f1, y, r, x=0.0, r2=None, n=14, caps=True):
        r2 = r if r2 is None else r2
        slope = (r - r2) / max(1e-6, (f1 - f0))
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
            pts = [(x + r * c0, y + r * s0, f0), (x + r * c1, y + r * s1, f0),
                   (x + r2 * c1, y + r2 * s1, f1), (x + r2 * c0, y + r2 * s0, f1)]
            ns = [norm((c0, s0, slope)), norm((c1, s1, slope)), norm((c1, s1, slope)), norm((c0, s0, slope))]
            self.quad(mat, pts, ns)
            if caps:
                for f, rr, d in ((f0, r, -1), (f1, r2, 1)):
                    if rr > 0.001:
                        self.flat(mat, [(x, y, f), (x + rr * c0, y + rr * s0, f), (x + rr * c1, y + rr * s1, f)],
                                  (0, 0, d))

    # цилиндр поперёк оружия (штифты, рукоятки затвора)
    def cylx(self, mat, f, y, r, x0, x1, n=10):
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
            pts = [(x0, y + r * s0, f + r * c0), (x0, y + r * s1, f + r * c1),
                   (x1, y + r * s1, f + r * c1), (x1, y + r * s0, f + r * c0)]
            ns = [(0, s0, c0), (0, s1, c1), (0, s1, c1), (0, s0, c0)]
            self.quad(mat, pts, ns)
            for xx, d in ((x0, -1), (x1, 1)):
                self.flat(mat, [(xx, y, f), (xx, y + r * s0, f + r * c0), (xx, y + r * s1, f + r * c1)], (d, 0, 0))

    # полая труба (кольцо прицела и т.п.)
    def tube(self, mat, f0, f1, y, r, inner, n=18):
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
            for rr, sign in ((r, 1), (inner, -1)):
                self.quad(mat, [(rr * c0, y + rr * s0, f0), (rr * c1, y + rr * s1, f0),
                                (rr * c1, y + rr * s1, f1), (rr * c0, y + rr * s0, f1)],
                          [(sign * c0, sign * s0, 0), (sign * c1, sign * s1, 0),
                           (sign * c1, sign * s1, 0), (sign * c0, sign * s0, 0)])
            for f, d in ((f0, -1), (f1, 1)):
                self.flat(mat, [(inner * c0, y + inner * s0, f), (r * c0, y + r * s0, f),
                                (r * c1, y + r * s1, f), (inner * c1, y + inner * s1, f)], (0, 0, d), edge=True)

    # ломаная лента (спусковая скоба, проволочный приклад)
    def strip(self, mat, pts, th, w, x=0.0):
        for (f0, y0), (f1, y1) in zip(pts, pts[1:]):
            d = (f1 - f0, y1 - y0)
            l = math.hypot(*d) or 1
            ux, uy = d[0] / l, d[1] / l
            nx, ny = -uy * th / 2, ux * th / 2
            e = th * 0.35
            self.ext(mat, [(f0 - ux * e + nx, y0 - uy * e + ny), (f1 + ux * e + nx, y1 + uy * e + ny),
                           (f1 + ux * e - nx, y1 + uy * e - ny), (f0 - ux * e - nx, y0 - uy * e - ny)], w, 0.1, x)

    # планка пикатинни
    def rail(self, mat, f0, f1, y, w=2.1, x=0.0):
        self.box(mat, f0, f1, y, y + 0.45, w * 0.7, 0.08, x)
        f = f0 + 0.2
        while f + 0.55 <= f1:
            self.box(mat, f, f + 0.55, y + 0.4, y + 0.9, w, 0.12, x)
            f += 1.05

    # насечки на боках
    def serrations(self, mat, f0, count, y0, y1, w, step=0.7, slant=0.3):
        for i in range(count):
            f = f0 + i * step
            for side in (-1, 1):
                self.ext(mat, [(f, y0), (f + 0.25, y0), (f + 0.25 + slant, y1), (f + slant, y1)],
                         0.14, 0.0, x=side * w / 2)

    def export(self):
        xs, ys, zs = [], [], []
        for p in self.parts.values():
            xs += p[0::8]
            ys += p[1::8]
            zs += p[2::8]
        return {"parts": self.parts, "anchors": self.anchors,
                "bounds": [min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)]}


def area(P):
    return sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) / 2


def earclip(P):
    idx = list(range(len(P)))
    tris = []

    def cr(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    guard = 0
    while len(idx) > 3 and guard < 2000:
        guard += 1
        for k in range(len(idx)):
            i, j, l = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cr(P[i], P[j], P[l]) <= 1e-9:
                continue
            if any(cr(P[i], P[j], P[m]) >= 0 and cr(P[j], P[l], P[m]) >= 0 and cr(P[l], P[i], P[m]) >= 0
                   for m in idx if m not in (i, j, l)):
                continue
            tris.append((i, j, l))
            idx.pop(k)
            break
        else:
            idx.pop(0)
    if len(idx) == 3:
        tris.append(tuple(idx))
    return tris


# ======================= общие узлы =======================

def trigger(m, f=3.2, y=0.6):
    m.part("body").ext("steel", [(f, y + 0.6), (f + 0.7, y + 0.6), (f + 0.5, y - 0.8), (f + 1.0, y - 1.9),
                                 (f + 0.4, y - 2.0), (f - 0.1, y - 0.8)], 0.55, 0.12)


def guard(m, mat, f0=0.8, f1=7.0, y=-1.8, top=1.2):
    m.part("body").strip(mat, [(f0, y), (f1 - 0.8, y), (f1, y + 0.9), (f1 + 0.3, top)], 0.5, 1.2)


def grip_ar(m, mat):
    """Отдельная пистолетная рукоять (AR/AK)."""
    m.part("body").ext(mat, [(-2.2, 0.9), (1.6, 0.9), (0.6, -2.2), (-0.6, -4.2), (-1.8, -8.6),
                             (-5.8, -7.8), (-4.2, -4.0), (-3.6, -1.4), (-4.4, -0.4)], 2.6, 0.55)
    for i in range(4):
        y = -2.6 - i * 1.25
        for s in (-1, 1):
            m.box("rubber", -3.4 - i * 0.33, -1.2 - i * 0.33, y, y + 0.4, 0.12, 0.0, x=s * 1.31)


def scope(m, f0, f1, y, r=1.6, mount_y=None):
    m.part("body").cyl("black", f0 + 4, f1 - 6, y, r, caps=False)
    m.tube("black", f0, f0 + 5, y, r * 1.35, r * 1.1)
    m.cyl("black", f0 + 4.6, f0 + 5.6, y, r * 1.35, r2=r)
    m.cyl("black", f1 - 7.5, f1 - 5.5, y, r, r2=r * 1.65, caps=False)
    m.tube("black", f1 - 5.5, f1, y, r * 1.65, r * 1.4)
    m.cyl("lens", f1 - 1.2, f1 - 1.0, y, r * 1.4)
    m.cyl("lens", f0 + 1.0, f0 + 1.2, y, r * 1.1)
    mid = (f0 + f1) / 2
    m.cyl("gunmetal", mid - 1.2, mid + 1.2, y, r * 1.12)
    m.cyl("gunmetal", mid - 0.8, mid + 0.8, y + r + 0.5, 0.01)
    m.box("black", mid - 0.9, mid + 0.9, y + r * 0.8, y + r + 1.1, 1.8, 0.4)
    m.cylx("black", mid, y, 0.85, r * 0.8, r + 1.1)
    base = mount_y if mount_y is not None else y - r - 1.2
    for f in (mid - 5.5, mid + 4.2):
        m.cyl("gunmetal", f, f + 1.4, y, r * 1.18)
        m.box("gunmetal", f, f + 1.4, base, y - r * 0.8, 1.4, 0.2)
    m.anchor("sight", f0, y)


def reflex(m, f, base_y):
    """Коллиматор с открытым окном: можно реально целиться."""
    cy = base_y + 2.6
    m.part("body").box("black", f - 3, f + 3, base_y, base_y + 0.8, 2.4, 0.25)
    for s in (-1, 1):
        m.box("black", f - 0.4, f + 2.2, base_y + 0.7, cy + 1.2, 0.35, 0.1, x=s * 1.55)
    m.box("black", f - 0.4, f + 2.2, cy + 1.05, cy + 1.5, 3.45, 0.15)
    m.part("glow").box("glow", f + 1.0, f + 1.05, cy - 0.09, cy + 0.09, 0.18, 0.0)
    m.part("body")
    m.anchor("sight", f - 3, cy)


def irons(m, rear_f, front_f, y_base_r, y_base_f, sight_y):
    m.part("body")
    for s in (-1, 1):
        m.box("black", rear_f, rear_f + 0.8, y_base_r, sight_y + 0.35, 0.55, 0.08, x=s * 0.6)
    m.box("black", rear_f, rear_f + 0.8, y_base_r, sight_y - 0.55, 1.7, 0.08)
    m.box("black", front_f, front_f + 0.45, y_base_f, sight_y, 0.3, 0.05)
    m.box("black", front_f - 0.5, front_f + 1.0, y_base_f - 0.3, y_base_f + 0.5, 1.2, 0.15)
    m.anchor("sight", rear_f, sight_y)


# ======================= пистолеты =======================

def pistol(frame, slide, length, slide_h=2.9, w=2.9, grip_w=3.0, barrel_r=0.75, comp=False, hammer=False):
    m = Mesh()
    end = length - 6.0
    top = 3.4 + slide_h
    m.part("body")
    m.ext(frame, [(-3.6, 2.0), (-5.6, 1.6), (-4.0, 0.2), (-5.2, -3.0), (-7.4, -9.2), (-2.4, -10.2),
                  (-0.4, -5.0), (1.2, -1.6), (1.8, 1.0), (7.6, 1.2), (8.2, 1.9), (end - 0.4, 1.9),
                  (end - 0.4, 3.45), (-3.8, 3.45)], grip_w, 0.6)
    for s in (-1, 1):
        m.ext("rubber", [(-3.6, -0.2), (-0.2, -0.2), (-2.6, -8.8), (-6.4, -8.1)], 0.16, 0.0, x=s * grip_w / 2)
        for i in range(5):
            y = -1.4 - i * 1.5
            m.box(frame, -4.4 - i * 0.42, -1.0 - i * 0.5, y, y + 0.35, 0.16, 0.0, x=s * (grip_w / 2 + 0.08))
        m.cylx("steel", -0.6, 2.4, 0.35, s * 1.3 - 0.25, s * 1.3 + 0.25)
    if length > 19:
        m.rail(frame, 8.6, end - 1.0, 1.35, 1.6)
    guard(m, frame, 1.2, 7.0, -1.7, 1.3)
    trigger(m)
    # затвор
    m.part("slide")
    m.ext(slide, [(-5.0, 3.5), (end, 3.5), (end, top - 0.7), (end - 0.7, top), (-4.4, top), (-5.0, top - 0.6)],
          w, 0.55)
    m.serrations("black" if slide != "black" else "gunmetal", -4.4, 6, 3.9, top - 0.4, w)
    m.box("black", 1.0, 5.0, top - 0.55, top + 0.04, w * 0.62, 0.05, x=0.55)
    m.cyl("steel", 1.4, 4.6, top - 0.75, 0.75, x=0.75)
    m.cyl("steel", end - 0.2, end + 0.55, top - 1.25, barrel_r)
    m.cyl("black", end + 0.5, end + 0.58, top - 1.25, barrel_r * 0.6)
    for s in (-1, 1):
        m.box("black", -4.2, -3.2, top - 0.1, top + 0.9, 0.55, 0.08, x=s * 0.58)
    m.box("black", -4.2, -3.2, top - 0.1, top + 0.25, 1.6, 0.05)
    m.box("black", end - 1.6, end - 0.9, top - 0.1, top + 0.75, 0.45, 0.05)
    m.box("white", -4.24, -4.2, top + 0.4, top + 0.62, 0.22, 0.0, x=0.58)
    m.box("white", -4.24, -4.2, top + 0.4, top + 0.62, 0.22, 0.0, x=-0.58)
    if comp:
        m.box("black", end - 4.5, end - 2.0, top - 0.3, top + 0.06, 1.0, 0.0)
    if hammer:
        m.part("body").ext("steel", [(-5.0, 3.5), (-6.4, 4.6), (-6.2, 5.3), (-5.1, 4.8)], 0.8, 0.15)
    # магазин
    m.part("mag")
    m.ext("gunmetal", [(-5.9, -8.6), (-2.5, -9.4), (0.3, -1.0), (-2.9, -0.4)], grip_w * 0.66, 0.2)
    m.ext("black", [(-7.8, -9.2), (-2.3, -10.3), (-2.0, -11.5), (-7.9, -10.4)], grip_w + 0.15, 0.4)
    m.cyl("brass", -2.6, -0.4, -0.3, 0.48)
    m.cyl("copper", -0.4, 0.5, -0.3, 0.48, r2=0.15)
    m.part("body")
    m.anchor("sight", -4.0, top + 0.75)
    m.anchor("muzzle", end + 1.0, top - 1.25)
    m.anchor("left", -2.0, -4.0, -1.4)
    m.anchor("eject", 3.0, top - 0.3, 1.6)
    m.anchor("mag", -3.5, -8.0)
    return m


def glock():
    return pistol("black", "gunmetal", 20.0, 2.8)


def usp():
    m = pistol("black", "black", 21.0, 3.1, 3.1, 3.1, hammer=True)
    m.part("body").cylx("steel", -1.6, 1.0, 0.5, -1.75, -1.4)
    return m


def m9():
    m = pistol("black", "steel", 21.7, 2.7, 3.0, 3.0, hammer=True)
    m.part("body").cyl("chrome", 4.0, 16.4, 5.25, 0.8)
    return m


def deagle():
    m = pistol("chrome", "chrome", 27.0, 3.9, 3.3, 3.4, barrel_r=1.0, hammer=True)
    m.part("slide")
    m.ext("chrome", [(6, 7.2), (20, 7.2), (20.6, 7.9), (6.4, 7.9)], 1.6, 0.3)
    for f in (9, 12, 15):
        m.box("black", f, f + 1.6, 7.75, 7.93, 0.8, 0.0)
    m.anchor("sight", -4.0, 8.05)
    return m


def revolver():
    m = Mesh()
    m.part("body")
    m.ext("darkwood", [(-3.0, 1.4), (1.0, 1.4), (0.4, -1.4), (-1.6, -4.5), (-2.6, -9.0), (-7.4, -8.6),
                       (-5.8, -4.0), (-5.0, -1.0), (-5.6, 1.0)], 3.0, 0.8)
    for s in (-1, 1):
        m.cylx("brass", -3.2, -3.2, 0.45, s * 1.5 - 0.1, s * 1.5 + 0.1)
    m.ext("chrome", [(-4.6, 0.8), (7.6, 0.8), (7.6, 2.0), (1.5, 2.0), (1.5, 6.6), (7.6, 6.6), (7.6, 7.6),
                     (-2.6, 7.6), (-4.6, 4.8)], 2.2, 0.4)
    m.box("chrome", 7.4, 9.0, 1.4, 7.6, 2.4, 0.4)
    m.cyl("chrome", 8.8, 22.5, 5.6, 1.05)
    m.box("chrome", 8.8, 22.0, 3.0, 4.9, 1.3, 0.3)
    m.box("chrome", 9.0, 22.3, 6.4, 7.4, 0.9, 0.2)
    m.cyl("black", 22.45, 22.55, 5.6, 0.55)
    guard(m, "chrome", 0.6, 6.4, -1.6, 1.2)
    trigger(m)
    m.ext("steel", [(-3.8, 6.6), (-5.6, 8.2), (-5.0, 8.9), (-3.2, 7.4)], 0.7, 0.15)
    irons(m, -2.4, 21.2, 7.5, 7.4, 8.5)
    m.part("cyl")
    m.cyl("gunmetal", 1.7, 7.2, 4.3, 2.3, n=18)
    for i in range(6):
        a = math.pi / 6 + i * math.pi / 3
        m.cyl("black", 3.0, 7.0, 4.3 + 2.12 * math.sin(a), 0.42, x=2.12 * math.cos(a), n=8)
        m.cyl("brass", 1.55, 1.72, 4.3 + 1.45 * math.sin(a + 0.52), 0.55, x=1.45 * math.cos(a + 0.52), n=8)
    m.part("body")
    m.anchor("cyl", 4.4, 4.3)
    m.anchor("muzzle", 23.0, 5.6)
    m.anchor("left", -2.0, -4.0, -1.5)
    m.anchor("eject", 2.0, 5.0, 2.0)
    m.anchor("mag", 4.0, 2.0, -3.0)
    return m


# ======================= пистолеты-пулемёты =======================

def mp5():
    m = Mesh()
    m.part("body")
    m.cyl("black", -8, 27, 6.0, 2.0)
    m.ext("black", [(-9, 1.0), (17, 1.0), (17, 6.0), (-9, 6.0)], 3.6, 0.6)
    m.ext("black", [(-3.5, -1.0), (5.5, -1.0), (6.5, 1.2), (-4.5, 1.2)], 2.8, 0.3)
    grip_ar(m, "black")
    guard(m, "black", 1.2, 7.4, -2.2, 0.8)
    trigger(m, 3.4, 0.0)
    m.box("black", 7.6, 13.2, -1.8, 1.2, 3.2, 0.35)
    m.ext("black", [(17, 1.6), (29, 2.4), (30, 6.2), (17, 5.0)], 4.2, 1.2)
    for i in range(6):
        for s in (-1, 1):
            m.box("rubber", 19 + i * 1.6, 19.8 + i * 1.6, 2.8, 4.4, 0.14, 0.0, x=s * 2.1)
    m.cyl("gunmetal", 29, 36, 4.2, 0.85)
    m.cyl("black", 33.5, 36.5, 4.2, 1.15)
    m.cyl("black", 8, 33, 8.0, 1.0)
    m.box("black", 30.5, 32.5, 4.5, 8.2, 1.6, 0.3)
    m.tube("black", 30.7, 32.3, 9.4, 1.5, 1.1)
    m.box("black", 31.3, 31.7, 8.4, 9.4, 0.25, 0.0)
    m.cyl("black", -7.6, -5.2, 8.6, 1.35)
    for s in (-1, 1):
        m.box("black", -7.4, -5.4, 9.2, 9.9, 0.55, 0.1, x=s * 0.75)
        m.box("steel", -25, -9, 3.6, 4.3, 0.5, 0.1, x=s * 1.55)
        m.box("steel", -25, -9, 1.6, 2.2, 0.5, 0.1, x=s * 1.55)
        m.cylx("steel", -1.0, 2.6, 0.4, s * 1.7 - 0.3, s * 1.7 + 0.3)
    m.ext("black", [(-27.5, -2.0), (-25, -1.6), (-24.5, 6.2), (-27, 6.6)], 4.0, 0.9)
    m.part("bolt")
    m.cylx("steel", 24.0, 8.0, 0.55, -2.8, -0.8)
    m.cylx("black", 24.0, 8.0, 0.75, -3.4, -2.7)
    m.part("mag")
    m.ext("gunmetal", [(8.2, 0.5), (12.6, 0.5), (13.3, -6), (14.6, -12), (16.4, -17), (12.4, -18.4),
                       (10.4, -12.5), (9.0, -6)], 2.4, 0.4)
    m.ext("black", [(12.2, -18.3), (16.5, -16.9), (17.0, -18.0), (12.6, -19.5)], 2.8, 0.3)
    m.part("body")
    m.anchor("sight", -7.0, 9.4)
    m.anchor("muzzle", 37, 4.2)
    m.anchor("left", 23, 2.4)
    m.anchor("eject", 6, 5.5, 2.3)
    m.anchor("mag", 12, -10)
    return m


def ump45():
    m = Mesh()
    m.part("body")
    m.ext("black", [(-9, 2.0), (30, 2.0), (31, 3.5), (31, 7.2), (29, 8.4), (-7, 8.4), (-9, 7.0)], 4.6, 0.9)
    m.ext("black", [(-3.5, -1.0), (15, -1.0), (16, 2.2), (-5, 2.2)], 3.6, 0.5)
    grip_ar(m, "black")
    guard(m, "black", 1.2, 7.4, -2.4, -0.6)
    trigger(m, 3.4, -0.6)
    m.box("black", 7.8, 15.2, -3.4, 0, 3.6, 0.4)
    m.rail("gunmetal", -6, 28, 8.35)
    m.rail("black", 19, 29, 1.0, 1.8)
    for i in range(4):
        for s in (-1, 1):
            m.ext("rubber", [(18 + i * 2.6, 3.6), (19.6 + i * 2.6, 3.6), (20.4 + i * 2.6, 6.4),
                             (18.8 + i * 2.6, 6.4)], 0.16, 0.0, x=s * 2.3)
    m.cyl("gunmetal", 31, 36.5, 5.0, 1.0)
    m.cyl("black", 34, 36.8, 5.0, 1.35)
    m.strip("black", [(-9, 7.0), (-30, 6.4)], 1.5, 2.2)
    m.strip("black", [(-9, 2.6), (-18, 1.4), (-30, -3.0)], 1.3, 2.0)
    m.ext("black", [(-32.5, -4.5), (-29.5, -4.2), (-29.0, 7.4), (-32.0, 7.8)], 3.4, 0.9)
    m.part("bolt")
    m.cylx("steel", 17.0, 7.0, 0.65, -3.8, -2.0)
    m.part("mag")
    m.ext("black", [(9.0, -0.5), (14.4, -0.5), (15.8, -16.5), (10.4, -17.0)], 2.9, 0.45)
    for i in range(5):
        for s in (-1, 1):
            m.box("gunmetal", 11 + i * 0.1, 13.6 + i * 0.1, -5 - i * 2.2, -4.2 - i * 2.2, 0.15, 0.0, x=s * 1.46)
    m.part("body")
    irons(m, -5.0, 27.0, 9.2, 9.2, 11.0)
    m.anchor("muzzle", 37.5, 5.0)
    m.anchor("left", 23, 1.6)
    m.anchor("eject", 7, 6.0, 2.6)
    m.anchor("mag", 12.5, -9)
    return m


def p90():
    m = Mesh()
    m.part("body")
    m.ext("black", [(-20, -4), (-9, -4.5), (-5.5, 1.0), (-3, 1.0), (-4.6, -6.0), (-1.0, -7.5), (2.0, -2.0),
                    (4.5, -2.6), (6.6, -6.8), (13, -6.4), (17, -1.0), (26, 1.0), (27, 5.0), (22, 7.0),
                    (-20, 7.0), (-22, 5.0)], 5.2, 1.5)
    m.ext("rubber", [(-22.8, -3.6), (-20, -4.0), (-20, 6.6), (-22.6, 6.0)], 5.0, 0.8)
    trigger(m, 2.6, -0.2)
    m.strip("black", [(2.0, -2.4), (6.6, -6.6)], 0.8, 2.0)
    m.cyl("gunmetal", 26, 31, 3.2, 0.9)
    m.cyl("black", 29.5, 33, 3.2, 1.2)
    m.box("black", -3, 16, 8.6, 10.0, 3.0, 0.5)
    m.box("black", -2, 2, 6.8, 8.8, 2.6, 0.4)
    m.box("black", 12, 16, 6.8, 8.8, 2.6, 0.4)
    reflex(m, 8, 10.0)
    m.part("bolt")
    for s in (-1, 1):
        m.cylx("steel", 15.0, 3.0, 0.55, s * 2.9 - 0.4, s * 2.9 + 0.4)
    m.part("mag")
    m.ext("olive", [(-19, 7.0), (10, 7.0), (10, 8.6), (-19, 8.6)], 4.4, 0.6)
    for i in range(12):
        m.cyl("brass", -17 + i * 2.1, -15.4 + i * 2.1, 8.45, 0.35, x=1.2, n=6)
    m.part("body")
    m.anchor("muzzle", 33.5, 3.2)
    m.anchor("left", 11, -4.0)
    m.anchor("eject", -10, -4.5, 0)
    m.anchor("mag", -5, 9)
    return m


def uzi():
    m = Mesh()
    m.part("body")
    m.box("gunmetal", -10, 18, 2.0, 7.6, 3.8, 0.7)
    m.ext("black", [(-3.6, 2.2), (1.6, 2.2), (0.2, -9.0), (-5.0, -9.0)], 3.4, 0.6)
    m.box("black", 1.4, 9.0, 0.4, 2.2, 3.0, 0.4)
    m.box("black", 8.6, 16, -0.4, 2.2, 3.6, 0.7)
    guard(m, "black", 1.0, 7.0, -2.0, 0.6)
    trigger(m, 3.2, 0.4)
    m.cyl("black", 17.8, 20.0, 5.0, 1.5)
    m.cyl("gunmetal", 20, 27, 5.0, 0.85)
    for s in (-1, 1):
        m.ext("gunmetal", [(-8, 7.4), (-5.5, 7.4), (-6, 9.6), (-7.5, 9.6)], 0.4, 0.05, x=s * 1.3)
        m.ext("gunmetal", [(13.5, 7.4), (16, 7.4), (15.5, 9.6), (14, 9.6)], 0.4, 0.05, x=s * 1.3)
        m.box("steel", -20, -10, 5.6, 6.3, 0.45, 0.1, x=s * 1.5)
    m.box("steel", -21, -19.8, -1.0, 6.6, 3.4, 0.4)
    irons(m, -7.3, 14.3, 7.5, 7.5, 9.3)
    m.part("bolt")
    m.box("black", 3.0, 5.4, 7.5, 8.5, 1.3, 0.35)
    m.part("mag")
    m.box("steel", -3.6, 0.0, -17.0, 1.0, 2.2, 0.3)
    m.box("black", -4.2, 0.4, -18.2, -16.8, 2.8, 0.4)
    m.part("body")
    m.anchor("muzzle", 27.5, 5.0)
    m.anchor("left", 12, 0.0)
    m.anchor("eject", 6, 6.0, 2.1)
    m.anchor("mag", -2, -13)
    return m


# ======================= винтовки =======================

def ar_base(mat_body="black", handguard="black", barrel_end=50, m4=True):
    m = Mesh()
    m.part("body")
    m.ext("gunmetal", [(-8, 3.0), (17, 3.0), (18, 4.0), (18, 6.6), (15, 7.2), (-8, 7.2), (-9, 5.5)], 3.4, 0.6)
    m.ext("gunmetal", [(-8, 0.2), (5.8, 0.2), (6.0, -3.6), (13.6, -3.6), (13.6, 3.2), (-9, 3.2)], 3.0, 0.4)
    grip_ar(m, mat_body)
    guard(m, "gunmetal", 0.8, 6.4, -2.2, 0.2)
    trigger(m, 2.8, 0.0)
    m.rail("black", -7, 17, 7.1)
    for s in (-1, 1):
        for f, y in ((-5.5, 1.8), (4.8, 1.8), (12.0, 1.8), (-7.0, 4.6)):
            m.cylx("steel", f, y, 0.38, s * 1.6 - 0.18, s * 1.6 + 0.18)
    m.box("black", 3, 9.5, 4.2, 5.8, 0.25, 0.05, x=1.75)
    m.cylx("gunmetal", -3.0, 5.6, 0.75, 1.5, 2.6)
    m.part("bolt")
    m.box("steel", 3.4, 9.1, 4.4, 5.6, 0.2, 0.02, x=1.86)
    m.box("black", -10.5, -8.2, 6.4, 7.4, 4.6, 0.3)
    m.part("mag")
    m.ext("gunmetal", [(6.4, -2.0), (13.0, -2.0), (13.6, -9.0), (15.4, -15.6), (9.8, -17.0), (7.4, -9.5)],
          2.3, 0.35)
    for s in (-1, 1):
        m.strip("black", [(9.0, -3.8), (9.8, -10), (11.6, -15.6)], 0.5, 0.18, x=s * 1.17)
    m.ext("black", [(9.6, -16.8), (15.6, -15.4), (16.0, -16.4), (10.0, -18.0)], 2.7, 0.3)
    m.cyl("brass", 7.0, 11.5, -1.7, 0.45)
    m.part("body")
    m.anchor("eject", 6, 5.0, 2.2)
    m.anchor("mag", 11, -9)
    return m


def m4a1():
    m = ar_base()
    m.part("body")
    m.cyl("gunmetal", -23, -8, 5.0, 1.55)
    m.ext("black", [(-30, -3.6), (-25.5, -3.0), (-19, 1.6), (-13, 3.0), (-13, 6.8), (-28.5, 6.8), (-30, 6.0)],
          3.6, 0.9)
    m.box("rubber", -31.2, -30, -3.8, 6.2, 3.8, 0.5)
    m.cyl("black", 18, 36, 4.9, 2.5, n=8)
    m.cyl("gunmetal", 17.6, 19, 4.9, 2.8)
    m.rail("black", 19, 35.5, 7.2)
    m.rail("black", 20, 34, 1.7, 1.8)
    for i in range(6):
        for s in (-1, 1):
            m.box("gunmetal", 20.5 + i * 2.5, 22 + i * 2.5, 4.3, 5.5, 0.16, 0.0, x=s * 2.45)
    m.cyl("gunmetal", 36, 50, 4.9, 0.9)
    m.cyl("black", 50, 55, 4.9, 1.2)
    for f in (51.5, 53.0):
        m.cyl("gunmetal", f, f + 0.4, 4.9, 1.24)
    m.cyl("black", 54.95, 55.05, 4.9, 0.6)
    reflex(m, 4, 8.0)
    m.ext("black", [(36.0, 5.6), (40.5, 5.6), (38.8, 10.2), (37.6, 10.2)], 0.9, 0.15)
    m.anchor("muzzle", 55.5, 4.9)
    m.anchor("left", 27, 2.0)
    return m


def m16a4():
    m = ar_base()
    m.part("body")
    m.cyl("gunmetal", -14, -8, 5.0, 1.5)
    m.ext("black", [(-33, -4.6), (-27, -3.6), (-13, 2.4), (-9, 3.0), (-9, 6.8), (-33, 6.6)], 3.6, 1.0)
    m.box("rubber", -34.2, -33, -4.8, 6.8, 3.8, 0.5)
    m.cyl("black", 18, 45, 4.9, 2.5, r2=2.1, n=10)
    for i in range(12):
        m.cyl("gunmetal", 20 + i * 2.0, 20.5 + i * 2.0, 4.9, 2.55 - i * 0.033, n=10, caps=False)
    m.cyl("gunmetal", 45, 66, 4.9, 0.85)
    m.cyl("black", 66, 71, 4.9, 1.2)
    m.cyl("black", 70.95, 71.05, 4.9, 0.6)
    m.ext("black", [(45.5, 5.0), (50.5, 5.0), (48.6, 10.6), (47.2, 10.6)], 1.2, 0.2)
    irons(m, -5.5, 47.6, 8.0, 10.2, 10.8)
    m.anchor("muzzle", 71.5, 4.9)
    m.anchor("left", 32, 2.4)
    return m


def scar():
    m = Mesh()
    m.part("body")
    m.ext("tan", [(-10, 2.4), (34, 2.4), (36, 4.0), (36, 8.0), (-10, 8.0)], 4.0, 0.8)
    m.ext("tan", [(-7, -0.4), (5.6, -0.4), (5.8, -4.0), (14.4, -4.0), (14.4, 2.6), (-8, 2.6)], 3.2, 0.45)
    grip_ar(m, "black")
    guard(m, "black", 0.8, 6.2, -2.6, -0.4)
    trigger(m, 2.8, -0.2)
    m.rail("black", -9, 35, 7.9)
    m.rail("black", 20, 33, 1.4, 1.8)
    for i in range(5):
        for s in (-1, 1):
            m.box("black", 17 + i * 3.4, 19.2 + i * 3.4, 4.6, 5.6, 0.16, 0.0, x=s * 2.02)
    m.cyl("gunmetal", 36, 48, 5.0, 0.95)
    m.box("black", 37, 39.5, 4.0, 8.0, 1.8, 0.4)
    m.cyl("black", 48, 53.5, 5.0, 1.3)
    m.cyl("black", 53.45, 53.55, 5.0, 0.65)
    m.ext("tan", [(-31, -5.0), (-26, -4.4), (-21, 0.8), (-10, 2.6), (-10, 7.4), (-15, 7.4), (-18, 8.6),
                  (-30, 8.6), (-31, 7.6)], 3.8, 1.0)
    m.box("rubber", -32.4, -31, -5.2, 8.0, 4.0, 0.6)
    reflex(m, 4, 8.8)
    m.part("bolt")
    m.cylx("black", 14.0, 6.0, 0.7, -3.8, -1.9)
    m.box("steel", 3, 10, 5.2, 6.4, 0.2, 0.02, x=2.05)
    m.part("mag")
    m.ext("tan", [(6.3, -2.4), (13.8, -2.4), (14.6, -9), (16.0, -14.0), (8.8, -15.4), (7.0, -9)], 2.5, 0.4)
    m.ext("black", [(8.6, -15.2), (16.2, -13.8), (16.4, -15.0), (8.9, -16.5)], 2.9, 0.3)
    m.cyl("brass", 7.0, 12.4, -2.1, 0.55)
    m.part("body")
    m.anchor("muzzle", 54, 5.0)
    m.anchor("left", 26, 1.8)
    m.anchor("eject", 6, 5.8, 2.4)
    m.anchor("mag", 11, -8)
    return m


def ak47():
    m = Mesh()
    m.part("body")
    m.ext("gunmetal", [(-9, 0.6), (19, 0.6), (19, 5.4), (-9, 5.4)], 3.3, 0.35)
    m.ext("gunmetal", [(-8, 5.3), (13, 5.3), (13, 6.6), (11, 7.5), (-6, 7.4), (-8, 6.2)], 3.1, 1.1)
    for f in (-4, 0, 4, 8):
        m.box("steel", f, f + 0.35, 7.35, 7.56, 1.9, 0.0)
    grip_ar(m, "darkwood")
    guard(m, "gunmetal", 0.8, 9.0, -2.2, 0.8)
    trigger(m, 3.0, 0.2)
    m.ext("gunmetal", [(7.4, 0.8), (8.6, 0.8), (8.2, -2.4), (7.4, -2.2)], 0.8, 0.1)
    for s in (-1, 1):
        for f in (-6.5, -2.0, 7.0, 16.5):
            m.cylx("steel", f, 1.6, 0.3, s * 1.66 - 0.1, s * 1.66 + 0.1)
    m.ext("steel", [(-5, 2.6), (8, 3.6), (8.4, 4.5), (-4.6, 3.4)], 0.25, 0.05, x=1.8)
    # приклад
    m.ext("wood", [(-34, -8.2), (-31, -8.4), (-20, -2.6), (-9, 1.0), (-9, 5.0), (-20, 4.0), (-33.4, 3.0)],
          3.6, 1.1)
    m.ext("gunmetal", [(-35.2, -8.4), (-34, -8.4), (-33.4, 3.2), (-34.6, 3.2)], 3.7, 0.3)
    # цевьё и газовая трубка
    m.ext("wood", [(19, 0.4), (33, 1.0), (33, 4.3), (19, 4.3)], 4.2, 1.3)
    for s in (-1, 1):
        m.ext("darkwood", [(21, 2.0), (31, 2.3), (31, 3.0), (21, 2.7)], 0.2, 0.0, x=s * 2.1)
    m.cyl("wood", 20, 31, 6.0, 1.5)
    m.cyl("gunmetal", 19, 20.4, 5.6, 2.0)
    m.cyl("gunmetal", 31, 33, 5.8, 1.55)
    m.cyl("gunmetal", 33, 40, 6.1, 0.8)
    m.cyl("gunmetal", 32.6, 34.6, 3.4, 1.4)
    m.cyl("gunmetal", 33, 53, 3.4, 0.95)
    m.box("gunmetal", 39, 41.5, 2.6, 6.9, 1.7, 0.5)
    m.cyl("steel", 34, 52, 1.9, 0.25)
    m.box("gunmetal", 49.5, 52, 3.2, 5.6, 1.6, 0.4)
    m.cyl("black", 53, 56, 3.4, 1.2)
    m.cyl("black", 55.95, 56.05, 3.4, 0.6)
    for s in (-1, 1):
        m.box("gunmetal", 50, 51.6, 5.4, 9.7, 0.35, 0.05, x=s * 0.75)
    m.box("gunmetal", 17, 21, 5.2, 7.2, 2.4, 0.4)
    irons(m, 17.4, 50.6, 7.0, 5.6, 8.9)
    m.part("bolt")
    m.cylx("steel", 9.0, 4.8, 0.55, 1.6, 3.6)
    m.cylx("steel", 9.0, 4.8, 0.75, 3.4, 4.1)
    m.box("steel", 2, 10, 4.5, 5.2, 0.2, 0.02, x=1.7)
    m.part("mag")
    m.ext("gunmetal", [(8.8, 1.0), (15.6, 1.0), (16.6, -5.0), (19.2, -11.0), (23.6, -16.6), (19.4, -20.6),
                       (14.4, -14.4), (11.2, -7.0)], 2.5, 0.45)
    for s in (-1, 1):
        m.strip("steel", [(11.2, -0.6), (12.8, -6.0), (15.6, -12.0), (20.2, -18.2)], 0.45, 0.18, x=s * 1.27)
        m.strip("steel", [(13.6, -0.6), (15.0, -5.6), (17.8, -11.4), (21.9, -16.8)], 0.45, 0.18, x=s * 1.27)
    m.part("body")
    m.anchor("muzzle", 56.5, 3.4)
    m.anchor("left", 26, 1.0)
    m.anchor("eject", 6, 5.0, 2.2)
    m.anchor("mag", 14, -9)
    return m


def aug():
    m = Mesh()
    m.part("body")
    m.ext("olive", [(-32, -8), (-26, -8.5), (-18, -2.5), (-6, -2.0), (-3, 1.0), (10, 0.0), (19, 1.0),
                    (19, 6.6), (-30, 7.0), (-33, 5.0)], 4.6, 1.3)
    m.ext("rubber", [(-33.8, -8), (-32, -8), (-32.8, 5.2), (-34.4, 4.6)], 4.4, 0.6)
    m.ext("olive", [(-3, 1.4), (1.6, 1.4), (0.4, -4), (-1.4, -9), (-5.6, -8.2), (-4, -3)], 2.8, 0.7)
    m.strip("olive", [(-1.6, -9.0), (5.0, -8.4), (8.4, -5.0), (9.0, 0.6)], 1.0, 2.0)
    trigger(m, 3.0, 0.2)
    m.cyl("gunmetal", 18, 24, 4.6, 2.0)
    m.cyl("gunmetal", 24, 44, 4.6, 0.95)
    m.cyl("black", 44, 48.5, 4.6, 1.3)
    m.cyl("black", 48.45, 48.55, 4.6, 0.65)
    m.ext("black", [(20, 2.8), (23.6, 2.8), (22.6, -5.6), (19.4, -5.6)], 2.4, 0.7)
    # встроенный прицел-ручка
    m.box("black", -6, -3.5, 6.6, 9.6, 1.8, 0.4)
    m.box("black", 9, 11.5, 6.6, 9.6, 1.8, 0.4)
    m.tube("black", -9, 16, 11.0, 1.8, 1.45)
    m.tube("gunmetal", 13, 16.4, 11.0, 2.2, 1.75)
    m.tube("gunmetal", -9.4, -6, 11.0, 2.0, 1.6)
    m.anchor("sight", -9, 11.0)
    m.part("bolt")
    m.cylx("black", 12.0, 5.4, 0.7, -4.0, -2.2)
    m.part("mag")
    m.ext("steel", [(-21, -2.0), (-14, -2.0), (-12.6, -9), (-9.6, -15), (-15.4, -16.6), (-19, -9)], 2.4, 0.4)
    m.ext("black", [(-15.8, -16.5), (-9.4, -14.8), (-9.0, -16.0), (-15.4, -17.8)], 2.8, 0.3)
    m.part("body")
    m.anchor("muzzle", 49, 4.6)
    m.anchor("left", 21, -1.0)
    m.anchor("eject", -16, 4.0, 2.6)
    m.anchor("mag", -15, -9)
    return m


def famas():
    m = Mesh()
    m.part("body")
    m.ext("black", [(-29, -6.5), (-24, -7), (-15, -1.0), (-5, -1.0), (-2, 1.0), (12, 0.6), (27, 1.6), (27, 6.4),
                    (-28, 7.0), (-30, 4.0)], 4.2, 1.1)
    m.ext("rubber", [(-31, -6.6), (-29, -6.6), (-29.8, 6.4), (-31.6, 5.8)], 4.2, 0.6)
    grip_ar(m, "black")
    m.strip("black", [(-1.6, -8.4), (6.5, -7.0), (10.5, 0.8)], 0.7, 2.6)
    trigger(m, 3.0, 0.2)
    # длинная ручка-скоба
    m.strip("gunmetal", [(-12, 6.8), (-6, 12.6), (19, 12.6), (25, 6.2)], 1.5, 2.4)
    m.cyl("gunmetal", 27, 43, 4.2, 0.95)
    m.cyl("black", 40, 45, 4.2, 1.35)
    m.cyl("black", 44.95, 45.05, 4.2, 0.65)
    for s in (-1, 1):
        m.strip("steel", [(14, 2.0), (38, 2.4)], 0.6, 0.6, x=s * 1.9)
    irons(m, -6.0, 18.0, 13.0, 13.0, 15.0)
    m.part("bolt")
    m.box("steel", 6, 9, 8.0, 9.2, 1.4, 0.3)
    m.part("mag")
    m.ext("steel", [(-17, -1.0), (-9.6, -1.0), (-8.4, -13.5), (-15.6, -14.2)], 2.4, 0.4)
    m.box("black", -16, -8.2, -15.4, -13.6, 2.8, 0.4)
    m.part("body")
    m.anchor("muzzle", 45.5, 4.2)
    m.anchor("left", 17, 0.6)
    m.anchor("eject", -12, 4.0, 2.4)
    m.anchor("mag", -13, -8)
    return m


# ======================= снайперские =======================

def awp():
    m = Mesh()
    m.part("body")
    m.ext("olive", [(-36, -8.6), (-31, -8.8), (-20, -3.6), (-7, -5.6), (-3.6, -9.0), (0.4, -8.6), (1.4, -1.6),
                    (8, -0.6), (36, 0.4), (37, 1.6), (37, 3.8), (-14, 3.8), (-18, 5.4), (-34, 5.0), (-36, 4.0)],
          4.6, 1.2)
    m.ext("rubber", [(-38.4, -8.8), (-36, -8.8), (-36, 4.4), (-38.2, 4.4)], 4.4, 0.6)
    m.box("black", -32, -19, 5.0, 6.6, 3.0, 0.7)
    for s in (-1, 1):
        m.cylx("black", -26, -2.6, 1.3, s * 2.3 - 0.12, s * 2.3 + 0.12)
        m.cylx("steel", 30, 1.8, 0.5, s * 2.3 - 0.15, s * 2.3 + 0.15)
    guard(m, "black", 0.8, 7.6, -3.0, -0.4)
    trigger(m, 3.0, -0.4)
    m.cyl("gunmetal", -12, 14, 5.0, 1.9)
    m.cyl("gunmetal", 14, 76, 5.0, 1.25, r2=1.0)
    for f in range(20, 46, 6):
        m.cyl("black", f, f + 1.2, 5.0, 1.3, caps=False)
    m.box("black", 76, 83, 3.6, 6.4, 3.0, 0.6)
    for f in (77.2, 79.4, 81.6):
        m.box("steel", f, f + 0.9, 4.4, 5.6, 3.06, 0.0)
    m.cyl("black", 82.95, 83.05, 5.0, 0.55)
    m.strip("gunmetal", [(32, 0.6), (48, -1.0)], 0.9, 0.9, x=1.2)
    m.strip("gunmetal", [(32, 0.6), (48, -1.0)], 0.9, 0.9, x=-1.2)
    scope(m, -10, 26, 10.6, 1.7, mount_y=6.4)
    m.part("bolt")
    m.cyl("steel", -13.5, -5, 5.0, 1.15)
    m.strip("steel", [(-6.0, 4.8), (-6.6, 2.6)], 0.8, 0.9, x=3.0)
    m.cylx("steel", -6.0, 4.8, 0.55, 1.4, 3.4)
    m.cylx("black", -6.7, 2.2, 1.1, 2.4, 4.2)
    m.part("mag")
    m.ext("black", [(7.0, 1.0), (16.0, 1.0), (15.6, -6.0), (7.4, -6.6)], 2.8, 0.45)
    m.cyl("brass", 8.0, 14.0, 0.8, 0.7)
    m.part("body")
    m.anchor("muzzle", 83.5, 5.0)
    m.anchor("left", 24, 0.0)
    m.anchor("eject", 2, 6.0, 2.4)
    m.anchor("mag", 11, -4)
    return m


def svd():
    m = Mesh()
    m.part("body")
    m.ext("gunmetal", [(-11, 0.6), (17, 0.6), (17, 5.4), (-11, 5.4)], 3.0, 0.35)
    m.ext("gunmetal", [(-10, 5.3), (13, 5.3), (11, 7.0), (-9, 7.0)], 2.8, 0.9)
    # скелетный приклад
    m.strip("wood", [(-3.0, 0.2), (-4.8, -8.0)], 2.6, 2.8)
    m.strip("wood", [(-4.6, -7.6), (-14, -3.0), (-36, -8.0)], 2.2, 3.0)
    m.strip("wood", [(-10, 2.4), (-36, 1.6)], 2.6, 3.2)
    m.ext("wood", [(-37.5, -9.4), (-34, -9.2), (-33.4, 3.0), (-37.5, 3.2)], 3.4, 0.7)
    m.ext("black", [(-30, 2.8), (-18, 3.2), (-18, 5.0), (-30, 4.6)], 3.0, 0.8)
    m.ext("black", [(-38.6, -9.4), (-37.4, -9.4), (-37.4, 3.2), (-38.6, 3.2)], 3.5, 0.3)
    guard(m, "gunmetal", 0.8, 10, -2.6, 0.8)
    trigger(m, 3.0, 0.2)
    m.ext("wood", [(17, 0.6), (39, 1.6), (39, 5.8), (17, 5.8)], 3.8, 1.3)
    for i in range(5):
        for s in (-1, 1):
            m.box("black", 20 + i * 3.6, 22.4 + i * 3.6, 3.8, 4.7, 0.16, 0.0, x=s * 1.91)
    m.cyl("gunmetal", 39, 41, 4.2, 1.8)
    m.cyl("gunmetal", 40, 74, 3.6, 0.95, r2=0.85)
    m.cyl("gunmetal", 39, 48, 5.8, 0.65)
    m.box("gunmetal", 46.5, 49, 2.8, 6.4, 1.6, 0.4)
    m.cyl("black", 74, 82, 3.6, 1.25)
    for f in (75.5, 77.5, 79.5):
        m.box("steel", f, f + 0.9, 3.2, 4.0, 2.54, 0.0)
    m.box("gunmetal", 66, 68, 3.4, 8.0, 0.8, 0.2)
    scope(m, -8, 24, 10.8, 1.55, mount_y=6.6)
    m.part("bolt")
    m.cylx("steel", 8.0, 4.8, 0.55, 1.4, 3.4)
    m.cylx("steel", 8.0, 4.8, 0.75, 3.2, 3.9)
    m.part("mag")
    m.ext("gunmetal", [(7.0, 1.0), (15.4, 1.0), (16.6, -4.0), (18.6, -8.0), (10.6, -9.6), (8.4, -4.0)], 2.5, 0.4)
    m.cyl("brass", 8.0, 14.0, 0.9, 0.55)
    m.part("body")
    m.anchor("muzzle", 82.5, 3.6)
    m.anchor("left", 27, 1.4)
    m.anchor("eject", 5, 5.0, 2.0)
    m.anchor("mag", 12, -6)
    return m


def kar98k():
    m = Mesh()
    m.part("body")
    m.ext("wood", [(-37, -9.4), (-33, -9.6), (-12, -2.6), (-6, -3.4), (-2, -3.6), (2, -0.4), (14, 0.2),
                   (58, 1.6), (58, 4.0), (-4, 4.2), (-12, 2.4), (-36, 2.0)], 3.8, 1.3)
    m.ext("gunmetal", [(-38.2, -9.5), (-36.8, -9.6), (-35.8, 2.2), (-37.2, 2.2)], 3.9, 0.3)
    m.cyl("wood", 16, 52, 4.4, 1.55)
    guard(m, "gunmetal", 0.8, 8.0, -2.4, 0.2)
    trigger(m, 3.0, 0.0)
    m.cyl("gunmetal", -6, 16, 4.8, 1.6)
    m.cyl("gunmetal", 16, 73, 4.6, 0.95, r2=0.8)
    for f in (36, 54):
        m.box("gunmetal", f, f + 1.6, 1.2, 6.1, 4.0, 0.9)
    m.cyl("black", 72.95, 73.05, 4.6, 0.4)
    m.box("gunmetal", 16, 22, 5.6, 6.8, 2.0, 0.4)
    irons(m, 17.0, 70.0, 6.6, 5.4, 8.0)
    m.part("bolt")
    m.cyl("steel", -10, -2, 4.9, 1.05)
    m.strip("steel", [(-1.0, 4.6), (-1.6, 2.0)], 0.8, 0.9, x=3.0)
    m.cylx("steel", -1.0, 4.7, 0.55, 1.2, 3.4)
    m.cylx("steel", -1.7, 1.6, 0.9, 2.4, 3.9)
    m.part("mag")
    m.box("brass", 2, 9, 6.6, 8.4, 0.9, 0.2)
    m.box("steel", 2, 9, 6.2, 6.8, 1.2, 0.2)
    m.part("body")
    m.anchor("muzzle", 73.5, 4.6)
    m.anchor("left", 27, 1.4)
    m.anchor("eject", 3, 6.0, 2.0)
    m.anchor("mag", 5, 7)
    return m


# ======================= дробовики и пулемёт =======================

def m870():
    m = Mesh()
    m.part("body")
    m.ext("gunmetal", [(-8, 0.4), (14, 0.4), (14, 6.6), (11, 7.2), (-4, 7.2), (-8, 5.0)], 3.6, 0.8)
    m.ext("wood", [(-35, -8.6), (-31, -9.0), (-14, -2.6), (-7, -3.6), (-3.6, -5.6), (-2.0, -4.4), (0.4, 0.8),
                   (-8, 4.8), (-14, 3.2), (-34, 2.0)], 3.6, 1.2)
    m.ext("rubber", [(-37, -8.8), (-35, -8.8), (-34, 2.2), (-36, 2.2)], 3.8, 0.6)
    guard(m, "gunmetal", 0.6, 7.6, -2.0, 0.6)
    trigger(m, 3.0, 0.0)
    m.cyl("gunmetal", 14, 62, 5.6, 1.15)
    m.cyl("black", 61.95, 62.05, 5.6, 0.85)
    m.cyl("gunmetal", 14, 50, 2.8, 1.1)
    m.cyl("steel", 50, 52, 2.8, 1.35)
    m.box("gunmetal", 47, 49, 2.0, 6.6, 2.0, 0.6)
    m.cyl("brass", 59.5, 60.1, 7.0, 0.3)
    m.box("black", 2, 9, 3.4, 5.6, 0.2, 0.0, x=1.82)
    irons(m, -3.0, 59.4, 7.1, 6.6, 7.8)
    m.part("pump")
    m.cyl("wood", 24, 40, 2.8, 2.2)
    for i in range(7):
        m.cyl("darkwood", 25.5 + i * 2.0, 26.3 + i * 2.0, 2.8, 2.28, caps=False)
    for s in (-1, 1):
        m.box("steel", 13, 24, 2.6, 3.2, 0.3, 0.05, x=s * 1.4)
    m.part("mag")
    m.cyl("red", 1.0, 6.0, -0.4, 1.0)
    m.cyl("brass", -0.4, 1.0, -0.4, 1.08)
    m.part("body")
    m.anchor("muzzle", 62.5, 5.6)
    m.anchor("left", 32, 1.0)
    m.anchor("eject", 5, 4.6, 2.2)
    m.anchor("mag", 4, -0.5)
    return m


def saiga12():
    m = Mesh()
    m.part("body")
    m.ext("gunmetal", [(-9, 0.6), (18, 0.6), (18, 5.8), (-9, 5.8)], 3.6, 0.4)
    m.ext("gunmetal", [(-8, 5.7), (14, 5.7), (12, 7.6), (-6, 7.6)], 3.4, 1.1)
    grip_ar(m, "black")
    guard(m, "gunmetal", 0.8, 7.6, -2.2, 0.8)
    trigger(m, 3.0, 0.2)
    m.ext("black", [(-33, -6.6), (-28, -6.0), (-20, -0.6), (-9, 1.2), (-9, 5.4), (-32, 4.2)], 3.4, 0.9)
    m.ext("black", [(18, 0.6), (34, 1.2), (34, 4.8), (18, 4.8)], 4.6, 1.4)
    m.cyl("black", 18, 33, 6.4, 1.6)
    m.rail("black", 19, 32, 7.8, 1.8)
    m.cyl("gunmetal", 34, 56, 3.8, 1.2)
    m.box("gunmetal", 40, 42.4, 3.0, 7.4, 2.0, 0.5)
    m.cyl("black", 56, 60, 3.8, 1.55)
    m.cyl("black", 59.95, 60.05, 3.8, 0.9)
    m.box("gunmetal", 48, 50, 4.6, 6.2, 1.6, 0.3)
    irons(m, -2.0, 48.6, 7.5, 6.1, 9.0)
    m.part("bolt")
    m.cylx("steel", 8.0, 4.8, 0.6, 1.7, 3.8)
    m.part("mag")
    m.ext("black", [(8.0, 1.0), (16.6, 1.0), (18.4, -8), (21.4, -15.6), (13.2, -17.6), (10.2, -8.5)], 3.2, 0.55)
    m.cyl("red", 9.0, 14.0, 1.0, 0.9)
    m.part("body")
    m.anchor("muzzle", 60.5, 3.8)
    m.anchor("left", 25, 1.0)
    m.anchor("eject", 6, 5.2, 2.4)
    m.anchor("mag", 14, -9)
    return m


def m249():
    m = Mesh()
    m.part("body")
    m.box("gunmetal", -10, 24, 0.6, 7.4, 4.4, 0.7)
    m.ext("black", [(-4, 7.3), (14, 7.3), (13, 8.6), (-3, 8.6)], 4.0, 0.8)
    m.rail("black", -2, 13, 8.5)
    grip_ar(m, "black")
    guard(m, "black", 0.8, 7.0, -2.2, 0.8)
    trigger(m, 3.0, 0.2)
    m.ext("black", [(-33, -8.0), (-29, -8.0), (-21, -1.0), (-10, 1.0), (-10, 6.6), (-33, 6.0)], 3.8, 1.0)
    m.box("black", 24, 36, 0.8, 4.6, 5.0, 1.4)
    m.cyl("gunmetal", 24, 36, 5.8, 1.6)
    for i in range(5):
        m.cyl("black", 25.5 + i * 2.2, 26.7 + i * 2.2, 5.8, 1.72, caps=False)
    m.cyl("gunmetal", 36, 60, 5.2, 1.05)
    m.cyl("gunmetal", 34, 44, 3.0, 0.75)
    m.box("gunmetal", 43, 46, 2.2, 6.4, 1.8, 0.4)
    m.cyl("black", 60, 65, 5.2, 1.45)
    m.cyl("black", 64.95, 65.05, 5.2, 0.6)
    m.strip("black", [(12, 8.6), (18, 11.6), (25, 9.6)], 1.0, 1.2, x=2.8)
    for s in (-1, 1):
        m.strip("steel", [(36, 1.6), (54, 1.2)], 0.7, 0.7, x=s * 1.6)
    irons(m, -8.0, 44.0, 7.3, 6.3, 10.0)
    m.part("bolt")
    m.cylx("steel", 6.0, 3.6, 0.6, 2.1, 4.0)
    m.part("mag")
    m.box("olive", 5, 17, -13.0, -1.6, 8.6, 1.0)
    m.box("black", 5.5, 16.5, -1.8, 0.8, 3.0, 0.4)
    for s in (-1, 1):
        m.box("white", 8, 14, -8.0, -7.0, 0.14, 0.0, x=s * 4.3)
    for i in range(6):
        m.cyl("brass", 9, 13.5, 1.2 + i * 0.85, 0.42, x=-2.6 - 0.15 * i, n=8)
    m.part("body")
    m.anchor("muzzle", 65.5, 5.2)
    m.anchor("left", 29, 0.6)
    m.anchor("eject", 6, 2.0, 2.6)
    m.anchor("mag", 11, -8)
    return m


GUNS = {
    "glock17": glock, "usp45": usp, "m9": m9, "deagle": deagle, "revolver": revolver,
    "mp5": mp5, "ump45": ump45, "p90": p90, "uzi": uzi,
    "ak47": ak47, "m4a1": m4a1, "m16a4": m16a4, "scar_h": scar, "aug": aug, "famas": famas,
    "awp": awp, "svd": svd, "kar98k": kar98k,
    "m870": m870, "saiga12": saiga12, "m249": m249,
}

# ======================= патроны =======================
# (длина гильзы, радиус, длина пули, радиус пули, горлышко, материал пули)
AMMO = {
    "ammo_9mm": (1.9, 0.50, 1.1, 0.45, False, "copper"),
    "ammo_45acp": (2.3, 0.61, 0.95, 0.57, False, "copper"),
    "ammo_50ae": (3.3, 0.69, 1.2, 0.63, False, "copper"),
    "ammo_357": (3.3, 0.48, 0.9, 0.45, False, "lead"),
    "ammo_57": (2.9, 0.40, 1.6, 0.29, True, "black"),
    "ammo_556": (4.5, 0.48, 1.8, 0.29, True, "copper"),
    "ammo_762x39": (3.9, 0.56, 1.7, 0.39, True, "copper"),
    "ammo_762x51": (5.1, 0.60, 2.1, 0.39, True, "copper"),
    "ammo_338": (6.9, 0.73, 2.7, 0.43, True, "copper"),
    "ammo_12gauge": None,
}


def cartridge(m, spec, x, y, f):
    if spec is None:  # ружейный патрон
        m.cyl("brass", f - 3.4, f - 3.15, y, 1.12, x=x)
        m.cyl("brass", f - 3.15, f - 1.6, y, 1.02, x=x)
        m.cyl("red", f - 1.6, f + 3.0, y, 1.0, x=x)
        m.cyl("red", f + 3.0, f + 3.4, y, 1.0, x=x, r2=0.82)
        m.cyl("darkwood", f + 3.4, f + 3.45, y, 0.6, x=x)
        return
    case, r, bl, br, neck, tip = spec
    f0 = f - (case + bl) / 2
    m.cyl("brass", f0, f0 + 0.22, y, r * 1.06, x=x)
    m.cyl("brass", f0 + 0.22, f0 + 0.42, y, r * 0.82, x=x, caps=False)
    body_end = f0 + case - (case * 0.28 if neck else 0)
    m.cyl("brass", f0 + 0.42, body_end, y, r, x=x, r2=r * 0.96)
    if neck:
        m.cyl("brass", body_end, body_end + case * 0.11, y, r * 0.96, x=x, r2=br * 1.08)
        m.cyl("brass", body_end + case * 0.11, f0 + case, y, br * 1.08, x=x)
    end = f0 + case
    m.cyl(tip, end, end + bl * 0.35, y, br, x=x, caps=False)
    m.cyl(tip, end + bl * 0.35, end + bl * 0.72, y, br, x=x, r2=br * 0.72, caps=False)
    m.cyl(tip, end + bl * 0.72, end + bl, y, br * 0.72, x=x, r2=br * 0.12)


def ammo_mesh(name):
    m = Mesh()
    spec = AMMO[name]
    r = 1.0 if spec is None else spec[1]
    length = 6.8 if spec is None else spec[0] + spec[2]
    m.part("body")
    # три патрона "веером" - так предмет читается в инвентаре
    cartridge(m, spec, 0, 0, 0)
    cartridge(m, spec, -r * 2.5, -r * 0.6, -length * 0.08)
    cartridge(m, spec, r * 2.5, -r * 0.6, -length * 0.08)
    m.part("single")
    cartridge(m, spec, 0, 0, 0)
    m.part("casing")
    if spec is None:
        cartridge(m, None, 0, 0, 0)
    else:
        case = spec[0]
        m.cyl("brass", -case / 2, -case / 2 + 0.22, 0, r * 1.06)
        m.cyl("brass", -case / 2 + 0.22, case / 2, 0, r, r2=r * 0.9, caps=False)
    return m


def main():
    os.makedirs(OUT, exist_ok=True)
    meshes = {n: fn() for n, fn in GUNS.items()}
    meshes.update({n: ammo_mesh(n) for n in AMMO})
    for name, mesh in meshes.items():
        with open(os.path.join(OUT, name + ".json"), "w") as fh:
            json.dump(mesh.export(), fh, separators=(",", ":"))
    total = sum(len(p) // 32 for m in meshes.values() for p in m.parts.values())
    print(f"{len(meshes)} моделей, {total} полигонов")


if __name__ == "__main__":
    main()
