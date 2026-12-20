"""Barra «Más sencilla ↔ Más completa» (usuario, 2026-11-29), la misma en el editor (panel Generar) y en el importador
(una por instrumento).

Valor v de -13 a +3:
  0      tal cual lo escribe el modelo (lo más preciso)
  +1..+3 umbral del modelo ×0,9 / ×0,8 / ×0,7: entran notas que oye con menos seguridad (más notas, algo menos fiable)
  -1..-13 niveles de «Simplificar» del editor sobre lo generado: -1 Moderado, -2 Alto, -3..-12 «entre» 1..10, -13 Extremo.
          Solo QUITA notas (y reduce acordes / colas cortas): las que quedan siguen donde el modelo las oyó.

simplificar() es una copia fiel de calcSimp/planSimp de editor.html: si cambia allí, cambiarla aquí.
"""
import bisect
import numpy as np

DETALLE = [1.0, 0.9, 0.8, 0.7]
MIN, MAX = -13, 3
MAX_DENS = {"drums": 13, "bass": 12, "guitar": 12, "vocals": 6}   # = importar.MAX_DENS (Wake Up Dead, Experto)
RAPIDO_MS = 120


def _round(x): return int(np.floor(x + 0.5))                    # Math.round de JS (round() de Python: 4,5 -> 4)


SIMP_ALTO = {"nombre": "Alto", "racha": 1, "f": 0.60, "gap": 120, "acorde": 2, "colas": 240}
SIMP_EXT = {"nombre": "Extremo", "racha": 1, "f": 0.45, "gap": 200, "acorde": 1, "colas": 480}
SIMP = ([{"nombre": "Moderado", "racha": 3, "f": 0.75, "gap": 0, "acorde": 3, "colas": 0}, SIMP_ALTO]
        + [{"nombre": f"Entre alto y extremo {k}", "entre": k / 11, "acordesFuera": k / 11, "acorde": 2,
            "colas": _round(240 + 240 * k / 11)} for k in range(1, 11)]
        + [SIMP_EXT])


def factor(v):
    """Multiplicador del umbral del modelo para el valor v de la barra (1 si v <= 0)."""
    v = int(v or 0)
    return DETALLE[min(v, MAX)] if v > 0 else 1.0


def nombre(v):
    v = int(v or 0)
    if v == 0: return "tal cual"
    if v > 0: return f"más completa +{v}"
    return "más sencilla: " + SIMP[min(-v, -MIN) - 1]["nombre"]


def _bits(x): return bin(x).count("1")



class _Ctx:
    def __init__(self, mapa, y, sr, inst):
        T = mapa["tempo"]; self.tk = [r[0] for r in T]; self.T = T
        self.bars = [b[0] for b in mapa["compases"]]
        self.inst = inst
        m = np.abs(np.asarray(y, np.float32))
        if m.ndim > 1: m = m[:, 0]
        n = int(np.ceil(len(m) * 100 / sr)); pk = np.zeros(n, np.float32)
        for i in range(n):                                        # picos cada 10 ms, como loadAudio() del editor
            a, b = int(i * sr / 100), min(len(m), int((i + 1) * sr / 100))
            if b > a: pk[i] = m[a:b].max()
        self.pk = pk; mx = float(pk.max()) if n else 0.0; self.norm = 1 / mx if mx > 0 else 1.0

    def ms(self, t):
        r = self.T[max(0, bisect.bisect_right(self.tk, t) - 1)]
        return r[1] + (t - r[0]) * r[2]

    def pos(self, t):                                            # = posStrength
        rel = t - self.bars[max(0, bisect.bisect_right(self.bars, t) - 1)]
        if rel == 0: return 100
        if rel % 480 == 0: return 50
        if rel % 240 == 0: return 25
        if rel % 120 == 0: return 10
        return 0

    def fuerza(self, ms):                                        # = fuerzaAudio
        i0 = int(ms // 10); a = max(0, i0 - 1); b = min(len(self.pk), i0 + 4)
        return min(1.0, float(self.pk[a:b].max()) * self.norm) if b > a else 0.0


def _plan(c, P, r):
    keep = sorted(r, key=lambda g: g["t"])
    ms = {g["t"]: c.ms(g["t"]) for g in keep}
    amp = {g["t"]: c.fuerza(ms[g["t"]]) for g in keep}

    def val(i):
        g = keep[i]; p = keep[i - 1] if i > 0 else None; q = keep[i + 1] if i + 1 < len(keep) else None
        v = c.pos(g["t"]) + (30 if _bits(g["lanes"]) > 1 else 0) + (40 if g["len"] >= 240 else 0) + 45 * amp[g["t"]]
        if not p or p["lanes"] != g["lanes"]: v += 15
        if p and p["lanes"] == g["lanes"] and ms[g["t"]] - ms[p["t"]] < RAPIDO_MS * 1.5: v -= 25
        if q and q["lanes"] == g["lanes"] and ms[q["t"]] - ms[g["t"]] < RAPIDO_MS * 1.5: v -= 10
        if i == 0 or i == len(keep) - 1: v += 15
        return v

    def peor(lo, hi):
        bi, bv = -1, 1e9
        for i in range(lo, hi + 1):
            v = val(i)
            if v < bv or (v == bv and keep[i]["t"] % 480): bv, bi = v, i
        return bi

    lim = max(2, _round(MAX_DENS.get(c.inst, 12) * P["f"]))
    guard = 0
    while guard < 20000 and len(keep) > 1:
        guard += 1; quita = -1
        if P["gap"]:
            for i in range(1, len(keep)):
                if ms[keep[i]["t"]] - ms[keep[i - 1]["t"]] < P["gap"]: quita = peor(i - 1, i); break
        if quita < 0:
            a = 0
            for i in range(1, len(keep) + 1):
                sigue = i < len(keep) and ms[keep[i]["t"]] - ms[keep[i - 1]["t"]] < RAPIDO_MS
                if not sigue:
                    if i - a > P["racha"]: quita = peor(a, i - 1); break
                    a = i
        if quita < 0:
            j = 0
            for i in range(len(keep)):
                while j < len(keep) and ms[keep[j]["t"]] < ms[keep[i]["t"]] + 1000: j += 1
                if j - i > lim: quita = peor(i, j - 1); break
        if quita < 0: break
        keep.pop(quita)
    return keep


def simplificar(gemas, v, mapa, y, sr, inst):
    """Lista nueva de gemas con el nivel v (< 0) aplicado; si v >= 0, una copia sin tocar."""
    v = int(v or 0)
    r = [dict(g) for g in gemas]
    if v >= 0 or not r: return r
    P = SIMP[min(-v, -MIN) - 1]
    c = _Ctx(mapa, y, sr, inst)
    if "entre" in P:
        A = _plan(c, SIMP_ALTO, r); E = {g["t"] for g in _plan(c, SIMP_EXT, r)}
        valor = lambda g: (c.pos(g["t"]) + (30 if _bits(g["lanes"]) > 1 else 0) + (40 if g["len"] >= 240 else 0)
                           + 45 * c.fuerza(c.ms(g["t"])))
        cand = sorted((g for g in A if g["t"] not in E), key=lambda g: (valor(g), -(g["t"] % 480)))
        fuera = {g["t"] for g in cand[:_round(len(cand) * P["entre"])]}
        keep = [g for g in A if g["t"] not in fuera]
    else:
        keep = _plan(c, P, r)
    solos = set()
    if P.get("acordesFuera"):
        kms = [c.ms(g["t"]) for g in keep]
        dens = []
        for i, m in enumerate(kms):
            n = 0; j = i - 1
            while j >= 0 and kms[j] > m - 600: n += 1; j -= 1
            j = i + 1
            while j < len(kms) and kms[j] < m + 600: n += 1; j += 1
            dens.append(n)
        cands = [(g, i) for i, g in enumerate(keep) if _bits(g["lanes"]) >= 2]
        cands.sort(key=lambda gi: c.pos(gi[0]["t"]) + 45 * c.fuerza(kms[gi[1]]) + (40 if gi[0]["len"] >= 240 else 0)
                   - 9 * dens[gi[1]])
        solos = {g["t"] for g, _ in cands[:_round(len(cands) * P["acordesFuera"])]}
    orig = [g["lanes"] for g in keep]                            # el editor mira la nota anterior SIN reducir
    for i, g in enumerate(keep):
        tope = 1 if g["t"] in solos else P["acorde"]
        if _bits(g["lanes"]) > tope:
            prev = orig[i - 1] if i > 0 else 0
            bits = [l for l in range(4) if g["lanes"] & (1 << l)]
            bits.sort(key=lambda l: ((1 if prev & (1 << l) else 0), l))
            g["lanes"] = sum(1 << l for l in bits[:tope])
        if 0 < g["len"] < P["colas"]: g["len"] = 0
    return keep


def aplicar(pj, inst, v, y, sr, mapa=None):
    """Aplica el nivel v (< 0) a las 4 dificultades de inst en el proyecto. Devuelve [(antes, después)] por dificultad."""
    import proyecto as P_
    if int(v or 0) >= 0: return []
    mapa = mapa or P_.mapa_tiempo(pj)
    out = []
    for d in range(4):
        tr = pj["niveles"][d][inst]; n0 = len(tr["gemas"])
        tr["gemas"] = simplificar(tr["gemas"], v, mapa, y, sr, inst) or tr["gemas"]
        out.append((n0, len(tr["gemas"])))
    return out


def parse(texto):
    """«guitar=-3,bass=0,drums=2,vocals=0» -> {inst: v} (lo que no se entiende, 0)."""
    out = {}
    for parte in (texto or "").split(","):
        if "=" not in parte: continue
        k, v = parte.split("=", 1)
        try: out[k.strip()] = max(MIN, min(MAX, int(float(v))))
        except ValueError: pass
    return out
