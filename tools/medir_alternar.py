"""Mide alternar.py contra las oficiales.

  python medir_alternar.py [--gap 150] [--ver ZCANCION]
  - Oficiales (datos/oficiales, Experto): % de notas que alternar.py cambiaría (debe ser bajo: ya están "bien").
  - Customs (customs/Z*/proyecto.json, Experto): pares rápidos antes/después (alterna / misma mano / mismo botón).
  - --ver: el tramo rápido más largo de la guitarra de esa canción, antes y después.
"""
import collections, copy, glob, json, os, sys
sys.stdout.reconfigure(encoding="utf-8")
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import alternar as A, proyecto as P

RAIZ = os.path.dirname(AQUI)
INST = ("drums", "bass", "guitar")
N = {1: "R", 2: "A", 4: "V", 8: "Z"}


def nom(l): return "".join(N[b] for b in (1, 2, 4, 8) if l & b)


def clase(a, b):
    if a == b: return "mismo"
    ma = A.mano(A.POS[a]) if a in A.POS else (0 if not a & 12 else 1 if not a & 3 else None)
    mb = A.mano(A.POS[b]) if b in A.POS else (0 if not b & 12 else 1 if not b & 3 else None)
    if ma is None or mb is None: return "acorde"
    return "misma mano" if ma == mb else "alterna"


def pares(gs, ms_de, gap):
    c = collections.Counter()
    for a, b in zip(gs, gs[1:]):
        if ms_de(b["t"]) - ms_de(a["t"]) <= gap: c[clase(a["lanes"], b["lanes"])] += 1
    return c


def fmt(c):
    n = sum(c.values()) or 1
    return f"{n:5d} pares  " + "  ".join(f"{k} {c[k] / n:4.0%}" for k in ("alterna", "misma mano", "mismo", "acorde"))


def main():
    gap = float(sys.argv[sys.argv.index("--gap") + 1]) if "--gap" in sys.argv else A.GAP_MS
    print(f"== OFICIALES (Experto, gap {gap:.0f} ms): notas que cambiaría")
    ident = lambda t: t
    for k in INST:
        tot = cam = 0; antes = collections.Counter(); desp = collections.Counter(); peor = []
        for f in sorted(glob.glob(os.path.join(RAIZ, "datos", "oficiales", "*", "partitura.json"))):
            gs = [{"t": x[0], "lanes": x[4] & 15} for x in json.load(open(f))["gemas"][k][3]]
            antes += pares(gs, ident, gap)
            c = A.alternar(gs, ident, gap, bateria=(k == "drums"))
            desp += pares(gs, ident, gap)
            tot += len(gs); cam += c; peor.append((c / max(1, len(gs)), os.path.basename(os.path.dirname(f))))
        peor.sort(reverse=True)
        print(f"  {k:6s} {cam}/{tot} = {cam / tot:.1%}   más tocadas: " + ", ".join(f"{n} {p:.0%}" for p, n in peor[:3]))
        print(f"         antes   {fmt(antes)}\n         después {fmt(desp)}")
    print(f"\n== CUSTOMS (Experto)")
    for pj_path in sorted(glob.glob(os.path.join(RAIZ, "Z*", "proyecto.json"))):
        pj = json.load(open(pj_path, encoding="utf-8")); f = A.ms_de_mapa(P.mapa_tiempo(pj))
        nombre = os.path.basename(os.path.dirname(pj_path))
        for k in INST:
            gs = sorted(copy.deepcopy(pj["niveles"][3][k]["gemas"]), key=lambda g: g["t"])
            a = pares(gs, f, gap); c = A.alternar(gs, f, gap, bateria=(k == "drums")); d = pares(gs, f, gap)
            print(f"  {nombre:20s} {k:6s} cambia {c:4d}/{len(gs)}\n      antes   {fmt(a)}\n      después {fmt(d)}")
    if "--ver" in sys.argv:
        nombre = sys.argv[sys.argv.index("--ver") + 1]
        pj = json.load(open(os.path.join(RAIZ, nombre, "proyecto.json"), encoding="utf-8")); f = A.ms_de_mapa(P.mapa_tiempo(pj))
        for k in ("guitar", "bass"):
            gs = sorted(pj["niveles"][3][k]["gemas"], key=lambda g: g["t"])
            tr = max(A.tramos(gs, f, gap), key=len, default=[])[:32]
            antes = " ".join(nom(gs[i]["lanes"]) for i in tr)
            A.alternar(gs, f, gap, bateria=False)
            print(f"\n{nombre} {k}, tramo rápido más largo ({len(tr)} notas, desde {f(gs[tr[0]]['t']) / 1000:.1f} s):"
                  f"\n  antes   {antes}\n  después " + " ".join(nom(gs[i]["lanes"]) for i in tr))


if __name__ == "__main__":
    main()
