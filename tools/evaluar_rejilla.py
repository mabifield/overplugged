"""Precisión de la REJILLA de pulsos (base de todo: las notas se ajustan a ella y el juego dibuja los compases con ella).
Contra los mapas de tempo de las 12 oficiales reservadas y, si existe, contra el chart a mano de ROSE (ZNANA2).
Uso: python evaluar_rejilla.py    (compara los métodos de transcribir.METODOS_REJILLA)"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import transcriptor as T, transcribir as TR

CACHE = os.path.join(os.path.dirname(HERE), "datos", "comparar", "pulsos_cache")


def casos():
    os.makedirs(CACHE, exist_ok=True)
    _, va = T.reparto(T.lista_canciones())
    for n in va:
        f = os.path.join(CACHE, n + ".npz")
        if not os.path.exists(f):
            c = T.Cancion(n, "pulsos")
            np.savez(f, P=T.predecir("pulsos", c.X.astype(np.float32)), ref=np.where(c.Y[0] >= 1)[0] * 10.0,
                     refc=np.where(c.Y[1] >= 1)[0] * 10.0)
        z = np.load(f); yield n, z["P"], z["ref"], z["refc"], None
    f = os.path.join(CACHE, "ROSE_chart.npz")
    if os.path.exists(f):
        z = np.load(f); yield "ROSE (chart a mano)", z["P"], z["ref"], z["refc"], None


def medir(b_ms, fase, ref, refc):
    a0, a1 = ref[0] - 100, ref[-1] + 100
    j = np.clip(np.searchsorted(b_ms, ref), 1, len(b_ms) - 1)
    d = np.minimum(np.abs(b_ms[j] - ref), np.abs(b_ms[j - 1] - ref))
    det = b_ms[(b_ms >= a0) & (b_ms <= a1)]
    i0 = int(np.searchsorted(b_ms, a0))
    bar = np.array([b_ms[i] for i in range(i0, i0 + len(det)) if (i - fase) % 4 == 0])
    pc = np.mean([np.min(np.abs(refc - v)) <= 50 for v in bar]) if len(bar) and len(refc) else 0
    extra = len(det) / len(ref)
    return [np.median(d), np.percentile(d, 90), np.mean(d <= 35), pc, extra]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    metodos = sys.argv[1:] or list(TR.METODOS_REJILLA)
    tot = {m: [] for m in metodos}
    for n, P, ref, refc, bpm_a in casos():
        lin = f"{n[:22]:22s}"
        for m in metodos:
            b, fase, bpm = TR.mapa_de_pulsos(P, P.shape[1], bpm_a, metodo=m)
            r = medir(b, fase, ref, refc); tot[m].append(r)
            lin += f" | {m}: {r[0]:3.0f}/{r[1]:3.0f} ms {r[2]:4.0%} compás {r[3]:4.0%} x{r[4]:.2f}"
        print(lin, flush=True)
    for m in metodos:
        a = np.array(tot[m]); print(f"MEDIA {m:10s} err mediana {a[:,0].mean():.0f} ms · p90 {a[:,1].mean():.0f} ms · "
                                    f"pulsos <=35 ms {a[:,2].mean():.0%} · compás bien {a[:,3].mean():.0%} · densidad x{np.median(a[:,4]):.2f}")
