"""Notas dudosas confirmadas por REPETICIÓN (como copia y pega un charter): las canciones repiten secciones; una nota de
confianza media (UMBRAL_BAJO..umbral) se acepta si en una repetición de su tramo (parecido del audio de la pista,
pulso a pulso) hay una nota SEGURA en la misma posición del pulso. Rellena los estribillos en los que el modelo duda
(ROSE: último estribillo 42 notas contra 108 del chart a mano) sin volver a meter notas inventadas."""
import numpy as np

UMBRAL_BAJO = 0.3
PARECIDO = 0.92
TOL_PULSO = 0.07         # posición dentro del pulso (fracción) para considerar «la misma nota»


def pulsos_de(b_ms, f):
    """cuadro (10 ms) -> posición en pulsos (float)."""
    return np.interp(np.asarray(f) * 10.0, b_ms, np.arange(len(b_ms)))


def rasgos_pulso(X, b_ms):
    """X (bandas, cuadros) -> vector medio por pulso, normalizado."""
    idx = np.clip((b_ms / 10).astype(int), 0, X.shape[1] - 1)
    V = np.stack([X[:, a:max(a + 1, c)].mean(1) for a, c in zip(idx[:-1], idx[1:])])
    V = V - V.mean(0); V /= np.linalg.norm(V, axis=1, keepdims=True) + 1e-9
    return V


def lags_parecidos(V, i, w=8, maxl=3):
    n = len(V); out = []
    a, c = max(0, i - w // 2), min(n, i + w // 2)
    if c - a < 4: return out
    sc = []
    for k in range(4, n, 4):
        for s in (k, -k):
            a2, c2 = a - s, c - s
            if a2 < 0 or c2 > n: continue
            sim = float((V[a:c] * V[a2:c2]).sum(1).mean())
            if sim >= PARECIDO: sc.append((sim, s))
    sc.sort(reverse=True)
    return [s for _, s in sc[:maxl]]


def confirmar(on, umbral, X, b_ms, sep=5):
    """-> cuadros extra (confianza media) confirmados por repetición."""
    import transcriptor as T
    seguros = T.picos(on, umbral, sep)
    medios = [f for f in T.picos(on, UMBRAL_BAJO, sep) if on[f] < umbral]
    if not seguros or not medios: return []
    V = rasgos_pulso(X, b_ms)
    ps = np.sort(pulsos_de(b_ms, seguros))
    extra = []
    for f in medios:
        p = float(pulsos_de(b_ms, [f])[0]); i = int(p)
        for s in lags_parecidos(V, i):
            q = p - s; j = np.searchsorted(ps, q)
            if any(abs(ps[k] - q) <= TOL_PULSO for k in (j - 1, j) if 0 <= k < len(ps)):
                extra.append(f); break
    return extra
