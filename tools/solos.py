"""Detectar SOLOS desde el audio separado (aprendido de los 81 solos de guitarra de Harmonix, solos_oficiales.py).

Rasgos por segundo (normalizados dentro de la canción, porque un solo es «más que el resto de ESA canción»):
energía de guitarra, guitarra respecto a la mezcla, voz (en un solo no se canta), altura del tono de la guitarra,
cambio espectral de la guitarra (notas rápidas), y lo mismo suavizado a ±4 s. Regresión logística.
Tramos: probabilidad suavizada > umbral, >= 6 s, huecos < 4 s se unen, como mucho 3 (límite del .rbu).
"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
MODELO = os.path.join(HERE, "modelos", "solos_guitarra.json")
MIN_S, UNIR_S, MAX_SOLOS = 6, 4, 3
RELATIVO = 0.9


def _seg(M):               # (bandas, cuadros 10 ms) -> por segundo
    n = M.shape[1] // 100
    return M[:, :n * 100].reshape(M.shape[0], n, 100).mean(2)


def _z(x):
    return (x - np.median(x)) / (np.std(x) + 1e-6)


def _suave(x, w):
    k = np.ones(2 * w + 1) / (2 * w + 1)
    return np.convolve(np.pad(x, w, mode="edge"), k, "valid")


def rasgos(mel, tono_g):
    """mel: {"guitar","vocals","mix"} log-mel (96, T); tono_g (72, T) -> (n_seg, rasgos)."""
    n = min(mel["guitar"].shape[1], mel["vocals"].shape[1], mel["mix"].shape[1], tono_g.shape[1])
    mel = {k: mel[k][:, :n] for k in ("guitar", "vocals", "mix")}; tono_g = tono_g[:, :n]
    g, v, m = _seg(mel["guitar"].astype(np.float32)), _seg(mel["vocals"].astype(np.float32)), _seg(mel["mix"].astype(np.float32))
    eg, ev, em = g.mean(0), v.mean(0), m.mean(0)
    t = _seg(tono_g.astype(np.float32)); lin = np.expm1(t)
    alto = (lin * np.arange(lin.shape[0])[:, None]).sum(0) / (lin.sum(0) + 1e-6)          # semitono medio
    gm = mel["guitar"].astype(np.float32)
    flujo = np.maximum(0, np.diff(gm, axis=1)).sum(0); flujo = np.append(flujo, 0)
    fl = flujo[: len(eg) * 100].reshape(len(eg), 100).mean(1)
    # una sola línea (solo) o acordes (riff): salience de la segunda voz / la principal, con la de la voz cantada
    k = np.arange(12, 60); seg2 = []
    for c in range(lin.shape[1]):
        v_ = lin[:, c]; sal = np.zeros(len(k))
        for w_, o in ((1, 0), (.8, 12), (.6, 19), (.5, 24)):
            kk = k + o; sal += w_ * np.where(kk < len(v_), v_[np.minimum(kk, len(v_) - 1)], 0)
        i = int(np.argmax(sal)); s2 = sal.copy()
        for o in (0, 12, 19, 24, -12, -19, -24, 7, -7):
            for d in (-1, 0, 1):
                if 0 <= i + o + d < len(s2): s2[i + o + d] = 0
        seg2.append(s2.max() / (sal[i] + 1e-9))
    mono = -np.array(seg2)
    pos = np.linspace(0, 1, len(eg))
    base = [_z(eg), _z(eg - em), _z(ev), _z(alto), _z(fl), _z(mono)]
    F = base + [_suave(x, 4) for x in base] + [_suave(x, 12) for x in base] + [pos - .5, (pos - .6) ** 2]
    return np.stack(F, 1)


def entrenar():
    import oficiales as O, transcriptor as T
    sol = json.load(open(os.path.join(os.path.dirname(HERE), "datos", "oficiales_solos.json")))
    X, Y, G = [], [], []
    for n in T.lista_canciones():
        d = os.path.join(O.SALIDA, n)
        if not os.path.exists(os.path.join(d, "rasgos.npz")): continue
        z = np.load(os.path.join(d, "rasgos.npz"))
        F = rasgos({k: z[k] for k in ("guitar", "vocals", "mix")}, z["guitar_tono"])
        y = np.zeros(len(F))
        for e in sol.get(n, []):
            if e["inst"] == "guitar": y[int(e["ms0"] / 1000):int(np.ceil(e["ms1"] / 1000))] = 1
        X.append(F); Y.append(y); G.append(n)
    return X, Y, G


def ajustar(X, Y, l2=1.0, it=300):
    Xa = np.concatenate(X); Ya = np.concatenate(Y)
    w = np.zeros(Xa.shape[1]); b = -3.0; pos = max(1, Ya.sum()); peso = np.where(Ya > 0, len(Ya) / (2 * pos), len(Ya) / (2 * (len(Ya) - pos)))
    lr = 0.5
    for _ in range(it):
        p = 1 / (1 + np.exp(-(Xa @ w + b))); e = (p - Ya) * peso
        w -= lr * (Xa.T @ e / len(Ya) + l2 * w / len(Ya)); b -= lr * e.mean()
    return w, b


def tramos(p, umbral):
    on = _suave(p, 4) > umbral
    seg = []; i = 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]: j += 1
            seg.append([i, j]); i = j
        else: i += 1
    unidos = []
    for a, b in seg:
        if unidos and a - unidos[-1][1] < UNIR_S: unidos[-1][1] = b
        else: unidos.append([a, b])
    unidos = [s for s in unidos if s[1] - s[0] >= MIN_S]
    unidos = sorted(unidos, key=lambda s: -p[s[0]:s[1]].mean())
    if unidos:                                          # los demás tienen que ser casi tan claros como el mejor
        top = p[unidos[0][0]:unidos[0][1]].mean()
        unidos = [s for s in unidos if p[s[0]:s[1]].mean() >= RELATIVO * top]
    return sorted(unidos[:MAX_SOLOS])


def detectar(mel, tono_g, umbral=None):
    """-> [[s0, s1]] en segundos."""
    m = json.load(open(MODELO))
    p = 1 / (1 + np.exp(-(rasgos(mel, tono_g) @ np.array(m["w"]) + m["b"])))
    return tramos(p, umbral if umbral is not None else m["umbral"])
