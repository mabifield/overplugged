"""¿Siguen los botones de Harmonix el CONTORNO de la melodía? Y ¿cuánto lo siguen los nuestros?

  python medir_contorno.py oficiales [guitar|bass]
      En las partituras oficiales (Experto) con su pista de estudio limpia: para pares de notas seguidas (≤ 1 s),
      dirección del botón (sube / baja / igual) frente a dirección del tono estimado (variedad._tono_notas).
"""
import os, sys, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import transcriptor as T, variedad as VA


def pos(ln):
    """posición media de los botones de una gema (0 = R, 3 = Z)."""
    b = [i for i in range(4) if ln >> i & 1]
    return float(np.mean(b)) if b else 0.0


def sgn(x, eps=0.0):
    return 0 if abs(x) <= eps else (1 if x > 0 else -1)


def oficiales(inst):
    canciones = T.lista_canciones()
    tot = np.zeros((3, 3), int)            # filas: dirección del tono (-1, 0, +1); columnas: del botón
    for n in canciones:
        c = T.Cancion(n, inst)
        g = [x for x in c.gemas[3]]
        fr = [int(round(x[0] / 10)) + c.lag for x in g]
        p = VA._tono_notas(c.Xt, fr)
        for i in range(1, len(g)):
            if g[i][0] - g[i - 1][0] > 1000:
                continue
            dp = sgn(p[i] - p[i - 1], 0.5)
            dl = sgn(pos(g[i][4] & 15) - pos(g[i - 1][4] & 15))
            tot[dp + 1, dl + 1] += 1
    print(f"{inst}: {len(canciones)} oficiales, Experto, pares ≤ 1 s = {tot.sum()}")
    print("              botón baja   igual   sube")
    for k, nom in enumerate(("tono baja", "tono igual", "tono sube")):
        f = tot[k] / max(1, tot[k].sum())
        print(f"  {nom:11s}  " + "  ".join(f"{v:6.1%}" for v in f) + f"   (n={tot[k].sum()})")
    cambio = tot[0, 0] + tot[2, 2]
    print(f"  cuando el tono cambia, el botón va en la MISMA dirección: {cambio / max(1, tot[0].sum() + tot[2].sum()):.1%};"
          f" en la contraria: {(tot[0, 2] + tot[2, 0]) / max(1, tot[0].sum() + tot[2].sum()):.1%}")
    return tot


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "oficiales":
        oficiales(sys.argv[2] if len(sys.argv) > 2 else "guitar")


def emparejar(pred, ref, tol=60):
    """pred/ref [(ms, lanes)] -> lista de (i_pred, j_ref) con el mejor desfase global (como comparar_metodos.puntuar)."""
    rm = np.array([r[0] for r in ref]); best = None
    for off in range(-100, 101, 10):
        usados = set(); pares = []
        for i, (ms, ln) in enumerate(pred):
            m = ms + off; j = int(np.searchsorted(rm, m))
            cand = [k for k in (j - 1, j, j + 1, j - 2, j + 2) if 0 <= k < len(rm) and k not in usados and abs(rm[k] - m) <= tol]
            if not cand: continue
            k = min(cand, key=lambda k: abs(rm[k] - m)); usados.add(k); pares.append((i, k))
        if best is None or len(pares) > len(best): best = pares
    return best


def direccion(pred, ref):
    """De las notas acertadas seguidas (también seguidas en la oficial, ≤ 1 s): % con la misma dirección de botón;
    además % de botón exacto y la matriz 3x3."""
    pares = emparejar(pred, ref)
    m = np.zeros((3, 3), int); exacto = 0
    for (i0, j0), (i1, j1) in zip(pares, pares[1:]):
        if j1 != j0 + 1 or i1 != i0 + 1 or ref[j1][0] - ref[j0][0] > 1000: continue
        dr = sgn(pos(ref[j1][1]) - pos(ref[j0][1])); dp = sgn(pos(pred[i1][1]) - pos(pred[i0][1]))
        m[dr + 1, dp + 1] += 1
    exacto = sum(pred[i][1] == ref[j][1] for i, j in pares) / max(1, len(pares))
    return m, exacto


def nuestras(metodo, inst="guitar", reglas=True):
    import copy, soundfile as sf, oficiales as O, completar as CP, proyecto as P, comparar_metodos as CM
    DIRS = os.path.join(os.path.dirname(HERE), "datos", "separadores")
    va = T.reparto(T.lista_canciones())[1]
    tot = np.zeros((3, 3), int); ex = []
    if not reglas:
        CP.aplicar_reglas = lambda *a, **k: None
        import variedad; variedad.enriquecer = lambda *a, **k: None
    for n in va:
        src = os.path.join(DIRS, n, "oficial" if metodo == "limpia" else metodo, inst + ".wav")
        p = json.load(open(os.path.join(O.SALIDA, n, "partitura.json")))
        y, sr = sf.read(src, dtype="float32")
        pj = CM.proyecto_de(p); f = CP._Rejilla(P.mapa_tiempo(pj)).m.ms_de
        pm = copy.deepcopy(pj); CP.generar(pm, inst, y, sr, informe=lambda *_: None)
        pred = [(f(g["t"]), g["lanes"]) for g in pm["niveles"][3][inst]["gemas"]]
        ref = [(x[0], x[4] & 15) for x in p["gemas"][inst][3]]
        m, e = direccion(pred, ref); tot += m; ex.append(e)
        print(f"  {n:20s} misma dirección {(m[0,0]+m[1,1]+m[2,2])/max(1,m.sum()):.1%}  botón exacto {e:.1%}", flush=True)
    print(f"{metodo} {inst} {'con reglas' if reglas else 'SIN reglas ni variedad'}: misma dirección "
          f"{np.trace(tot)/max(1,tot.sum()):.1%} (n={tot.sum()}), botón exacto {np.mean(ex):.1%}")
    print("   oficial\nuestra  baja   igual   sube")
    for k, nom in enumerate(("baja", "igual", "sube")):
        f = tot[k] / max(1, tot[k].sum()); print(f"   {nom:6s}        " + "  ".join(f"{v:6.1%}" for v in f))
    return tot


if __name__ == "__main__" and sys.argv[1] == "nuestras":
    nuestras(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "guitar", reglas="--sin-reglas" not in sys.argv)
