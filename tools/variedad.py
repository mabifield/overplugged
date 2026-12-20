"""Variedad para guitarra y voz cuando el modelo sale «plano" (ROSE, 2026-11-24: guitarra con el 78 % en verde y
ningún acorde; Harmonix en Experto: colores ~22/27/29/22 % y 19,5 % de acordes).

1. COLORES POR TONO (solo si un carril se lleva más del UMBRAL_PLANO de las notas): tono de cada nota (banco de
   semitonos de oficiales.tono + suma de armónicos), plegado a la octava de su entorno (errores de octava) y
   repartido por su posición entre las notas cercanas (±VENTANA_S): grave a la izquierda, agudo a la derecha.
   La misma nota en la misma zona cae siempre en el mismo botón.
2. ACORDES DONDE SUENA FUERTE: puntuación = volumen de la zona (±1 s, respecto a toda la canción) + acento de la nota
   (respecto a su entorno). Las mejores hasta la proporción de Harmonix por dificultad pasan a acorde de dos manos,
   con las formas de Harmonix (A+Z, A+V, R+V, R+Z): cuanto más fuerte, más abierto.
   Solo notas no rápidas (los acordes en ráfaga los deshace humanizar en Experto).
"""
import numpy as np

R, A, V, Z = 1, 2, 4, 8
LANES = (R, A, V, Z)
UMBRAL_PLANO = 0.45
VENTANA_S = 4.0
# proporción de acordes de Harmonix (98 oficiales) por dificultad Fácil..Experto
ACORDES = {"guitar": [0.0, 0.18, 0.22, 0.20], "vocals": [0.0, 0.06, 0.08, 0.11]}
# dos formas por botón: [cerrada, abierta]
FORMAS = {R: [R | V, R | Z], A: [A | V, A | Z], V: [A | V, R | V], Z: [A | Z, R | Z]}
SEPARACION_MS = 140
MAX_ZONA = 0.45         # como mucho esta proporción de acordes en una zona de 10 s
MAX_ZONA_DOS = 0.8      # en la voz, un tramo entero a dos voces puede ir casi todo en acordes


def _tono_notas(S, cuadros, lo=12, hi=52):
    """S: banco de semitonos (72, T) log; -> semitono estimado de cada nota (float)."""
    lin = np.expm1(S.astype(np.float32))
    T = lin.shape[1]; out = []
    for f in cuadros:
        a, b = int(np.clip(f + 1, 0, T - 1)), int(np.clip(f + 9, 1, T))
        v = lin[:, a:b].mean(1) if b > a else lin[:, a]
        sal = np.zeros(hi - lo)
        for w, o in ((1, 0), (.8, 12), (.6, 19), (.5, 24), (.4, 28)):
            k = np.arange(lo, hi) + o
            sal += w * np.where(k < len(v), v[np.minimum(k, len(v) - 1)], 0)
        out.append(lo + float(np.argmax(sal)))
    return np.array(out)


def _plegar(p, ms):
    """cada tono a la octava más cercana a la mediana de su entorno."""
    q = p.copy()
    for i in range(len(p)):
        w = (ms > ms[i] - VENTANA_S * 1000) & (ms < ms[i] + VENTANA_S * 1000)
        m = np.median(p[w])
        q[i] = p[i] - 12 * round((p[i] - m) / 12)
    return q


def colores_por_tono(g, ms, p):
    q = _plegar(p, ms); n = 0
    for i, x in enumerate(g):
        w = (ms > ms[i] - VENTANA_S * 1000) & (ms < ms[i] + VENTANA_S * 1000)
        loc = q[w]
        pct = ((loc < q[i]).sum() + 0.5 * ((loc == q[i]).sum() - 1)) / max(1, len(loc) - 1) if len(loc) > 1 else .5
        nuevo = LANES[min(3, int(pct * 4))]
        if x["lanes"] != nuevo: n += 1
        x["lanes"] = nuevo
    return n


def _db(y, sr, ms, ancho_ms):
    a = np.clip(((ms - ancho_ms / 2) * sr / 1000).astype(int), 0, len(y) - 1)
    b = np.clip(((ms + ancho_ms / 2) * sr / 1000).astype(int), 1, len(y))
    c = np.concatenate([[0.0], np.cumsum(y.astype(np.float64) ** 2)])
    return 10 * np.log10((c[b] - c[a]) / np.maximum(1, b - a) + 1e-10)


DOS_VOCES_CLARA = 0.6     # segunda voz / voz principal (salience) a partir de la cual se oyen dos voces claras
MAX_ACORDES = 0.35        # tope de acordes por dos voces en una dificultad
TRES_FRAC = {"guitar": 0.004, "vocals": 0.004}    # acordes de 3 botones (Harmonix: 0,38 % guitarra, 0,37 % voz)
CUATRO_MAX = 2            # acordes de 4 botones por canción (Painkiller: 2, en el final)


def dos_voces_notas(S, cuadros, dur=12):
    """Por nota: salience de la SEGUNDA voz / la de la principal (quitando la principal y sus armónicos).
    En las 12 oficiales reservadas las notas con acorde de Harmonix puntúan más que las sueltas en 8 de 9 canciones
    (AUC medio 0,69 dentro de la canción; el volumen solo 0,61; los dos juntos 0,71)."""
    lin = np.expm1(S.astype(np.float32)); out = []
    for f in cuadros:
        a, b = int(np.clip(f + 2, 0, lin.shape[1] - 1)), int(np.clip(f + 2 + dur, 1, lin.shape[1]))
        v = lin[:, a:b].mean(1)
        k = np.arange(12, 60); sal = np.zeros(len(k))
        for w, o in ((1, 0), (.8, 12), (.6, 19), (.5, 24), (.4, 28)):
            kk = k + o; sal += w * np.where(kk < len(v), v[np.minimum(kk, len(v) - 1)], 0)
        i = int(np.argmax(sal)); s2 = sal.copy()
        for o in (0, 12, 19, 24, -12, -19, -24, 7, -7):
            for d in (-1, 0, 1):
                j = i + o + d
                if 0 <= j < len(s2): s2[j] = 0
        out.append(s2.max() / (sal[i] + 1e-9))
    return np.array(out)


def _z(a):
    a = np.asarray(a, float); return (a - a.mean()) / (a.std() + 1e-9)


def acordes_fuertes(g, ms, y, sr, proporcion, dos=None, inst="guitar", grandes=False):
    """dos: puntuación de dos voces por nota (voz). Con ella, más acordes cuantas más notas a dos voces claras haya
    (regla del usuario: dos voces = dos notas), colocados donde se oyen dos voces y fuerte."""
    if dos is not None and proporcion > 0:
        proporcion = float(np.clip(max(proporcion, np.mean(dos >= DOS_VOCES_CLARA)), 0, MAX_ACORDES))
    if proporcion <= 0 or len(g) < 4: return 0
    zona = _db(y, sr, ms, 2000)
    golpe = _db(y, sr, ms + 40, 80)
    entorno = np.array([np.median(golpe[(ms > m - 2000) & (ms < m + 2000)]) for m in ms])
    zona_pct = np.argsort(np.argsort(zona)) / max(1, len(zona) - 1)
    acento = np.clip((golpe - entorno) / 6, -1, 1)
    score = zona_pct + 0.5 * acento
    if dos is not None:
        score = _z(score) + _z(dos)
    libre = np.ones(len(g), bool)
    for i in range(len(g)):
        if i > 0 and ms[i] - ms[i - 1] < SEPARACION_MS: libre[i] = False
        if i + 1 < len(g) and ms[i + 1] - ms[i] < SEPARACION_MS: libre[i] = False
        if bin(g[i]["lanes"]).count("1") > 1: libre[i] = False
    ya = sum(bin(x["lanes"]).count("1") > 1 for x in g)
    falta = int(round(proporcion * len(g))) - ya
    if falta <= 0: return 0
    # por orden de puntuación, sin pasar de MAX_ZONA de acordes en ±5 s (que lo fuerte no sea un muro de acordes)
    es = np.array([bin(x["lanes"]).count("1") > 1 for x in g])
    cand = []
    for i in np.argsort(-score):
        if len(cand) >= falta: break
        if not libre[i]: continue
        w = (ms > ms[i] - 5000) & (ms < ms[i] + 5000)
        if es[w].sum() + 1 > (MAX_ZONA_DOS if dos is not None else MAX_ZONA) * w.sum(): continue
        es[i] = True; cand.append(i)
    if not cand: return 0
    corte = np.median(score[cand])
    for i in cand:
        l = g[i]["lanes"]
        if l in FORMAS: g[i]["lanes"] = FORMAS[l][int(score[i] > corte)]
    if grandes and inst in TRES_FRAC:
        # 3 botones: los acordes más fuertes de las zonas más fuertes; 4: como mucho CUATRO_MAX, en el clímax
        orden = sorted(cand, key=lambda i: -(score[i] + zona_pct[i]))
        n3 = int(round(TRES_FRAC[inst] * len(g)))
        for r, i in enumerate(orden[:max(n3, 0)]):
            if zona_pct[i] < 0.9: continue
            izq = g[i]["lanes"] & (R | A)
            g[i]["lanes"] = 15 if r < CUATRO_MAX and zona_pct[i] >= 0.98 else (R | A | V if izq & R else A | V | Z)
    return len(cand)


# tope de acordes por dificultad (Harmonix x 1,5): el modelo, en Fácil, a veces pone muchos (ROSE: 42 % en guitarra)
TOPE = {"guitar": [0.04, 0.30, 0.38, 0.30], "vocals": [0.01, 0.10, 0.13, None]}


def limitar_acordes(g, ms, y, sr, tope):
    """Si hay más acordes que el tope, los de menos volumen pasan a nota suelta (el botón de la izquierda)."""
    es = [i for i, x in enumerate(g) if bin(x["lanes"]).count("1") > 1]
    sobra = len(es) - int(tope * len(g))
    if sobra <= 0: return 0
    vol = _db(y, sr, ms[es] + 40, 80)
    for k in np.argsort(vol)[:sobra]:
        l = g[es[k]]["lanes"]; g[es[k]]["lanes"] = l & -l
    return sobra


def enriquecer(pj, inst, y, sr, ms_de, informe=print, S=None):
    """Sobre pj["niveles"][d][inst] (antes de aplicar_reglas). y: audio de la pista (mono o estéreo)."""
    if inst not in ACORDES: return
    import oficiales as O, transcribir as TR
    y = np.asarray(y, np.float32)
    if y.ndim == 2: y = y.mean(1)
    if S is None:
        S = O.tono(TR.a_24k(y, sr))
    txt = []
    for d in range(4):
        g = sorted(pj["niveles"][d][inst]["gemas"], key=lambda x: x["t"])
        if len(g) < 8: continue
        ms = np.array([ms_de(x["t"]) for x in g])
        cuenta = np.bincount([int(np.log2(x["lanes"])) for x in g if x["lanes"] in LANES], minlength=4)
        cambiados = 0
        if cuenta.max() > UMBRAL_PLANO * len(g):
            cambiados = colores_por_tono(g, ms, _tono_notas(S, np.round(ms / 10).astype(int)))
        dos = dos_voces_notas(S, np.round(ms / 10).astype(int)) if inst == "vocals" else None
        tope = TOPE[inst][d]
        if tope is not None: limitar_acordes(g, ms, y, sr, tope)
        n_ac = acordes_fuertes(g, ms, y, sr, ACORDES[inst][d], dos, inst, grandes=(d == 3))
        pj["niveles"][d][inst]["gemas"] = g
        txt.append(f"{['F', 'M', 'D', 'X'][d]}: {cambiados} recoloreadas, +{n_ac} acordes")
    informe(f"variedad {inst}: " + "; ".join(txt))
