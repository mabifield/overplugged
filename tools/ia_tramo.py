"""RELLENAR TRAMO «POR IA» — propone notas para un tramo vacío aprendiendo de las que ya están hechas.

No es un modelo externo: analiza el audio de la pista (ataques, tono, bandas de frecuencia, cuánto se sostiene cada
sonido) y APRENDE de las notas de referencia (las de la misma pista y dificultad, o las de un tramo de referencia):
  * densidad: notas por segundo «con sonido» en la referencia -> cuántas poner en el tramo;
  * rejilla: la más gruesa que encaja con casi todas las notas de referencia;
  * separación mínima entre notas: la habitual en la referencia;
  * carril: vecinos más cercanos (k-NN) sobre rasgos del audio en cada nota de referencia (tono absoluto, tono
    relativo a la frase, bandas grave/medio/agudo). Elige el juego de rasgos que mejor acierta la propia referencia;
  * notas largas: umbral de «cuánto se sostiene el sonido» que mejor separa largas y cortas en la referencia.

Uso desde el editor (POST /api/ia_tramo) o en consola:
    python ia_tramo.py <ZNOMBRE> <instrumento> <nivel 0-3> <seg_ini> <seg_fin>
"""
import os, sys, json, math
import numpy as np
import soundfile as sf
from scipy.signal import stft

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.dirname(HERE)   # customs/ (carpetas Z<NOMBRE>)
HOP_S = 0.01                       # 10 ms por cuadro
TAIL_GAP = 120
BANDAS = {"grave": (40, 250), "medio": (250, 2000), "agudo": (2000, 8000), "voz": (200, 4000)}
BANDA_ATAQUE = {"vocals": "voz", "bass": "grave", "drums": None, "guitar": None}
CON_TONO = {"vocals", "bass", "guitar"}

_cache = {}


# ------------------------------------------------------------------------------------------------ audio
def rasgos_audio(path):
    """Envolventes por cuadro de 10 ms (en caché por archivo): flujo espectral por bandas, energía, señal."""
    key = (path, os.path.getmtime(path))
    if key in _cache:
        return _cache[key]
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    hop = int(sr * HOP_S); nfft = 2048
    n_fr = len(x) // hop
    flux = {b: np.zeros(n_fr, np.float32) for b in BANDAS}
    flux["todo"] = np.zeros(n_fr, np.float32)
    chunk = hop * 6000                                       # 60 s por trozo, para no gastar memoria
    for c0 in range(0, len(x), chunk):
        a = max(0, c0 - nfft); seg = x[a:c0 + chunk + nfft]
        if len(seg) < nfft: break
        f, t, Z = stft(seg, fs=sr, nperseg=nfft, noverlap=nfft - hop, boundary=None, padded=False)
        mag = np.log1p(np.abs(Z).astype(np.float32) * 100)
        fr0 = (a + nfft // 2) // hop                          # cuadro global del primer cuadro del trozo
        for b, (lo, hi) in list(BANDAS.items()) + [("todo", (30, 12000))]:
            e = mag[(f >= lo) & (f < hi)].sum(axis=0)
            fl = np.maximum(0, np.diff(e, prepend=e[0]))
            i0 = max(fr0, c0 // hop); i1 = min(n_fr, fr0 + len(fl))
            if i1 > i0:
                flux[b][i0:i1] = fl[i0 - fr0:i1 - fr0]
    rms = np.sqrt(np.convolve(x.astype(np.float64) ** 2, np.ones(hop * 3) / (hop * 3), mode="same"))[::hop][:n_fr]
    d = {"x": x, "sr": sr, "hop": hop, "flux": flux, "rms": rms.astype(np.float32),
         "sonando": rms > max(np.percentile(rms, 55), 1e-4)}
    _cache.clear(); _cache[key] = d
    return d


def tono(A, s):
    """Tono (Hz) cerca del instante s con YIN rápido (FFT); None si no hay tono claro."""
    x, sr = A["x"], A["sr"]
    i0 = int((s + 0.03) * sr); seg = x[i0:i0 + 4096].astype(np.float64)
    if len(seg) < 4096 or np.abs(seg).max() < 1e-4: return None
    seg = seg - seg.mean(); w = 2048; tmax = int(sr / 70)
    a = seg[:w]
    # diferencia d(tau) = sum (a - b_tau)^2 vía correlación por FFT
    corr = np.fft.irfft(np.fft.rfft(seg, 8192) * np.conj(np.fft.rfft(a, 8192)), 8192)[:tmax]
    e_a = np.sum(a * a); cs = np.concatenate([[0], np.cumsum(seg * seg)])
    e_b = cs[np.arange(tmax) + w] - cs[np.arange(tmax)]
    dd = e_a + e_b - 2 * corr; dd[0] = 0
    cm = dd[1:] * np.arange(1, tmax) / np.maximum(np.cumsum(dd[1:]), 1e-12)
    lo = int(sr / 1100)
    tau = int(np.argmin(cm[lo:]) + lo)
    if cm[tau] > 0.4: return None
    return sr / (tau + 1)


def env_ataque(A, inst):
    b = BANDA_ATAQUE.get(inst)
    e = A["flux"][b] if b else A["flux"]["todo"]
    return e


def fuerza(e, s, r=4):
    i = int(round(s / HOP_S)); return float(e[max(0, i - r):i + r + 1].max()) if i < len(e) else 0.0


def sostiene(A, s, hasta):
    """Segundos que el sonido sigue fuerte tras s (hasta la nota siguiente como mucho)."""
    rms = A["rms"]; i = int(s / HOP_S) + 2
    if i >= len(rms): return 0.0
    ref = rms[max(0, i - 2):i + 6].max() * 0.35
    j = i
    lim = min(len(rms), int(hasta / HOP_S))
    while j < lim and rms[j] > ref: j += 1
    return (j - int(s / HOP_S)) * HOP_S


# ------------------------------------------------------------------------------------------------ tiempo
class Mapa:
    def __init__(self, mapa):
        self.T = mapa["tempo"]; self.B = mapa["compases"]
        self.tk = np.array([r[0] for r in self.T]); self.ms = np.array([r[1] for r in self.T])

    def ms_de(self, t):
        i = int(np.searchsorted(self.tk, t, "right") - 1); r = self.T[max(i, 0)]
        return r[1] + (t - r[0]) * r[2]

    def tick_de(self, ms):
        i = int(np.searchsorted(self.ms, ms, "right") - 1); r = self.T[max(i, 0)]
        return r[0] + (ms - r[1]) / r[2]

    def inicio_compas(self, t):
        i = 0
        for k, (a, _) in enumerate(self.B):
            if a <= t: i = k
            else: break
        return self.B[i][0]


# ------------------------------------------------------------------------------------------------ aprender
def rasgos_nota(A, inst, s, frase):
    """Vector de rasgos del audio en el instante s. frase = mediana del tono (log2) alrededor."""
    p = tono(A, s) if inst in CON_TONO else None
    lp = math.log2(p) if p else None
    i = int(s / HOP_S); sl = slice(max(0, i - 2), i + 5)
    bandas = [float(A["flux"][b][sl].max()) for b in ("grave", "medio", "agudo")]
    tot = sum(bandas) or 1.0
    return {"lp": lp, "rel": (lp - frase) if (lp is not None and frase is not None) else None,
            "bandas": [b / tot for b in bandas]}


def mediana_frase(tonos, s, rad=4.0):
    v = [lp for (t, lp) in tonos if lp is not None and abs(t - s) <= rad]
    return float(np.median(v)) if len(v) >= 2 else None


JUEGOS = {
    "tono": lambda r: [r["lp"]] if r["lp"] is not None else None,
    "tono+frase": lambda r: [r["lp"], 2.0 * r["rel"]] if r["rel"] is not None else None,
    "frase": lambda r: [r["rel"]] if r["rel"] is not None else None,
    "bandas": lambda r: [3 * b for b in r["bandas"]],
    "tono+bandas": lambda r: ([r["lp"]] + [b for b in r["bandas"]]) if r["lp"] is not None else None,
}


def knn(ref, v, k=5, excl=None):
    d = []
    for j, (u, lanes) in enumerate(ref):
        if j == excl or u is None: continue
        d.append((sum((a - b) ** 2 for a, b in zip(u, v)), lanes))
    if not d: return None
    d.sort(key=lambda z: z[0]); vot = {}
    for w, (dist, lanes) in enumerate(d[:k]):
        vot[lanes] = vot.get(lanes, 0) + 1.0 / (1 + w)
    return max(vot, key=vot.get)


def elegir_juego(ref_r, ref_lanes, inst):
    """Prueba cada juego de rasgos dejando una nota fuera (leave-one-out) y se queda con el que más acierta."""
    mejor = (None, -1.0)
    for nombre, fn in JUEGOS.items():
        if inst not in CON_TONO and "tono" in nombre or inst not in CON_TONO and nombre == "frase": continue
        vs = [fn(r) for r in ref_r]
        ok = [i for i, v in enumerate(vs) if v is not None]
        if len(ok) < max(6, 0.6 * len(vs)): continue
        ref = [(vs[i], ref_lanes[i]) for i in ok]
        acc = np.mean([knn(ref, ref[j][0], excl=j) == ref[j][1] for j in range(len(ref))])
        if acc > mejor[1]: mejor = (nombre, float(acc))
    return mejor


def aprender_rejilla(mp, ticks):
    for g in (480, 240, 160, 120, 80, 60, 40, 30):
        if np.mean([(t - mp.inicio_compas(t)) % g == 0 for t in ticks]) >= 0.85:
            return g
    return 30


def denso(ms_list, m, lim):
    """¿Añadir una nota en m haría que algún segundo tenga más notas que el máximo oficial?"""
    v = sorted(ms_list + [m])
    for a in v:
        if a > m or a < m - 1000: continue
        if sum(1 for b in v if a <= b < a + 1000) > lim: return True
    return False


def bitCount1(l):
    return bin(l).count("1") == 1


# ------------------------------------------------------------------------------------------------ principal
def proponer(pj, mapa, wav, inst, nivel, ms0, ms1, ref_rango=None, max_dens=None):
    mp = Mapa(mapa)
    A = rasgos_audio(wav)
    gem = pj["niveles"][nivel][inst]["gemas"]
    en = lambda g, a, b: a <= mp.ms_de(g["t"]) < b
    if ref_rango:
        ref = [g for g in gem if en(g, *ref_rango) and not en(g, ms0, ms1)]
    else:   # por defecto: lo hecho cerca (30 s a cada lado); si es poco, toda la pista
        ref = [g for g in gem if en(g, ms0 - 30000, ms1 + 30000) and not en(g, ms0, ms1)]
        if len(ref) < 12:
            ref = [g for g in gem if not en(g, ms0, ms1)]
        else:
            ref_rango = (ms0 - 30000, ms1 + 30000)
    dentro = [g for g in gem if en(g, ms0, ms1)]
    info = {"referencia": len(ref)}
    if len(ref) < 8:
        return {"ok": False, "error": f"Hacen falta al menos 8 notas de referencia en esta pista y dificultad (hay {len(ref)})."}
    e = env_ataque(A, inst); son = A["sonando"]
    ref_s = [mp.ms_de(g["t"]) / 1000 for g in ref]

    # ---- densidad: notas por segundo con sonido, medida en las zonas de la referencia
    def seg_sonando(a, b):
        return float(son[int(a / HOP_S):int(b / HOP_S)].sum() * HOP_S)
    if ref_rango:
        act_ref = seg_sonando(max(0, ref_rango[0]) / 1000, ref_rango[1] / 1000)
        if ref_rango[0] < ms1 and ref_rango[1] > ms0:         # el tramo a rellenar no cuenta
            act_ref -= seg_sonando(max(ms0, ref_rango[0]) / 1000, min(ms1, ref_rango[1]) / 1000)
    else:   # solo cuenta el audio cerca de las notas (si un trozo está sin hacer, no baja la media)
        marca = np.zeros(len(son), bool)
        for s in ref_s: marca[max(0, int((s - 2) / HOP_S)):int((s + 2) / HOP_S)] = True
        act_ref = float((son & marca).sum() * HOP_S)
    dens = len(ref) / max(act_ref, 1.0)
    act_new = seg_sonando(ms0 / 1000, ms1 / 1000)
    objetivo = max(0, int(round(dens * act_new)) - len(dentro))
    info.update(densidad=round(dens, 2), segundos_con_sonido=round(act_new, 1))

    # ---- rejilla y separación mínima
    ref_t = sorted(g["t"] for g in ref)
    rej = aprender_rejilla(mp, ref_t)
    gaps = [mp.ms_de(b) - mp.ms_de(a) for a, b in zip(ref_t, ref_t[1:]) if b > a]
    min_gap = max(60.0, float(np.percentile(gaps, 8))) if gaps else 120.0
    info.update(rejilla=rej, separacion_ms=round(min_gap))

    # ---- umbral de ataque: las notas de referencia caen en ataques; el 20 % más flojo marca el mínimo
    f_ref = [fuerza(e, s) for s in ref_s]
    umbral = float(np.percentile(f_ref, 15)) * 0.8

    # ---- candidatos: picos de ataque en el tramo con sonido
    i0, i1 = int(ms0 / 1000 / HOP_S), min(len(e) - 1, int(ms1 / 1000 / HOP_S))
    cand = []
    for i in range(max(1, i0), i1):
        if e[i] >= e[i - 1] and e[i] >= e[i + 1] and e[i] > umbral and son[min(i + 3, len(son) - 1)]:
            cand.append((float(e[i]), i * HOP_S))
    cand.sort(reverse=True)
    ocupados = [mp.ms_de(g["t"]) for g in dentro]
    fuera_cerca = [mp.ms_de(g["t"]) for g in gem if ms0 - 1000 <= mp.ms_de(g["t"]) < ms0 or ms1 <= mp.ms_de(g["t"]) < ms1 + 1000]
    elegidos = []
    for v, s in cand:
        if len(elegidos) >= objetivo: break
        t = mp.tick_de(s * 1000)
        cb = mp.inicio_compas(int(t))
        tq = int(cb + round((t - cb) / rej) * rej)
        m = mp.ms_de(tq)
        if not (ms0 <= m < ms1): continue
        if any(abs(m - o) < min_gap for o in ocupados): continue
        if max_dens and denso(ocupados + fuera_cerca, m, max_dens): continue
        ocupados.append(m); elegidos.append((tq, s))
    elegidos.sort()

    # ---- carriles: k-NN sobre rasgos del audio
    todos_s = sorted(ref_s + [s for _, s in elegidos])
    tonos = [(s, (math.log2(p) if (p := tono(A, s)) else None)) for s in todos_s] if inst in CON_TONO else []
    tdict = dict(tonos)
    def rasgos(s):
        r = rasgos_nota(A, inst, s, mediana_frase(tonos, s) if tonos else None)
        if inst in CON_TONO:
            lp = tdict.get(s); r["lp"] = lp
            fr = mediana_frase(tonos, s); r["rel"] = (lp - fr) if (lp is not None and fr is not None) else None
        return r
    ref_ord = sorted(ref, key=lambda g: g["t"])
    ref_r = [rasgos(s) for s in ref_s]
    ref_l = [g["lanes"] for g in ref]
    juego, acierto = elegir_juego(ref_r, ref_l, inst)
    # ---- alternativa «contorno»: el carril sube/baja según cuánto sube/baja el tono respecto a la nota anterior
    tcache = dict(tdict)
    def tono_lp(s):
        if s not in tcache:
            p = tono(A, s); tcache[s] = math.log2(p) if p else None
        return tcache[s]
    idx = lambda l: (l & -l).bit_length() - 1             # carril más bajo de la nota (0-3)
    pares = []
    if inst in CON_TONO:
        for k in range(1, len(ref_ord)):
            g0, g1 = ref_ord[k - 1], ref_ord[k]
            s0, s1 = mp.ms_de(g0["t"]) / 1000, mp.ms_de(g1["t"]) / 1000
            p0, p1 = tono_lp(s0), tono_lp(s1)
            if s1 - s0 <= 2.5 and p0 is not None and p1 is not None:
                pares.append(([12 * (p1 - p0) / 3.0], idx(g1["lanes"]) - idx(g0["lanes"]), idx(g0["lanes"]), g1["lanes"]))
    acc_c = -1.0
    if len(pares) >= 6:
        base_c = [(v, dl) for v, dl, _, _ in pares]
        acc_c = float(np.mean([1 << max(0, min(3, l0 + (knn(base_c, v, excl=j) or 0))) == lanes
                               for j, (v, dl, l0, lanes) in enumerate(pares)]))
    contorno = acc_c > (acierto if juego else -1)
    if contorno:
        juego, acierto = "contorno", acc_c
    info.update(rasgos=juego, acierto_ref=round(acierto * 100) if juego else None)
    comunes = {}
    for l in ref_l: comunes[l] = comunes.get(l, 0) + 1
    por_defecto = max(comunes, key=comunes.get)
    base = [(JUEGOS[juego](r), l) for r, l in zip(ref_r, ref_l)] if juego and not contorno else []
    base = [(v, l) for v, l in base if v is not None]

    # ---- notas largas: umbral de sostenido aprendido
    sost_ref = []
    for k, g in enumerate(ref_ord):
        s = mp.ms_de(g["t"]) / 1000
        sig = mp.ms_de(ref_ord[k + 1]["t"]) / 1000 if k + 1 < len(ref_ord) else s + 4
        fin = mp.ms_de(g["t"] + g["len"]) / 1000
        sost_ref.append((sostiene(A, s, sig), g["len"] >= 240, fin - s))
    umbral_largo, mejor = None, -1
    largas = [z for z in sost_ref if z[1]]
    if largas and len(largas) < len(sost_ref):
        for u in sorted({round(z[0], 2) for z in sost_ref}):
            acc = np.mean([(z[0] >= u) == z[1] for z in sost_ref])
            if acc > mejor: mejor, umbral_largo = acc, u
    # cuánto dura la cola respecto a lo que se sostiene el sonido (en la referencia)
    ratio = float(np.median([min(1.5, z[2] / max(z[0], 0.05)) for z in largas])) if largas else 0.8
    info.update(umbral_largas_s=umbral_largo, largas_ref=len(largas))

    # ---- montar
    nuevas = []
    todas_t = sorted([g["t"] for g in gem] + [t for t, _ in elegidos])
    previas = {g["t"]: g["lanes"] for g in gem}            # para el contorno: la nota anterior (hecha o nueva)
    for t, s in elegidos:
        lanes = por_defecto
        if contorno:
            ant = max((u for u in previas if u < t), default=None)
            if ant is not None:
                sa = mp.ms_de(ant) / 1000; pa, pc = tono_lp(sa), tono_lp(s)
                if pa is not None and pc is not None and s - sa <= 2.5:
                    dl = knn([(v, dl) for v, dl, _, _ in pares], [12 * (pc - pa) / 3.0]) or 0
                    lanes = 1 << max(0, min(3, idx(previas[ant]) + dl))
                else:
                    lanes = previas[ant] if bitCount1(previas[ant]) else por_defecto
        elif base:
            v = JUEGOS[juego](rasgos(s))
            if v is not None:
                lanes = knn(base, v) or por_defecto
        ln = 0
        if umbral_largo is not None:
            nxt = next((u for u in todas_t if u > t), None)
            hasta = (mp.ms_de(nxt) / 1000) if nxt else s + 4
            d = sostiene(A, s, hasta)
            if d >= umbral_largo:
                fin = mp.tick_de((s + d * ratio) * 1000)
                ln = int(round((fin - t) / rej) * rej)
                if nxt is not None: ln = min(ln, nxt - t - TAIL_GAP)
                if ln < 240: ln = 0
        nuevas.append({"t": int(t), "lanes": int(lanes), "len": int(ln)})
        previas[int(t)] = int(lanes)
    info["propuestas"] = len(nuevas)
    return {"ok": True, "gemas": nuevas, "info": info}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, HERE)
    import proyecto as P
    n, inst, nivel, a, b = sys.argv[1:6]
    pj = json.load(open(os.path.join(BUILD, n, "proyecto.json"), encoding="utf-8"))
    r = proponer(pj, P.mapa_tiempo(pj), os.path.join(BUILD, n, "wav", inst + ".wav"), inst, int(nivel),
                 float(a) * 1000, float(b) * 1000)
    print(json.dumps(r["info"] if r["ok"] else r, ensure_ascii=False))
    if r["ok"]:
        mp = Mapa(P.mapa_tiempo(pj))
        for g in r["gemas"]:
            print(round(mp.ms_de(g["t"]) / 1000, 2), g["lanes"], g["len"])
