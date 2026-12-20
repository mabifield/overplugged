"""Paquetes de Rock Band 3 de Xbox 360 («rb3con», contenedor STFS «CON »/«LIVE»): extrae songs.dta, el .mid y el .mogg.

Formato STFS (documentación de Free60): cabecera; descriptor de volumen en 0x379 (separación de bloques, nº de bloques y
primer bloque de la tabla de ficheros); bloques de datos de 0x1000 B con TABLAS DE HASHES intercaladas cada 0xAA bloques
(y otra de nivel 1 cada 0x70E4); la tabla de ficheros son entradas de 0x40 B (nombre, banderas, bloques, primer bloque,
carpeta madre, tamaño). Los ficheros de un paquete de canción van en bloques consecutivos (bandera 0x40); si no, se
siguen por la tabla de hashes.

Uso: python rb3con.py <paquete> <carpeta de salida>      (solo lee bytes: no ejecuta nada del paquete)
"""
import os, sys, struct

BLOQUE = 0x1000
POR_TABLA = 0xAA          # bloques de datos por tabla de hashes de nivel 0
POR_TABLA1 = 0x70E4       # ... por tabla de nivel 1


class STFS:
    def __init__(self, path):
        self.b = open(path, "rb").read()
        b = self.b
        if b[:4] not in (b"CON ", b"LIVE", b"PIRS"):
            raise ValueError("no es un paquete de Xbox 360 (CON/LIVE)")
        self.cab = struct.unpack_from(">I", b, 0x340)[0]
        self.primer = ((self.cab + 0xFFF) & ~0xFFF)               # primera tabla de hashes
        sep = b[0x37B]
        self.tablas = 1 if (sep & 1) else 2                     # tablas de 1 bloque («hembra») o 2 («macho»)
        self.ft_n = struct.unpack_from("<H", b, 0x37C)[0]
        self.ft_ini = b[0x37E] | (b[0x37F] << 8) | (b[0x380] << 16)
        self.total = struct.unpack_from(">I", b, 0x395)[0]

    def offset(self, blq):
        """bloque lógico -> desplazamiento en el fichero. Tras la cabecera va la 1.ª tabla de hashes de nivel 0; luego
        grupos de 0xAA bloques de datos, cada uno precedido de su tabla, y la tabla de nivel 1 tras el primer grupo
        (comprobado con un paquete real: bloque 0 = tabla de ficheros en primer + 0x1000)."""
        t = self.tablas
        adj = 0
        if blq >= POR_TABLA: adj += (blq // POR_TABLA + 1) * t
        if blq >= POR_TABLA1: adj += (blq // POR_TABLA1 + 1) * t
        return self.primer + (t + blq + adj) * BLOQUE

    def _hash(self, blq):
        """siguiente bloque de un fichero, según la entrada del bloque en su tabla de hashes de nivel 0."""
        g = blq // POR_TABLA
        tabla = self.primer if g == 0 else self.offset(g * POR_TABLA) - self.tablas * BLOQUE
        o = tabla + (blq % POR_TABLA) * 0x18
        return int.from_bytes(self.b[o + 0x15:o + 0x18], "big")

    def ficheros(self):
        out, blq = [], self.ft_ini
        for _ in range(self.ft_n):
            o = self.offset(blq)
            for i in range(BLOQUE // 0x40):
                e = self.b[o + i * 0x40:o + i * 0x40 + 0x40]
                if not e[0]: continue
                fl = e[0x28]
                nombre = e[:fl & 0x3F].decode("latin-1")
                out.append({"nombre": nombre, "carpeta": fl & 0x80 != 0, "seguidos": fl & 0x40 != 0,
                            "bloques": int.from_bytes(e[0x29:0x2C], "little"),
                            "inicio": int.from_bytes(e[0x2F:0x32], "little"),
                            "madre": struct.unpack_from(">h", e, 0x32)[0],
                            "tam": struct.unpack_from(">I", e, 0x34)[0], "indice": len(out)})
            blq = blq + 1
        for f in out:                                            # ruta completa
            p, m, vistos = f["nombre"], f["madre"], 0
            while m >= 0 and m < len(out) and vistos < 32:
                p = out[m]["nombre"] + "/" + p; m = out[m]["madre"]; vistos += 1
            f["ruta"] = p
        return out

    def leer(self, f):
        datos, blq, quedan = bytearray(), f["inicio"], f["tam"]
        for k in range(f["bloques"]):
            o = self.offset(blq)
            datos += self.b[o:o + min(BLOQUE, quedan)]
            quedan -= BLOQUE
            if quedan <= 0: break
            blq = blq + 1 if f["seguidos"] else self._hash(blq)
        return bytes(datos[:f["tam"]])


def extraer(path, salida):
    """-> {"dta": ruta, "mid": ruta, "mogg": ruta, "ficheros": [...]}"""
    s = STFS(path)
    fs = s.ficheros()
    os.makedirs(salida, exist_ok=True)
    res = {"ficheros": [f["ruta"] for f in fs if not f["carpeta"]]}
    for f in fs:
        if f["carpeta"]: continue
        ext = os.path.splitext(f["nombre"])[1].lower()
        clave = {".dta": "dta", ".mid": "mid", ".mogg": "mogg"}.get(ext)
        if not clave or clave in res: continue
        dst = os.path.join(salida, os.path.basename(f["nombre"]))
        open(dst, "wb").write(s.leer(f))
        res[clave] = dst
    return res


if __name__ == "__main__" and False:
    r = extraer(sys.argv[1], sys.argv[2])
    for k, v in r.items(): print(k, v)


# ------------------------------------------------------------------------------------------ songs.dta
def leer_dta(texto):
    """Lector mínimo de DTA (Milo): listas entre paréntesis, «cadenas», 'símbolos', números y palabras. -> lista."""
    import re
    toks = re.findall(r'"[^"]*"|\'[^\']*\'|[()]|[^\s()]+', re.sub(r";[^\n]*", "", texto))
    pila = [[]]
    for t in toks:
        if t == "(": pila.append([])
        elif t == ")":
            if len(pila) > 1: x = pila.pop(); pila[-1].append(x)
        else:
            if t[0] in "\"'": v = t[1:-1]
            else:
                try: v = float(t) if "." in t else int(t)
                except ValueError: v = t
            pila[-1].append(v)
    return pila[0]


def buscar(nodo, clave):
    """primera lista (a cualquier profundidad) que empieza por «clave» -> sus valores (sin la clave)."""
    if isinstance(nodo, list):
        if nodo and nodo[0] == clave: return nodo[1:]
        for x in nodo:
            r = buscar(x, clave)
            if r is not None: return r
    return None


# rangos de Rock Band 3 -> categoría 0..6 (umbrales de las herramientas de C3 / Magma)
UMBRALES = {"drum": [124, 151, 178, 242, 345, 448], "guitar": [139, 176, 221, 267, 333, 409],
            "bass": [135, 181, 228, 293, 364, 436], "vocals": [132, 175, 218, 279, 353, 427],
            "band": [163, 215, 243, 267, 292, 345], "keys": [153, 211, 269, 327, 385, 443]}


def categoria(inst, rango):
    if not rango: return None
    return sum(1 for u in UMBRALES[inst] if rango >= u)


def a_carpeta(paquete, dst, teclado_como_guitarra=None, aviso=print):
    """Paquete rb3con -> carpeta de canción normal (notes.mid + pistas .wav + song.ini) para el importador.
    teclado_como_guitarra: True/False, o None = usar el teclado si la canción no trae guitarra. -> dict con un resumen."""
    import io, numpy as np, soundfile as sf
    import mido
    tmp = os.path.join(dst, "_paquete")
    r = extraer(paquete, tmp)
    if "mid" not in r or "mogg" not in r or "dta" not in r:
        raise ValueError(f"el paquete no trae .mid, .mogg y songs.dta (trae: {', '.join(r['ficheros'])})")
    dta = leer_dta(open(r["dta"], "rb").read().decode("latin-1"))
    info = {k: (buscar(dta, k) or [None])[0] for k in ("name", "artist", "album_name", "year_released", "genre", "song_length")}
    prev = buscar(dta, "preview") or [None]
    rank = {x[0]: x[1] for x in (buscar(dta, "rank") or []) if isinstance(x, list) and len(x) == 2}
    pistas = {x[0]: (x[1] if isinstance(x[1], list) else [x[1]]) for x in (buscar(dta, "tracks") or [[]])[0]
              if isinstance(x, list) and len(x) == 2} if buscar(dta, "tracks") else {}
    pans = buscar(dta, "pans"); vols = buscar(dta, "vols")
    pans = pans[0] if pans and isinstance(pans[0], list) else (pans or [])
    vols = vols[0] if vols and isinstance(vols[0], list) else (vols or [])
    # audio: .mogg = cabecera + ogg vorbis multicanal (0x0A = sin cifrar; los de las canciones oficiales van cifrados)
    mg = open(r["mogg"], "rb").read()
    ver, ini = struct.unpack_from("<II", mg, 0)
    if ver != 0x0A:
        raise ValueError(f"el audio (.mogg) está cifrado (versión {ver:#x}): no se puede usar. Pasa "
                         f"con las oficiales de Harmonix y con algunas de la comunidad. Si encuentras la misma canción "
                         f"en versión Clone Hero / Phase Shift (carpeta con notes.mid y .ogg), importa esa")
    x, sr = sf.read(io.BytesIO(mg[ini:]), dtype="float32", always_2d=True)
    n = x.shape[1]
    gan = [10 ** (float(vols[c]) / 20) if c < len(vols) else 1.0 for c in range(n)]
    def estereo(chs):
        out = np.zeros((x.shape[0], 2), np.float32)
        for c in chs:
            p = float(pans[c]) if c < len(pans) else 0.0
            out[:, 0] += x[:, c] * gan[c] * min(1.0, 1 - p); out[:, 1] += x[:, c] * gan[c] * min(1.0, 1 + p)
        return out
    usados = set(c for v in pistas.values() for c in v)
    nombres = {"drum": "drums", "bass": "bass", "guitar": "guitar", "vocals": "vocals", "keys": "keys"}
    # partitura
    mid = mido.MidiFile(r["mid"], clip=True)
    con_notas = {t.name for t in mid.tracks if any(m.type == "note_on" and m.velocity > 0 for m in t)}
    hay_guitarra = "PART GUITAR" in con_notas
    usar_teclado = (not hay_guitarra and "PART KEYS" in con_notas) if teclado_como_guitarra is None else \
                   (teclado_como_guitarra and "PART KEYS" in con_notas)
    if usar_teclado:
        for t in mid.tracks:
            if t.name == "PART GUITAR": t.name = "PART GUITAR (original)"
        for t in mid.tracks:
            if t.name == "PART KEYS":
                t.name = "PART GUITAR"
                for m in t:
                    if m.type == "track_name": m.name = "PART GUITAR"
        nombres["keys"] = "guitar"; nombres["guitar"] = "guitar_original"
    os.makedirs(dst, exist_ok=True)
    mid.save(os.path.join(dst, "notes.mid"))
    # Muchas customs NO son multipista (en el .dta: «Multitrack=0»): los canales de los instrumentos van en silencio y
    # todo suena en el fondo. Las pistas en silencio no se escriben: el importador separa la mezcla él solo.
    escritas, silencio, resto = [], [], [c for c in range(n) if c not in usados]
    for inst, chs in pistas.items():
        nom = nombres.get(inst)
        if not nom or not chs: continue
        a = estereo(chs)
        if float(np.abs(a).max()) < 1e-3: silencio.append(nom); resto += []; continue
        sf.write(os.path.join(dst, nom + ".wav"), a, sr, subtype="PCM_16"); escritas.append(nom)
    if resto:
        sf.write(os.path.join(dst, "song.wav"), estereo(resto), sr, subtype="PCM_16"); escritas.append("song")
    if usar_teclado:      # el importador: si separa la mezcla, la «guitarra» sale de la pista de PIANO del separador
        open(os.path.join(dst, "teclado_como_guitarra.txt"), "w", encoding="utf-8").write(
            "La partitura de guitarra es la de teclado (PART KEYS) del paquete de Rock Band 3.")
    # song.ini
    cat = lambda k, r_: categoria(k, rank.get(r_ or k))
    dif = {"diff_drums": cat("drum", "drum"), "diff_bass": cat("bass", "bass"), "diff_vocals": cat("vocals", "vocals"),
           "diff_guitar": cat("keys", "keys") if usar_teclado else cat("guitar", "guitar"), "diff_band": cat("band", "band")}
    lineas = ["[song]", f"name = {info['name'] or os.path.basename(paquete)}", f"artist = {info['artist'] or ''}",
              f"album = {info['album_name'] or ''}", f"year = {info['year_released'] or ''}",
              f"genre = {str(info['genre'] or '').capitalize()}", f"song_length = {info['song_length'] or ''}",
              f"preview_start_time = {prev[0] if prev and prev[0] is not None else -1}", "delay = 0"]
    lineas += [f"{k} = {v}" for k, v in dif.items() if v is not None]
    open(os.path.join(dst, "song.ini"), "w", encoding="utf-8").write("\n".join(lineas) + "\n")
    open(os.path.join(dst, "_desde_rb3con.txt"), "w", encoding="utf-8").write(os.path.abspath(paquete))
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    return {"titulo": info["name"], "artista": info["artist"], "pistas_audio": escritas, "en_silencio": silencio, "canales": n,
            "teclado_como_guitarra": usar_teclado, "partes": sorted(con_notas), "categorias": dif}


def titulo_artista(path):
    """(título, artista) leyendo solo el songs.dta del paquete (para listarlo en el editor)."""
    try:
        s = STFS(path)
        f = next(x for x in s.ficheros() if x["nombre"].lower().endswith(".dta"))
        dta = leer_dta(s.leer(f).decode("latin-1"))
        return (buscar(dta, "name") or [None])[0], (buscar(dta, "artist") or [None])[0]
    except Exception:
        return None, None


def carpeta_convertida(paquete, canciones):
    """dónde deja el importador la carpeta convertida de un paquete (la misma regla que en importar.py)."""
    import re
    return os.path.join(canciones, "_convertidas", re.sub(r"[^\w\-]+", "_", os.path.basename(paquete))[:60])


def es_paquete(path):
    try:
        with open(path, "rb") as f: return f.read(4) in (b"CON ", b"LIVE")
    except OSError:
        return False


if __name__ == "__main__":
    import json
    print(json.dumps(a_carpeta(sys.argv[1], sys.argv[2]), ensure_ascii=False, indent=1))
