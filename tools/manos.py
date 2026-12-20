"""Repartir entre las dos manos las rachas rápidas que caen en una sola.

En la PSP rojo y amarillo se tocan con la mano izquierda (L y la cruceta) y verde y azul con la derecha (botón y R).
Alternar deprisa entre los dos botones de UNA mano cuesta mucho; alternar entre manos, no.

Racha = 3 notas seguidas o más, todas en los carriles de una misma mano, más juntas que GAP_MS entre sí y con al menos
2 cambios de botón (repetir el mismo botón se toca bien).
Arreglo: racha de la izquierda -> un carril a la derecha (rojo->amarillo, amarillo->verde);
         racha de la derecha   -> un carril a la izquierda (azul->verde, verde->amarillo).
Así R Y R Y pasa a Y G Y G y G B G B a Y G Y G: las dos manos se turnan y la forma de la melodía se conserva.

La misma regla está en el editor (editor.html: rachasMano / repartirManos); si cambia una, cambiar la otra.
Uso: python manos.py <proyecto.json> [--gap 200]     (solo informa, no escribe)
"""
import bisect

GAP_MS = 200
IZQ, DER = 0b0011, 0b1100


def mano(lanes):
    if lanes and not lanes & ~IZQ: return IZQ
    if lanes and not lanes & ~DER: return DER
    return 0


def mover(lanes, m):
    """m = IZQ: un carril a la derecha; m = DER: un carril a la izquierda."""
    return ((lanes << 1) & 0b0110) if m == IZQ else ((lanes >> 1) & 0b0110)


def rachas(gemas, ms_de, gap=GAP_MS):
    out, cur, cur_m = [], [], 0

    def cierra():
        cambios = sum(1 for a, b in zip(cur, cur[1:]) if a["lanes"] != b["lanes"])
        if len(cur) >= 3 and cambios >= 2:
            out.append((cur_m, list(cur)))
        cur.clear()

    for g in gemas:
        m = mano(g["lanes"])
        if not m or (cur and (m != cur_m or ms_de(g["t"]) - ms_de(cur[-1]["t"]) >= gap)):
            cierra()
        if m:
            cur.append(g); cur_m = m
    cierra()
    return out


def ms_de_mapa(mapa):
    T = mapa["tempo"]; tk = [r[0] for r in T]
    def f(t):
        r = T[max(0, bisect.bisect_right(tk, t) - 1)]
        return r[1] + (t - r[0]) * r[2]
    return f


def repartir(gemas, ms_de, gap=GAP_MS):
    """Cambia los carriles en el sitio. Devuelve cuántas notas se han movido."""
    n = 0
    orden = sorted(gemas, key=lambda g: g["t"])
    for _ in range(4):            # al mover, las notas vecinas pueden formar una racha nueva: repetir hasta que no quede
        rr = rachas(orden, ms_de, gap)
        if not rr: break
        for m, run in rr:
            for g in run:
                g["lanes"] = mover(g["lanes"], m); n += 1
    return n


def repartir_proyecto(pj, mapa, gap=GAP_MS, instrumentos=("drums", "bass", "guitar", "vocals")):
    """Aplica a todas las dificultades. Devuelve {(nivel, inst): notas movidas} (solo los que cambian)."""
    f = ms_de_mapa(mapa); res = {}
    for lv, nv in enumerate(pj["niveles"]):
        for k in instrumentos:
            if k in nv:
                c = repartir(nv[k]["gemas"], f, gap)
                if c: res[(lv, k)] = c
    return res


if __name__ == "__main__":
    import sys, json, copy, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import proyecto as P
    pj = json.load(open(sys.argv[1], encoding="utf-8"))
    gap = float(sys.argv[sys.argv.index("--gap") + 1]) if "--gap" in sys.argv else GAP_MS
    r = repartir_proyecto(copy.deepcopy(pj), P.mapa_tiempo(pj), gap)
    for (lv, k), c in sorted(r.items()):
        print(f"{['Fácil', 'Medio', 'Difícil', 'Experto'][lv]:8s} {k:7s} {c} notas")
