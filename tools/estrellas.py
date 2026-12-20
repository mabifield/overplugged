"""Cortes de estrellas de una custom (1 a 5 y oro), calculados con SUS notas.

Hallazgo (2026-11-24): el juego NO calcula los cortes: vienen escritos en BEATMATCH.STR(.EDAT), en cada uno de los 4
bloques (Fácil..Experto), 8 palabras justo antes de la huella del ATM (offset 0x4b24 del bloque):
    [3★, Y, 1★, 2★, 3★, 4★, 5★, oro]        (enteros sin signo, little endian)
Las customs llevaban los de la plantilla (CONSTANTMOTION, la partitura más densa del juego) -> casi imposible pasar de 3★.
Comprobado en el laboratorio con el piloto automático: misma custom y misma puntuación, 3★ con la plantilla de Constant
Motion y 4★ con la de Afterlife; los valores de RAM (0x096e9d8c) son exactamente los del archivo.

Y = puntuación de referencia. Ajustado con las 98 oficiales x 4 dificultades (datos/estrellas_oficiales.json):
    Y ≈ A[nivel] · notas (botones a pulsar de las 4 pistas, un acorde de 2 cuenta 2) + B[nivel] · segundos de notas largas
    error medio ~8 %. Proporciones de los cortes sobre Y (mediana de las oficiales, desviación < 1,2 %):
    3★ 0.1611 (1★ y 2★ = 1/3 y 2/3 de 3★), 4★ 0.4757, 5★ 0.7903, oro 0.8742.
Uso: python estrellas.py <proyecto.json> [BEATMATCH a parchear]
"""
import os, struct, sys, bisect

A = [786.6, 791.9, 825.9, 849.6]
B = [1454.9, 1313.3, 1048.4, 884.6]
R3, R4, R5, ORO = 0.1611, 0.4757, 0.7903, 0.8742
INSTR = ("drums", "bass", "guitar", "vocals")


def ms_de_mapa(mapa):
    T = mapa["tempo"]; tk = [r[0] for r in T]
    def f(t):
        r = T[max(0, bisect.bisect_right(tk, t) - 1)]
        return r[1] + (t - r[0]) * r[2]
    return f


def calcular(pj, mapa=None):
    """-> lista de 4 listas de 8 enteros (una por dificultad, Fácil..Experto)."""
    if mapa is None:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import proyecto as P
        mapa = P.mapa_tiempo(pj)
    f = ms_de_mapa(mapa); out = []
    for lv in range(4):
        notas = sus = 0
        for k in INSTR:
            for g in pj["niveles"][lv].get(k, {}).get("gemas", []):
                notas += bin(int(g["lanes"]) & 15).count("1")
                if g.get("len"): sus += (f(g["t"] + g["len"]) - f(g["t"])) / 1000
        Y = A[lv] * notas + B[lv] * sus
        s3 = int(round(R3 * Y))
        out.append([s3, int(round(Y)), int(round(s3 / 3)), int(round(2 * s3 / 3)), s3,
                    int(round(R4 * Y)), int(round(R5 * Y)), int(round(ORO * Y))])
    return out


def localizar(data):
    """Offsets de los 4 grupos de cortes en un BEATMATCH (ordenados = Fácil..Experto)."""
    n = len(data) // 4
    u = struct.unpack(f"<{n}I", data[:n * 4])
    res = []
    for i in range(n - 8):
        s3 = u[i + 4]
        if s3 < 100 or u[i] != s3: continue
        if abs(u[i + 2] * 3 - s3) <= 6 and abs(u[i + 3] * 3 - 2 * s3) <= 6 and s3 < u[i + 5] < u[i + 6] < u[i + 7] < u[i + 1]:
            res.append(i * 4)
    if len(res) != 4:
        raise ValueError(f"esperaba 4 grupos de cortes de estrellas en la plantilla y hay {len(res)}")
    return res


def escribir(beatmatch_path, pj, mapa=None):
    """Parchea en el sitio el BEATMATCH (copia de la plantilla de la custom). Devuelve los valores escritos."""
    data = bytearray(open(beatmatch_path, "rb").read())
    vals = calcular(pj, mapa)
    for off, v in zip(localizar(bytes(data)), vals):
        struct.pack_into("<8I", data, off, *v)
    tmp = beatmatch_path + ".tmp"
    open(tmp, "wb").write(data)
    os.replace(tmp, beatmatch_path)
    return vals


if __name__ == "__main__":
    import json
    sys.stdout.reconfigure(encoding="utf-8")
    pj = json.load(open(sys.argv[1], encoding="utf-8"))
    vals = escribir(sys.argv[2], pj) if len(sys.argv) > 2 else calcular(pj)
    for lv, v in enumerate(vals):
        print(f"{['Fácil', 'Medio', 'Difícil', 'Experto'][lv]:8s} Y {v[1]:>9,}  1★ {v[2]:>9,}  3★ {v[4]:>9,}  4★ {v[5]:>9,}"
              f"  5★ {v[6]:>9,}  oro {v[7]:>9,}")
