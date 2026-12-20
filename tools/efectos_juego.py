"""EFECTOS EN EL JUEGO: escribe los efectos del proyecto (pj["efectos"]) en el BEATMATCH de una custom.

Formato descifrado el 2026-11-27 (laboratorio con Less Talk More Rokk; detalles en DISEÑO.md):
- En 0x4ab0 del BEATMATCH: {puntero a la lista de eventos, capacidad}. La lista son registros de 80 B
    {1, 0x09f40000|id, 0, -1, f32 tick, f32 tick, 0, 5, 0, 0, NaN, NaN, 0, 0, 0, 1.0, -1, NaN, NaN, NaN}
  ordenados por tick (ticks de 480 por negra, los de la partitura); los huecos libres llevan NaN en el campo 0.
  El juego cambia 5 -> 6 en el campo 7 unos segundos antes de cada evento (lo prepara por adelantado).
- id = posición en una tabla de punteros (cabecera {n, ptr} detrás de la lista genérica de 45 registros) a
  scripts de una pequeña máquina virtual (intérprete FUN_08945548): 01 = cabecera; 16 LL NN = llamar a la función
  nativa NN con LL-1 palabras de argumentos (p. ej. nombres codificados de planos de cámara); ff = fin. Así:
      01 01 31 00 | 16 01 VV 00 | ff 00 00 00     = «llamar a la función VV» (efecto de pantalla si VV = 36..52)
  El juego ejecuta el script de cada registro EXACTAMENTE en su tick (el reloj de la canción va en ticks).
- La plantilla de las customs (Constant Motion) trae sus propios ajustes de imagen: por eso salían efectos «por
  casualidad». Aquí se quitan los eventos con número y se ponen los del proyecto: «VV» al empezar cada efecto y
  APAGADO al terminar. Los planos de cámara de la plantilla se quedan como están.
"""
import struct, sys, json

BASE = 0x096e5280                 # dirección de carga del BEATMATCH (igual en todas las canciones)
CAB_LISTA = 0x4ab0
NAN = 0x7f800001

# Los números son FUNCIONES nativas sin argumentos del intérprete de scripts del juego (tabla 0x08b89f80, entradas de 12 B
# {hash, firma, código}); 36..52 manejan la tabla de efectos de pantalla (0x08c23fe0): paran los activos y lanzan los suyos.
# 32, 33 y 35 tocan la partida (¡no usarlas!), 34 no hace nada. Catálogo medido en el laboratorio (exp11, 2026-11-27):
TIPOS = {
    "fx42": 42,   # morado con rayas VHS
    "fx39": 39,   # visión nocturna verde con rayas
    "fx41": 41,   # rayas VHS (sin cambiar el color)
    "fx40": 40,   # blanco y negro antiguo con rayas
    "fx47": 47,   # sepia
    "fx48": 48,   # sepia oscuro
    "fx45": 45,   # blanco y negro de alto contraste
    "fx50": 50,   # película antigua en blanco y negro
    "fx49": 49,   # película oscura con grano
    "fx46": 46,   # negativo
    "fx51": 51,   # tinte azul verdoso
    "fx38": 38,   # desenfoque de movimiento
    "fx52": 52,   # espejo / caleidoscopio
    # nombres antiguos del editor (antes del catálogo)
    "filtro_morado": 42, "filtro_verde": 39, "byn": 45,
}
APAGADO = 36                      # para todos los efectos de pantalla y no lanza ninguno
ACTIVO = True                     # verificado en el laboratorio con una custom (Medio y Experto), 2026-11-27


def u32(b, o): return struct.unpack_from("<I", b, o)[0]
def f32(b, o): return struct.unpack_from("<f", b, o)[0]


def _lista_generica(b):
    es = lambda o: u32(b, o) == 1 and (u32(b, o + 4) >> 16) == 0x09f4 and u32(b, o + 12) == 0xffffffff
    for o in range(0, len(b) - 80 * 46, 4):
        if es(o) and f32(b, o + 96) == 6000.0 and es(o + 80):
            return o
    raise ValueError("no encuentro la lista genérica de eventos")


def _minicomando(b, o):
    """-> lista de valores numéricos (ajustes de imagen) del minicomando en o, y su longitud en bytes."""
    nums, i = [], o
    for _ in range(300):
        w = b[i:i + 4]
        if w[0] == 0xff: return nums, i + 4 - o
        if w[0] == 0x01: i += 4
        elif w[0] == 0x16 and w[1] == 0x01: nums.append(w[2] | (w[3] << 8)); i += 4
        elif w[0] == 0x16 and w[1] in (0x02, 0x03): i += 8
        else: return nums, None
    return nums, None


def analizar(b):
    p, cap = u32(b, CAB_LISTA) - BASE, u32(b, CAB_LISTA + 4)
    # la lista genérica (45 registros) viene en la misma cabecera: 0x4ac0 = {puntero, 45}
    gen = u32(b, CAB_LISTA + 16) - BASE if u32(b, CAB_LISTA + 20) == 45 else _lista_generica(b)
    h = next(h for h in range(gen + 45 * 80, gen + 45 * 80 + 0x1000, 4)
             if 50 < u32(b, h) < 4000 and 0 < u32(b, h + 4) - BASE - h <= 0x40)
    n, arr = u32(b, h), u32(b, h + 4) - BASE
    ent = [u32(b, arr + 4 * i) - BASE for i in range(n)]
    regs = []
    for k in range(cap):
        o = p + 80 * k
        if u32(b, o) != 1: continue
        regs.append({"k": k, "id": u32(b, o + 4) & 0x3ffff, "tick": f32(b, o + 16), "tick2": f32(b, o + 20),
                     "estado": u32(b, o + 28), "bytes": bytes(b[o:o + 80])})
    vacio = next(bytes(b[p + 80 * k:p + 80 * k + 80]) for k in range(cap) if u32(b, p + 80 * k) != 1)
    return {"lista": p, "cap": cap, "tabla": arr, "n": n, "entradas": ent, "regs": regs, "vacio": vacio, "generica": gen}


# id de registro = 2<<26 | banco<<18 | entrada. Cada imagen de dificultad lleva su PROPIO banco de scripts: Fácil 125
# (0x09f4xxxx), Medio 126 (0x09f8), Difícil 127 (0x09fc), Experto 128 (0x0a00); el juego no lo cambia al cargar. Un
# registro con el banco de otra dificultad no ejecuta su script (así fallaba al principio: se copiaba el de Fácil a las 4).
def id_cargado(banco, entrada):
    return (2 << 26) | (banco << 18) | entrada


def _registro(plantilla, ident, tick):
    r = bytearray(plantilla)
    struct.pack_into("<I", r, 4, ident)
    struct.pack_into("<ff", r, 16, float(tick), float(tick))
    struct.pack_into("<I", r, 28, 5)
    return bytes(r)


def bloques(b):
    """El BEATMATCH son 4 imágenes de memoria completas, UNA POR DIFICULTAD (Fácil..Experto), y el juego carga la de la
    dificultad elegida (descubierto el 2026-11-27: parcheando solo la 1.ª, en Experto no salía nada). Cada una empieza
    donde se repite la cabecera {lista, capacidad} de 0x4ab0. -> [(inicio, fin)]"""
    cab = bytes(b[CAB_LISTA:CAB_LISTA + 8])
    ini = []; o = b.find(cab)
    while o >= 0:
        if o >= CAB_LISTA and (o - CAB_LISTA) % 0x800 == 0: ini.append(o - CAB_LISTA)
        o = b.find(cab, o + 1)
    if not ini or ini[0] != 0: raise ValueError("no encuentro las imágenes de dificultad del BEATMATCH")
    # las imágenes empiezan cada «paso» pero miden paso + 0x4800: la cola de una (lista genérica, tabla de scripts) cae
    # en los primeros 0x4800 B de la siguiente, que el juego no usa; el archivo lleva esos 0x4800 B de más al final.
    # Comprobado con un volcado de RAM en Experto (imagen cargada = archivo[0x484800 : +0x186000] en la plantilla).
    paso = ini[1] - ini[0] if len(ini) > 1 else len(b)
    extra = len(b) - ini[-1] - paso
    return [(s, min(len(b), s + paso + max(0, extra))) for s in ini]


def escribir(path, efectos, tipos=None, apagado=None):
    """Parchea en el sitio el BEATMATCH de la custom (sus 4 dificultades). efectos: [{t0, t1, tipo}] en ticks de 480.
    -> resumen (dict). Sin efectos, igualmente quita los de la plantilla (adiós a los efectos «por casualidad»)."""
    if not ACTIVO and tipos is None:
        return {"quitados_plantilla": 0, "eventos": 0, "valores": [], "huecos": 0, "desactivado": True}
    tipos = tipos or TIPOS; apagado = APAGADO if apagado is None else apagado
    b = bytearray(open(path, "rb").read())
    res = None
    for dif, (s, e) in enumerate(bloques(b)):                 # bloques en orden Fácil, Medio, Difícil, Experto
        blk = bytearray(b[s:e])
        r = _escribir_bloque(blk, efectos, tipos, apagado, dif)
        b[s:e] = blk
        res = res or r
    res["bloques"] = len(bloques(b))
    open(path, "wb").write(b)
    return res


def _escribir_bloque(b, efectos, tipos, apagado, dificultad):
    A = analizar(b)
    banco = (u32(b, A["lista"] + 4) >> 18) & 0xff                # el de esta imagen (125 + dificultad)
    gen_ids = {u32(b, A["generica"] + 80 * k + 4) & 0xffff for k in range(45)}
    con_num = {i for i in range(A["n"]) if _minicomando(b, A["entradas"][i])[0]}
    normales = [r for r in A["regs"] if r["estado"] == 5]
    especiales = [r for r in A["regs"] if r["estado"] != 5]         # los 3 del final de Constant Motion: tal cual
    quedan = [r for r in normales if r["id"] not in con_num]
    quitados = len(normales) - len(quedan)
    usados = {r["id"] for r in quedan} | {r["id"] for r in especiales} | gen_ids
    libres = [i for i in range(A["n"]) if i not in usados]
    # eventos del proyecto: encender al principio, apagar al final (si dos se pisan, manda el que empieza después)
    ev = []
    for e in sorted(efectos or [], key=lambda e: e["t0"]):
        v = tipos.get(e["tipo"])
        if v is None: continue
        ev.append((int(e["t0"]), v)); ev.append((int(e["t1"]), apagado))
    ev.sort(key=lambda x: (x[0], x[1] != apagado))          # en el mismo tick, el apagado va antes
    limpio = []
    for t, v in ev:                                          # un apagado justo donde empieza otro efecto sobra
        if limpio and limpio[-1][0] == t and limpio[-1][1] == apagado and v != apagado: limpio.pop()
        if limpio and limpio[-1] == (t, v): continue
        limpio.append((t, v))
    valores = sorted({v for _, v in limpio})
    # Script nuevo (12 B) escrito EN EL SITIO de una entrada liberada (todas miden ≥ 12 B). No se usa la zona libre de la
    # lista ni se tocan punteros: con el script al final de la capacidad de la lista el juego no hacía nada (custom en
    # el laboratorio, 2026-11-27); sobrescribir entradas es lo que funcionó con Less Talk More Rokk.
    total = len(quedan) + len(limpio) + len(especiales)
    if total > A["cap"]:
        raise ValueError("no caben los eventos en la lista de la plantilla")
    libres = [i for i in libres if (_minicomando(b, A["entradas"][i])[1] or 0) >= 12]
    if len(valores) > len(libres):
        raise ValueError(f"demasiados tipos de efecto distintos ({len(valores)}); caben {len(libres)}")
    id_de = {}
    for j, v in enumerate(valores):
        i = libres[j]; id_de[v] = i
        struct.pack_into("<3I", b, A["entradas"][i], 0x00310101, 0x00000116 | (v << 16), 0x000000ff)
    zona = A["lista"] + 80 * A["cap"]
    plantilla = quedan[0]["bytes"] if quedan else normales[0]["bytes"]
    nuevos = [(r["tick"], 0, r["bytes"]) for r in quedan] + [(t, 1, _registro(plantilla, id_cargado(banco, id_de[v]), t)) for t, v in limpio]
    nuevos.sort(key=lambda x: (x[0], x[1]))
    filas = [x[2] for x in nuevos] + [r["bytes"] for r in especiales]
    for k in range(A["cap"]):
        o = A["lista"] + 80 * k
        if o + 80 > zona: break
        b[o:o + 80] = filas[k] if k < len(filas) else A["vacio"]
    return {"quitados_plantilla": quitados, "eventos": len(limpio), "valores": valores, "huecos": len(libres)}


if __name__ == "__main__":
    pj = json.load(open(sys.argv[1], encoding="utf-8"))
    print(escribir(sys.argv[2], pj.get("efectos", [])))
