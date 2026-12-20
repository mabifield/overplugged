"""GENERAR PARTITURA DESDE EL AUDIO («editor por IA», modo transcripción).

Escucha la pista separada del instrumento y hace su propio chart, sin necesitar notas de referencia:
  * BATERÍA: detecta cada golpe y qué suena en él (bombo, caja, charles/ride, platos) por bandas de frecuencia y por
    cuánto dura el sonido. Carriles como las oficiales de RBU: bombo -> verde, caja -> amarillo, platos -> azul,
    charles -> rojo (si no hay bombo ni caja a la vez). Como mucho 2 carriles.
  * VOZ: sigue la melodía (tono cada 10 ms), corta en sílabas (ataques y saltos de tono) y coloca cada sílaba en un
    carril según su altura DENTRO DE SU FRASE (sube la voz -> carril a la derecha). Sílabas sostenidas -> notas largas.
  * BAJO / GUITARRA: ataques + tono de cada nota, carril por altura dentro de la frase; acentos fuertes en tiempo
    fuerte -> acorde de 2 (guitarra); notas sostenidas -> largas.
Después aplica los límites del juego: separación mínima, máximo de notas por segundo, colas que no pisan la siguiente.

Uso en consola:  python ia_generar.py <ZNOMBRE> <instrumento> <nivel> [seg_ini seg_fin] [--densidad baja|media|alta]
"""
import os, sys, json, math
import numpy as np
import soundfile as sf
from scipy.signal import stft
from scipy.ndimage import median_filter, maximum_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ia_tramo import Mapa

HOP_S = 0.01
TAIL_GAP = 120
MAX_DENS = {"drums": 13, "bass": 12, "guitar": 12, "vocals": 6}
# por densidad: separación mínima (ms) y fracción del máximo oficial de notas/s
DENS = {
    "drums":  {"baja": (150, .55), "media": (105, .80), "alta": (75, 1.0)},
    "bass":   {"baja": (170, .50), "media": (120, .75), "alta": (80, 1.0)},
    "guitar": {"baja": (170, .50), "media": (120, .75), "alta": (80, 1.0)},
    "vocals": {"baja": (300, .50), "media": (200, .75), "alta": (130, 1.0)},
}
DUR_LARGA = {"vocals": 0.38, "bass": 0.45, "guitar": 0.45, "drums": 99}   # s de sostenido para nota larga
NIVEL_F = [0.35, 0.55, 0.78, 1.0]            # Fácil, Medio, Difícil, Experto (sobre la densidad elegida)

_cache = {}


# ================================================================================================ análisis
def cargar(path):
    key = (path, os.path.getmtime(path))
    if key in _cache: return _cache[key]
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    hop = int(round(sr * HOP_S)); nfft = 2048
    n_fr = len(x) // hop
    bandas = {"kick": (30, 120), "body": (120, 400), "snare": (150, 300), "mid": (300, 2000), "noise": (2000, 6000),
              "high": (6000, 16000), "all": (30, 16000), "voz": (150, 5000)}
    flux = {b: np.zeros(n_fr, np.float32) for b in bandas}
    ener = {b: np.zeros(n_fr, np.float32) for b in bandas}
    cent = np.zeros(n_fr, np.float32)
    chunk = hop * 3000
    for c0 in range(0, len(x), chunk):
        a = max(0, c0 - nfft)
        seg = x[a:c0 + chunk + nfft]
        if len(seg) < nfft: break
        f, t, Z = stft(seg, fs=sr, nperseg=nfft, noverlap=nfft - hop, boundary=None, padded=False)
        M = np.abs(Z).astype(np.float32)
        L = np.log1p(M * 100)
        fr0 = (a + nfft // 2) // hop
        i0 = max(fr0, c0 // hop); i1 = min(n_fr, fr0 + M.shape[1])
        if i1 <= i0: continue
        sl = slice(i0 - fr0, i1 - fr0)
        for b, (lo, hi) in bandas.items():
            sel = (f >= lo) & (f < hi)
            e = L[sel].sum(axis=0)
            fl = np.maximum(0, np.diff(e, prepend=e[0]))
            flux[b][i0:i1] = fl[sl]
            ener[b][i0:i1] = (M[sel] ** 2).sum(axis=0)[sl]
        p = M ** 2
        cent[i0:i1] = ((f[:, None] * p).sum(axis=0) / np.maximum(p.sum(axis=0), 1e-12))[sl]
    rms = np.sqrt(np.convolve(x.astype(np.float64) ** 2, np.ones(hop * 3) / (hop * 3), mode="same"))[::hop][:n_fr]
    d = {"x": x, "sr": sr, "hop": hop, "flux": flux, "ener": ener, "cent": cent, "rms": rms.astype(np.float32), "n": n_fr}
    _cache.clear(); _cache[key] = d
    return d


def picos(env, a, b, k=1.5, min_gap=5, win=50):
    """Máximos locales de la envolvente por encima de un umbral adaptativo (mediana local + k·desviación robusta)."""
    e = env[a:b].astype(np.float64)
    if len(e) < 5: return []
    base = median_filter(e, size=win, mode="nearest")
    mad = median_filter(np.abs(e - base), size=win * 4, mode="nearest") + 1e-9
    thr = base + k * 1.4826 * mad + 0.02 * e.max()
    loc = (e >= maximum_filter1d(e, size=min_gap * 2 + 1)) & (e > thr)
    idx = np.nonzero(loc)[0]
    out = []; last = -10 ** 9
    for i in idx:
        if i - last >= min_gap:
            out.append(a + int(i)); last = i
        elif e[i] > e[last]:
            out[-1] = a + int(i); last = i
    return out


def norm_pct(v, pct=95):
    s = np.percentile(v[v > 0], pct) if np.any(v > 0) else 1.0
    return v / max(s, 1e-9)


# ------------------------------------------------------------------------------------------------ tono
def pista_tono(D, a, b, fmin=70, fmax=1000):
    """Tono por cuadro de 10 ms (YIN vectorizado por trozos). Devuelve (f0 Hz o 0, confianza 0..1)."""
    x, sr, hop = D["x"], D["sr"], D["hop"]
    W = 1024; tmax = int(sr / fmin); N = 4096
    n = b - a
    f0 = np.zeros(n, np.float32); conf = np.zeros(n, np.float32)
    lo = int(sr / fmax)
    for c in range(0, n, 1500):
        idx = np.arange(a + c, min(b, a + c + 1500))
        st = idx * hop
        ok = st + W + tmax < len(x)
        if not ok.any(): continue
        st = st[ok]
        frames = np.stack([x[s:s + W + tmax] for s in st]).astype(np.float64)
        frames -= frames.mean(axis=1, keepdims=True)
        A_ = frames[:, :W]
        F = np.fft.rfft(frames, N); G = np.fft.rfft(A_, N)
        corr = np.fft.irfft(F * np.conj(G), N)[:, :tmax]
        ea = (A_ ** 2).sum(axis=1)[:, None]
        cs = np.concatenate([np.zeros((len(st), 1)), np.cumsum(frames ** 2, axis=1)], axis=1)
        tau = np.arange(tmax)
        eb = cs[:, tau + W] - cs[:, tau]
        dd = np.maximum(ea + eb - 2 * corr, 0); dd[:, 0] = 0
        cum = np.cumsum(dd[:, 1:], axis=1)
        cm = dd[:, 1:] * np.arange(1, tmax)[None, :] / np.maximum(cum, 1e-12)
        sub = cm[:, lo:]
        # primer mínimo por debajo de 0.2 (evita errores de octava); si no, el mínimo global
        below = sub < 0.2
        first = np.where(below.any(axis=1), below.argmax(axis=1), sub.argmin(axis=1))
        # bajar por el valle hasta su mínimo local
        for r in range(len(first)):
            j = first[r]
            while j + 1 < sub.shape[1] and sub[r, j + 1] < sub[r, j]: j += 1
            first[r] = j
        best = sub[np.arange(len(first)), first]
        t = first + lo + 1
        hz = sr / t
        pos = np.nonzero(ok)[0] + c
        f0[pos] = np.where(best < 0.35, hz, 0)
        conf[pos] = np.clip(1 - best, 0, 1)
    return f0, conf


def semitonos(hz):
    return 12 * np.log2(np.maximum(hz, 1e-6) / 440.0) + 69


# ================================================================================================ instrumentos
def eventos_bateria(D, a, b):
    fx = D["flux"]
    env = norm_pct(fx["all"][:D["n"]]) + 0.6 * norm_pct(fx["kick"][:D["n"]]) + 0.4 * norm_pct(fx["high"][:D["n"]])
    pk = picos(env, a, b, k=1.2, min_gap=5, win=40)
    nk, nb, nn, nh = (norm_pct(fx[k][:D["n"]]) for k in ("kick", "body", "noise", "high"))
    eh = D["ener"]["high"]; en = D["ener"]["noise"]
    ev = []
    for i in pk:
        w = slice(max(0, i - 1), i + 3)
        k_ = float(nk[w].max()); s_ = float(min(nb[w].max(), nn[w].max())); h_ = float(nh[w].max())
        # platos: energía aguda que sigue alta 150-250 ms después
        e0 = float(eh[i:i + 3].max()) + 1e-12; e_tail = float(eh[i + 15:i + 25].mean()) if i + 25 < len(eh) else 0
        sost = e_tail / e0
        n0 = float(en[i:i + 3].max()) + 1e-12; n_tail = float(en[i + 15:i + 25].mean()) if i + 25 < len(en) else 0
        comp = set()
        if k_ > 0.45 and k_ > 0.6 * max(s_, h_ * 0.7): comp.add("bombo")
        if s_ > 0.40 and nb[w].max() > 0.35: comp.add("caja")
        if h_ > 0.35:
            comp.add("plato" if (sost > 0.35 and n_tail / n0 > 0.25) else "charles")
        if not comp:
            comp.add(max((("bombo", k_), ("caja", s_), ("charles", h_)), key=lambda z: z[1])[0])
        fuerza = float(env[i])
        ev.append({"i": i, "comp": comp, "fuerza": fuerza})
    return ev


BANDAS_BAT = ("kick", "body", "snare", "mid", "noise", "high", "all")


def rasgos_bateria(D, idxs):
    """Rasgos del sonido en cada golpe (para el modelo entrenado): por banda, fuerza del ataque, nivel, cuánto dura."""
    n = D["n"]; feats = []
    nf = {b: norm_pct(D["flux"][b][:n]) for b in BANDAS_BAT}
    med = {b: float(np.median(D["ener"][b][:n][D["ener"][b][:n] > 0])) + 1e-12 for b in BANDAS_BAT}
    cmed = float(np.median(D["cent"][:n][D["cent"][:n] > 0])) + 1e-9
    for i in idxs:
        f = []
        for b in BANDAS_BAT:
            e = D["ener"][b]
            pk = float(e[i:i + 3].max()) + 1e-12
            f += [float(nf[b][max(0, i - 1):i + 4].max()),
                  float(np.log(pk / med[b])),
                  float(np.log((e[i + 3:i + 6].mean() + 1e-12) / pk)),
                  float(np.log((e[i + 10:i + 20].mean() + 1e-12) / pk))]
        f.append(float(np.log((D["cent"][i:i + 3].mean() + 1e-9) / cmed)))
        a_ = nf["all"]; f.append(float(a_[i] / (a_[max(0, i - 12):i + 12].max() + 1e-9)))
        feats.append(f)
    return np.array(feats, np.float32).reshape(len(idxs), -1)


_modelo = {}


def modelo_bateria():
    p = os.path.join(HERE, "modelos", "bateria.npz")
    if not os.path.exists(p): return None
    k = os.path.getmtime(p)
    if _modelo.get("k") != k:
        _modelo.clear(); _modelo.update(k=k, M=dict(np.load(p)))
    return _modelo["M"]


def mlp(M, X):
    h = (X - M["mu"]) / M["sd"]
    i = 0
    while f"W{i + 1}" in M:
        h = np.maximum(0, h @ M[f"W{i}"] + M[f"b{i}"]); i += 1
    z = h @ M[f"W{i}"] + M[f"b{i}"]
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def lanes_de_prob(p):
    out = np.zeros(len(p), int)
    for k, r in enumerate(p[:, :4]):
        orden = np.argsort(-r)
        bits = [b for b in orden[:2] if r[b] > 0.5] or [int(orden[0])]
        out[k] = sum(1 << int(b) for b in bits)
    return out


def carriles_bateria(comp):
    l = 0
    if "bombo" in comp: l |= 4
    if "caja" in comp: l |= 2
    if "plato" in comp: l |= 8
    if "charles" in comp and not (l & 6): l |= 1
    if bin(l).count("1") > 2:                     # como mucho 2: bombo/caja + plato
        l = (l & 8) | (2 if l & 2 else 4)
    return l or 1


def segmentar_melodia(D, a, b, inst):
    """Notas (inicio, fin, semitono, fuerza) a partir del tono por cuadro y de los ataques."""
    fmin, fmax = {"vocals": (80, 1000), "bass": (35, 400), "guitar": (70, 1200)}[inst]
    f0, conf = pista_tono(D, a, b, fmin, fmax)
    rms = D["rms"][a:b]
    gate = rms > max(np.percentile(D["rms"][:D["n"]], 40), 1e-4)
    voiced = (f0 > 0) & gate
    st = np.where(voiced, semitonos(f0), np.nan)
    # suavizado (mediana de 5 cuadros) para quitar saltos de octava sueltos
    stf = st.copy()
    for i in range(2, len(st) - 2):
        w = st[i - 2:i + 3]; w = w[~np.isnan(w)]
        if len(w) >= 3: stf[i] = np.median(w)
    band = "voz" if inst == "vocals" else ("kick" if inst == "bass" else "mid")
    env = norm_pct(D["flux"][band][:D["n"]]) + (0.5 * norm_pct(D["flux"]["all"][:D["n"]]) if inst != "vocals" else 0)
    ataques = set(p - a for p in picos(env, a, b, k=1.3 if inst == "vocals" else 1.2, min_gap=8 if inst == "vocals" else 5))
    notas = []; cur = None
    def cerrar(j):
        nonlocal cur
        if cur and j - cur["i0"] >= (6 if inst == "vocals" else 4):
            seg = stf[cur["i0"]:j]; seg = seg[~np.isnan(seg)]
            if len(seg) >= 3:
                notas.append({"i0": a + cur["i0"], "i1": a + j, "st": float(np.median(seg)),
                              "fuerza": float(env[a + cur["i0"]:a + cur["i0"] + 4].max())})
        cur = None
    for j in range(len(stf)):
        v = stf[j]
        if np.isnan(v):
            if cur and j - cur["ult"] > 4: cerrar(cur["ult"] + 1)
            continue
        if cur is None:
            cur = {"i0": j, "ult": j, "ref": v}; continue
        # salto de tono claro y mantenido (no vibrato ni deslizamiento lento)
        fut = stf[j:j + 4]
        salto = j - cur["i0"] >= 6 and abs(v - cur["ref"]) >= 2.0 and not np.isnan(fut).any() \
            and bool(np.all(np.abs(fut - cur["ref"]) >= 1.5))
        # un ataque solo corta la nota si cambia el tono o el volumen cae de verdad (no parte sílabas sostenidas)
        corta = False
        if j in ataques and j - cur["i0"] >= 8:
            caida = rms[max(cur["i0"], j - 4):j + 1].min() < 0.35 * rms[cur["i0"]:j].max()
            corta = caida or abs(v - cur["ref"]) >= 1.0
        if corta or salto:
            cerrar(j); cur = {"i0": j, "ult": j, "ref": v}
        else:
            cur["ult"] = j
            n_ = j - cur["i0"] + 1
            cur["ref"] = cur["ref"] + (v - cur["ref"]) / min(n_, 8)
    if cur: cerrar(cur["ult"] + 1)
    # ataques sin tono claro (guitarra distorsionada, rasgueos): también son notas, con el tono más cercano
    if inst != "vocals":
        con = set(n["i0"] for n in notas)
        for p in sorted(ataques):
            ip = a + p
            if any(abs(ip - c) < 6 for c in con): continue
            if not gate[min(p + 2, len(gate) - 1)]: continue
            vec = [n for n in notas if abs(n["i0"] - ip) < 150]
            s_ = min(vec, key=lambda n: abs(n["i0"] - ip))["st"] if vec else 48.0
            notas.append({"i0": ip, "i1": ip + 10, "st": s_ + (D["cent"][ip] > np.median(D["cent"][a:b])) * 0.01,
                          "fuerza": float(env[ip:ip + 4].max())})
        notas.sort(key=lambda n: n["i0"])
    return notas


def carriles_melodia(notas, inst):
    """Carril por altura dentro de la frase (pausa > 0,6 s = frase nueva). Rango pequeño -> carriles centrales."""
    if not notas: return []
    frases = [[notas[0]]]
    for n in notas[1:]:
        if n["i0"] - frases[-1][-1]["i1"] < 60: frases[-1].append(n)
        else: frases.append([n])
    out = []
    for fr in frases:
        s = np.array([n["st"] for n in fr])
        lo, hi = np.percentile(s, 10), np.percentile(s, 90)
        rango = max(hi - lo, 4.0)
        centro = float(np.median(s))
        prev_l, prev_s = None, None
        for n in fr:
            pos = (n["st"] - centro) / rango                    # -0.5 .. 0.5 aprox.
            l = int(np.clip(round(1.5 + pos * 3.2), 0, 3))
            if prev_l is not None:                             # que el contorno se note: si sube, no bajar carril
                d = n["st"] - prev_s
                if abs(d) < 0.6: l = prev_l                                   # mismo tono: mismo carril
                elif d >= 2.5 and l <= prev_l: l = min(3, prev_l + 1)          # salto claro hacia arriba
                elif d <= -2.5 and l >= prev_l: l = max(0, prev_l - 1)         # salto claro hacia abajo
                elif d > 0 and l < prev_l or d < 0 and l > prev_l: l = prev_l  # nunca al revés del tono
            out.append(l); prev_l, prev_s = l, n["st"]
    return out


# ================================================================================================ principal
def generar(pj, mapa, wav, inst, nivel, ms0, ms1, densidad="media", max_dens=None):
    mp = Mapa(mapa)
    D = cargar(wav)
    a = max(0, int(ms0 / 1000 / HOP_S)); b = min(D["n"] - 30, int(ms1 / 1000 / HOP_S))
    if b - a < 50:
        return {"ok": False, "error": "Tramo demasiado corto"}
    gap_ms, f_dens = DENS[inst][densidad]
    f_dens *= NIVEL_F[nivel]
    gap_ms = gap_ms / max(NIVEL_F[nivel], 0.35) ** 0.8
    lim = max(1, int(round((max_dens or MAX_DENS[inst]) * f_dens)))
    max_acorde = 2 if nivel >= 2 else 1

    cand = []          # (seg, lanes, fuerza, dur_s)
    modo = "melodía (tono)"
    if inst == "drums":
        ev = eventos_bateria(D, a, b)
        M = modelo_bateria()
        if M is not None and ev:                    # modelo entrenado con charts reales (entrenar_bateria.py)
            p = mlp(M, rasgos_bateria(D, [e["i"] for e in ev]))
            umbral = {"baja": 0.6, "media": 0.5, "alta": 0.35}[densidad]
            ls = lanes_de_prob(p)
            for e, pr, l in zip(ev, p, ls):
                if pr[4] >= umbral:
                    comp = {"charles"} if l == 1 else None
                    cand.append((e["i"] * HOP_S, int(l), e["fuerza"] * (0.5 + pr[4]), 0.0, comp))
            modo = "modelo entrenado"
        else:
            for e in ev:
                cand.append((e["i"] * HOP_S, carriles_bateria(e["comp"]), e["fuerza"], 0.0, e["comp"]))
            modo = "reglas"
    else:
        notas = segmentar_melodia(D, a, b, inst)
        ls = carriles_melodia(notas, inst)
        fz = np.array([n["fuerza"] for n in notas]) if notas else np.array([0.0])
        acento = np.percentile(fz, 90) if len(fz) else 1e9
        for n, l in zip(notas, ls):
            lanes = 1 << l
            if inst == "guitar" and n["fuerza"] >= acento and max_acorde >= 2:
                lanes |= 1 << (l + 1 if l < 3 else l - 1)
            cand.append((n["i0"] * HOP_S, lanes, n["fuerza"], (n["i1"] - n["i0"]) * HOP_S, None))

    # ---- a la rejilla (1/16; si dos caen en la misma, 1/32 para la segunda)
    out = {}
    for s, lanes, fz, dur, comp in sorted(cand):
        t = mp.tick_de(s * 1000)
        cb = mp.inicio_compas(int(t))
        g = 120
        if inst == "drums" and comp == {"charles"}: g = 240      # charles solo en corcheas
        tq = int(cb + round((t - cb) / g) * g)
        if tq in out:
            if fz > out[tq]["fz"]:
                out[tq].update(lanes=out[tq]["lanes"] | lanes if inst == "drums" else lanes, fz=fz)
            elif inst == "drums":
                out[tq]["lanes"] |= lanes
            continue
        out[tq] = {"t": tq, "lanes": lanes, "fz": fz, "dur": dur}
    notas = [out[k] for k in sorted(out)]
    for n in notas:
        if bin(n["lanes"]).count("1") > max_acorde:
            bits = [i for i in range(4) if n["lanes"] >> i & 1]
            keep = ([2] if 2 in bits else []) + ([1] if 1 in bits else []) + ([3] if 3 in bits else []) + bits
            sel = []
            for x in keep:
                if x not in sel: sel.append(x)
            n["lanes"] = sum(1 << x for x in sel[:max_acorde])
        n["ms"] = mp.ms_de(n["t"])
        n["valor"] = n["fz"] + (0.6 if (n["t"] - mp.inicio_compas(n["t"])) % 480 == 0 else 0) \
            + (0.3 if (n["t"] - mp.inicio_compas(n["t"])) % 240 == 0 else 0)

    # ---- límites jugables: separación mínima y notas/s (quita siempre la de menos valor)
    vecinas = sorted(mp.ms_de(g["t"]) for g in pj["niveles"][nivel][inst]["gemas"]
                     if ms0 - 1000 <= mp.ms_de(g["t"]) < ms0 or ms1 <= mp.ms_de(g["t"]) < ms1 + 1000)
    cambio = True
    while cambio and notas:
        cambio = False
        for i in range(1, len(notas)):
            if notas[i]["ms"] - notas[i - 1]["ms"] < gap_ms:
                notas.pop(i if notas[i]["valor"] < notas[i - 1]["valor"] else i - 1); cambio = True; break
        if cambio: continue
        ms_all = sorted([n["ms"] for n in notas] + vecinas)
        j = 0
        for i in range(len(ms_all)):
            while j < len(ms_all) and ms_all[j] < ms_all[i] + 1000: j += 1
            if j - i > lim:
                w = [k for k, n in enumerate(notas) if ms_all[i] <= n["ms"] < ms_all[i] + 1000]
                if w:
                    notas.pop(min(w, key=lambda k: notas[k]["valor"])); cambio = True
                break

    # ---- notas largas (voz, bajo, guitarra): sostenidas al menos ~1 tiempo
    gem = []
    for i, n in enumerate(notas):
        ln = 0
        if inst != "drums" and n["dur"] >= DUR_LARGA[inst]:
            fin = mp.tick_de(n["ms"] + n["dur"] * 1000 * 0.9)
            ln = int(round((fin - n["t"]) / 120) * 120)
            nxt = notas[i + 1]["t"] if i + 1 < len(notas) else None
            if nxt is not None: ln = min(ln, nxt - n["t"] - TAIL_GAP)
            if ln < 240 or nivel == 0 and ln < 480: ln = 0
        gem.append({"t": int(n["t"]), "lanes": int(n["lanes"]), "len": int(ln)})
    from collections import Counter
    info = {"notas": len(gem), "segundos": round((ms1 - ms0) / 1000, 1), "por_seg": round(len(gem) / max(.001, (ms1 - ms0) / 1000), 2),
            "carriles": dict(Counter(g["lanes"] for g in gem)), "largas": sum(1 for g in gem if g["len"]),
            "densidad": densidad, "limite_s": lim, "separacion_ms": round(gap_ms), "modo": modo}
    return {"ok": True, "gemas": gem, "info": info}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    import proyecto as P
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    dens = sys.argv[sys.argv.index("--densidad") + 1] if "--densidad" in sys.argv else "media"
    args = [x for x in args if x != dens]
    n, inst, nivel = args[:3]
    BUILD = os.path.dirname(HERE)
    pj = json.load(open(os.path.join(BUILD, n, "proyecto.json"), encoding="utf-8"))
    a, b = (float(args[3]) * 1000, float(args[4]) * 1000) if len(args) >= 5 else (0, 1e9)
    import time; t0 = time.time()
    r = generar(pj, P.mapa_tiempo(pj), os.path.join(BUILD, n, "wav", inst + ".wav"), inst, int(nivel), a, b, dens)
    print(round(time.time() - t0, 1), "s", r["info"] if r["ok"] else r)
