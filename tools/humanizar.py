"""Humanizar el Experto: que sea difícil como The Trooper, pero humanamente tocable en la PSP.

Medido en las 98 oficiales (Experto) y en The Trooper (la partitura oficial más difícil de RBU, referencia del usuario):
lo que nuestras customs (sacadas del Expert de Rock Band) tienen de más NO es densidad media, sino RÁFAGAS a velocidad
extrema durante mucho rato:
  notas a < 80 ms seguidas : Trooper guitarra 8, batería 4; oficiales p99 guitarra 8, bajo 4    (WTTF: 36 y 25)
  notas a < 100 ms seguidas: Trooper guitarra 27, batería 15, bajo 3; récord oficial de bajo 47 (Kickstart bajo: 156)
  acordes dentro de lo rápido: oficiales ~3 %, nuestras 23-36 % (batería)

Pasos (solo Experto; las demás dificultades ya van bien):
  1. Acordes metidos en una ráfaga (< 100 ms con la nota de al lado) -> una sola nota.
  2. Ráfagas más largas que el límite -> se quitan notas por orden de "debilidad" hasta que ninguna se pase:
     primero las que NO están en el Difícil de Rock Band (lo redujo una persona: es la guía de lo importante) y caen más
     a contratiempo (fusas, semicorcheas impares, corcheas impares...). Así una tirada de semicorcheas imposible se
     convierte en corcheas allí donde haga falta, en vez de trocearse.
  3. alternar.py (manos y acordes rojo+amarillo).
El ritmo de lo que queda no se mueve; solo se quitan notas y se cambian colores.
Uso: python humanizar.py <proyecto.json>     (solo informa, no escribe)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alternar as A

# límites: (ms, máximo de notas seguidas con huecos por debajo de ms) por instrumento; de The Trooper / oficiales p99
LIMITES = {
    "guitar": [(80, 8), (100, 27)],
    "bass":   [(80, 4), (100, 12)],
    "drums":  [(80, 5), (100, 15)],
    "vocals": [(80, 4), (100, 8)],
}
RAPIDO_ACORDE = 100


def nivel_metrico(t):
    """0 = en el pulso, 1 = corchea, 2 = semicorchea, 3 = fusa, 4 = lo demás (tresillos, etc). Ticks a 480 por negra."""
    for n, m in enumerate((480, 240, 120, 60)):
        if t % m == 0: return n
    return 4


def un_carril(lanes, vecino):
    """De un acorde, la nota que cae en la otra mano que el vecino (si se puede); si no, la más aguda."""
    bits = [b for b in A.BIT if lanes & b]
    if vecino in A.POS:
        otra = [b for b in bits if A.mano(A.POS[b]) != A.mano(A.POS[vecino])]
        if otra: return otra[-1]
    return bits[-1]


def rachas(gs, ms, lim):
    """Índices [ini, fin] (incluidos) de tramos con huecos < lim ms."""
    out, ini = [], 0
    for i in range(1, len(gs) + 1):
        if i == len(gs) or ms[i] - ms[i - 1] >= lim:
            if i - 1 > ini: out.append((ini, i - 1))
            ini = i
    return out


def humanizar(gs, ms_de, guia_t, inst):
    """gs: gemas del Experto ordenadas por t (se modifica la lista). guia_t: set de ticks del Difícil.
    Devuelve {"acordes": n, "quitadas": n, "alternar": n}."""
    res = {"acordes": 0, "quitadas": 0, "alternar": 0}
    ms = [ms_de(g["t"]) for g in gs]
    # 1. acordes dentro de ráfagas
    for i, g in enumerate(gs):
        if g["lanes"] in A.POS: continue
        cerca = [j for j in (i - 1, i + 1) if 0 <= j < len(gs) and abs(ms[j] - ms[i]) < RAPIDO_ACORDE]
        if cerca:
            g["lanes"] = un_carril(g["lanes"], gs[cerca[0]]["lanes"]); res["acordes"] += 1
    # 2. ráfagas demasiado largas
    for lim, maximo in LIMITES.get(inst, []):
        while True:
            malas = [(a, b) for a, b in rachas(gs, ms, lim) if b - a + 1 > maximo]
            if not malas: break
            borrar = set()
            for a, b in malas:
                # candidata más débil: fuera del Difícil, más a contratiempo; nunca la primera ni la última de la ráfaga.
                # Entre iguales, la más cercana al punto donde la ráfaga se pasa del límite.
                corte = a + maximo
                cand = range(a + 1, b)
                i = max(cand, key=lambda k: ((gs[k]["t"] not in guia_t), nivel_metrico(gs[k]["t"]),
                                             gs[k].get("len", 0) == 0, -abs(k - corte)))
                borrar.add(i)
            for i in sorted(borrar, reverse=True):
                del gs[i]; del ms[i]; res["quitadas"] += 1
    # 3. manos (la batería con su regla propia, que respeta el papel de cada golpe: ver bateria.py)
    if inst == "drums":
        import bateria as B
        res["alternar"] = B.alternar(gs, ms_de)
    else:
        res["alternar"] = A.alternar(gs, ms_de)
    return res


def humanizar_proyecto(pj, mapa, instrumentos=("drums", "bass", "guitar", "vocals")):
    """Aplica al Experto (niveles[3]) usando el Difícil (niveles[2]) como guía. Devuelve {inst: resumen}."""
    f = A.ms_de_mapa(mapa); out = {}
    x, d = pj["niveles"][3], pj["niveles"][2]
    for k in instrumentos:
        if k not in x: continue
        gs = sorted(x[k]["gemas"], key=lambda g: g["t"])
        guia = {g["t"] for g in d.get(k, {}).get("gemas", [])}
        r = humanizar(gs, f, guia, k)
        x[k]["gemas"] = gs
        r["antes"], r["despues"] = len(gs) + r["quitadas"], len(gs)
        out[k] = r
    return out


if __name__ == "__main__":
    import json, copy
    sys.stdout.reconfigure(encoding="utf-8")
    import proyecto as P
    pj = json.load(open(sys.argv[1], encoding="utf-8"))
    for k, r in humanizar_proyecto(copy.deepcopy(pj), P.mapa_tiempo(pj)).items():
        print(f"{k:7s} {r['antes']} -> {r['despues']} notas (quitadas {r['quitadas']}, acordes a una {r['acordes']},"
              f" colores {r['alternar']})")
