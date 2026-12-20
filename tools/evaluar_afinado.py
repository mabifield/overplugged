"""Compara modelos de un instrumento (actual / afinados con audio separado) en las 12 reservadas SEPARADAS con RoFormer,
Experto, con varios umbrales (el umbral se ajustó para el modelo actual: un modelo nuevo puede necesitar otro).

  python evaluar_afinado.py guitar "" _sepA _sepB
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import transcriptor as T, entrenar_separado as E


def direccion(P, c):
    o = P[3 * T.NOUT:4 * T.NOUT]; g = c.gemas[3]; ok = n = 0
    fr = [min(o.shape[1] - 2, int(round(q[0] / 10)) + c.lag) for q in g]
    L = np.array([o[1:5, max(0, f - 1):f + 2].max(1) for f in fr])
    es = (L / L.sum(1, keepdims=True)) @ np.arange(4)
    for i in range(1, len(g)):
        if g[i][0] - g[i - 1][0] > 1000: continue
        a = [k for k in range(4) if g[i - 1][4] >> k & 1]; b = [k for k in range(4) if g[i][4] >> k & 1]
        dl = np.mean(b) - np.mean(a)
        if dl == 0: continue
        n += 1; de = es[i] - es[i - 1]; ok += (de > .05 and dl > 0) or (de < -.05 and dl < 0)
    return ok, n


def main(inst, sufijos):
    V = E.reservadas_sep(inst)
    for suf in sufijos:
        if suf: os.environ["SUFIJO"] = suf
        else: os.environ.pop("SUFIJO", None)
        T._CACHE.clear()
        Ps = [T.predecir(inst, x) for _, x in V]
        d = np.sum([direccion(P, c) for (c, _), P in zip(V, Ps)], 0)
        print(f"\n{inst} {suf or 'actual'} ({os.path.basename(T.ruta_modelo(inst))}): dirección {d[0] / d[1]:.1%}")
        for u in (.4, .5, .6, .7):
            M = np.array([T.comparar(T.notas(P, inst, 3, u), c.gemas[3], c.lag) for (c, _), P in zip(V, Ps)])
            p, r = M[:, 0].mean(), M[:, 1].mean()
            print(f"   umbral {u}: precisión {p:.3f}  cobertura {r:.3f}  F1 {2 * p * r / (p + r):.3f}  botón exacto {M[:, 2].mean():.3f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1], sys.argv[2:] or [""])
