"""Alternar de mano en los tramos rápidos, como Harmonix (modelo: The Trooper, la partitura oficial más difícil de RBU).

En la PSP rojo y amarillo van en la mano izquierda y verde y azul en la derecha. Medido en las 98 oficiales (Experto):
con 150 ms o menos entre dos notas, el 87-89 % alterna de mano, solo el 2-5 % cambia de botón dentro de la misma mano y
el 4-6 % repite botón. En The Trooper los trinos favoritos son rojo<->verde y amarillo<->azul ("con un espacio"), luego
amarillo<->verde y azul<->rojo, y el par se desplaza cuando la melodía sube o baja.

Regla:
  - Tramo rápido = notas sueltas (un carril) seguidas con <= GAP_MS entre una y la siguiente. Un acorde corta el tramo.
  - Dentro del tramo cada nota se recoloca (Viterbi sobre los 4 carriles) con estas condiciones:
      * PROHIBIDO: dos notas seguidas en la misma mano (en batería se permite repetir el mismo botón: bombo doble).
      * coste por alejarse del carril original, por invertir el sentido de la melodía y por no repetir el trino.
  - Acordes rojo+amarillo (los dos en la mano izquierda, cruceta arriba+izquierda) -> rojo+verde. Harmonix casi no los usa.
  - Lo lento no se toca y el ritmo nunca cambia: solo colores.
Sustituye a manos.py (que solo veía rachas de 3+ notas con 2 cambios de botón).
Uso: python alternar.py <proyecto.json> [--gap 150]     (solo informa, no escribe)
"""
import bisect

GAP_MS = 150
ROJO, AMARILLO, VERDE, AZUL = 1, 2, 4, 8
POS = {ROJO: 0, AMARILLO: 1, VERDE: 2, AZUL: 3}          # de grave a agudo: R A | V Z
BIT = [ROJO, AMARILLO, VERDE, AZUL]
INF = 1e9

# pesos (ajustados midiendo contra las oficiales: ver medir_alternar.py)
P_LEJOS = 1.0          # por carril de distancia al original
P_SENTIDO = 3.0        # la melodía subía y ahora baja (o al revés)
P_TRINO = 0.6          # no repetir la nota de hace dos (los trinos A B A B son lo natural)
P_REPITE = 2.5         # repetir botón (solo batería)


def mano(p): return p // 2


def sign(x): return (x > 0) - (x < 0)


def recolocar(orig, bateria=False):
    """orig = posiciones 0..3 de un tramo rápido. Devuelve las nuevas posiciones (Viterbi)."""
    n = len(orig)
    coste = [[abs(p - orig[0]) * P_LEJOS for p in range(4)]]
    atras = [[0] * 4]
    for i in range(1, n):
        fila, ptr = [INF] * 4, [0] * 4
        for p in range(4):
            local = abs(p - orig[i]) * P_LEJOS
            for q in range(4):
                if coste[i - 1][q] >= INF: continue
                if p == q:
                    if not bateria: continue
                    c = P_REPITE
                elif mano(p) == mano(q):
                    continue
                else:
                    c = 0.0
                d = sign(orig[i] - orig[i - 1])
                if d and sign(p - q) != d: c += P_SENTIDO
                tot = coste[i - 1][q] + local + c
                if tot < fila[p]: fila[p], ptr[p] = tot, q
        coste.append(fila); atras.append(ptr)
    # reconstruir y luego un repaso del trino (barato): si el original repetía a dos de distancia, intentar repetir
    p = min(range(4), key=lambda k: coste[-1][k])
    out = [p]
    for i in range(n - 1, 0, -1):
        p = atras[i][p]; out.append(p)
    out.reverse()
    return trino(out, orig, bateria)


def trino(out, orig, bateria):
    """Donde el original hacía X ? X (misma nota a dos de distancia) y el resultado no, probar a igualarla si sigue
    cumpliendo la regla de manos con sus vecinas."""
    out = list(out)
    for i in range(2, len(out)):
        if orig[i] == orig[i - 2] and out[i] != out[i - 2]:
            c = out[i - 2]
            ok = (c != out[i - 1] or bateria) and (mano(c) != mano(out[i - 1]) or c == out[i - 1])
            if i + 1 < len(out):
                ok = ok and (c != out[i + 1] or bateria) and (mano(c) != mano(out[i + 1]) or c == out[i + 1])
            if ok and abs(c - orig[i]) * P_LEJOS <= abs(out[i] - orig[i]) * P_LEJOS + P_TRINO:
                out[i] = c
    return out


def tramos(gemas, ms_de, gap=GAP_MS):
    """Listas de índices de notas sueltas seguidas a <= gap ms (2 o más)."""
    out, cur = [], []
    for i, g in enumerate(gemas):
        suelta = g["lanes"] in POS
        if cur and (not suelta or ms_de(g["t"]) - ms_de(gemas[cur[-1]]["t"]) > gap):
            if len(cur) >= 2: out.append(cur)
            cur = []
        if suelta: cur.append(i)
    if len(cur) >= 2: out.append(cur)
    return out


def alternar(gemas, ms_de, gap=GAP_MS, bateria=False):
    """Cambia los carriles en el sitio (gemas ordenadas por t). Devuelve cuántas notas cambian."""
    n = 0
    for g in gemas:
        if g["lanes"] == ROJO | AMARILLO:
            g["lanes"] = ROJO | VERDE; n += 1
    for idx in tramos(gemas, ms_de, gap):
        orig = [POS[gemas[i]["lanes"]] for i in idx]
        nuevo = recolocar(orig, bateria)
        for i, p in zip(idx, nuevo):
            if BIT[p] != gemas[i]["lanes"]:
                gemas[i]["lanes"] = BIT[p]; n += 1
    return n


def ms_de_mapa(mapa):
    T = mapa["tempo"]; tk = [r[0] for r in T]
    def f(t):
        r = T[max(0, bisect.bisect_right(tk, t) - 1)]
        return r[1] + (t - r[0]) * r[2]
    return f


def alternar_proyecto(pj, mapa, gap=GAP_MS, instrumentos=("drums", "bass", "guitar", "vocals")):
    """Aplica a todas las dificultades. Devuelve {(nivel, inst): notas cambiadas} (solo los que cambian)."""
    f = ms_de_mapa(mapa); res = {}
    for lv, nv in enumerate(pj["niveles"]):
        for k in instrumentos:
            if k in nv:
                gs = sorted(nv[k]["gemas"], key=lambda g: g["t"])
                c = alternar(gs, f, gap, bateria=(k == "drums"))
                if c: res[(lv, k)] = c
    return res


if __name__ == "__main__":
    import sys, json, copy, os
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import proyecto as P
    pj = json.load(open(sys.argv[1], encoding="utf-8"))
    gap = float(sys.argv[sys.argv.index("--gap") + 1]) if "--gap" in sys.argv else GAP_MS
    r = alternar_proyecto(copy.deepcopy(pj), P.mapa_tiempo(pj), gap)
    for (lv, k), c in sorted(r.items()):
        print(f"{['Fácil', 'Medio', 'Difícil', 'Experto'][lv]:8s} {k:7s} {c} notas")
