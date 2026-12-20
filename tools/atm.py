"""Formato .ATM de Rock Band Unplugged (audio multipista cifrado).

Reimplementación propia, basada en la lectura de ATMTool (maodus) y en nuestro RE del EBOOT EUR:
  cabecera 0x38 bytes (14 palabras LE):
    0x00 key4  0x04 num_tracks  0x08 key2  0x0C chunk_size (400)  0x10 key1
    0x14 track_bytes[5]  0x28 w10  0x2C w11  0x30 w12  0x34 key3
  datos: las pistas intercaladas en trozos de chunk_size (pista0, pista1, ... pista4, pista0, ...).
  Cada pista es un .at3 (RIFF ATRAC3) cifrado con HC-128; antes de cifrar, las palabras 0 y 1
  se XOR-ean con la suma de bytes de todas las pistas.
  Orden de pistas: 0 batería, 1 bajo, 2 guitarra, 3 voz, 4 "fill" (efectos/resto).

Uso:
  atm.py info   X.ATM
  atm.py decode X.ATM carpeta_salida      -> drums.at3 bass.at3 guitar.at3 vocals.at3 fill.at3
  atm.py encode carpeta_entrada X.ATM [--like ORIGINAL.ATM]
  atm.py roundtrip X.ATM                  -> descifra y vuelve a cifrar con la misma cabecera; compara bytes
"""
import struct, sys, os

TRACKS = ["drums", "bass", "guitar", "vocals", "fill"]
M32 = 0xFFFFFFFF


def _rotr(x, n): return ((x >> n) | (x << (32 - n))) & M32
def _rotl(x, n): return ((x << n) | (x >> (32 - n))) & M32


class HC128:
    """HC-128 (Hongjun Wu). Implementación directa paso a paso."""

    # Implementación "de libro" (más clara que la desenrollada):
    def _g1(self, x, y, z): return ((_rotr(x, 10) ^ _rotr(z, 23)) + _rotr(y, 8)) & M32
    def _g2(self, x, y, z): return ((_rotl(x, 10) ^ _rotl(z, 23)) + _rotl(y, 8)) & M32
    def _h1(self, x): return (self.Q[x & 0xFF] + self.Q[256 + ((x >> 16) & 0xFF)]) & M32
    def _h2(self, x): return (self.P[x & 0xFF] + self.P[256 + ((x >> 16) & 0xFF)]) & M32

    def word(self):
        P, Q = self.P, self.Q
        i = self.i; j = i & 511
        if i < 512:
            P[j] = (P[j] + self._g1(P[(j - 3) & 511], P[(j - 10) & 511], P[(j - 511) & 511])) & M32
            s = self._h1(P[(j - 12) & 511]) ^ P[j]
        else:
            Q[j] = (Q[j] + self._g2(Q[(j - 3) & 511], Q[(j - 10) & 511], Q[(j - 511) & 511])) & M32
            s = self._h2(Q[(j - 12) & 511]) ^ Q[j]
        self.i = (i + 1) & 1023
        return s

    def crypt(self, data: bytes) -> bytes:
        n = len(data)
        nw = (n + 3) // 4
        ks = struct.pack("<%dI" % nw, *[self.word() for _ in range(nw)])
        # la versión de ATMTool genera bloques de 64 B; el resto del último bloque se descarta,
        # que es equivalente byte a byte a este flujo continuo.
        return bytes(a ^ b for a, b in zip(data, ks))


def _init_fix(self, key16, iv16):
    """Inicialización estándar de HC-128 (sustituye al __init__ de arriba)."""
    K = list(struct.unpack("<4I", key16)); V = list(struct.unpack("<4I", iv16))
    f1 = lambda x: _rotr(x, 7) ^ _rotr(x, 18) ^ (x >> 3)
    f2 = lambda x: _rotr(x, 17) ^ _rotr(x, 19) ^ (x >> 10)
    W = [0] * 1280
    for i in range(8): W[i] = K[i % 4]
    for i in range(8, 16): W[i] = V[i % 4]
    for i in range(16, 1280):
        W[i] = (f2(W[i - 2]) + W[i - 7] + f1(W[i - 15]) + W[i - 16] + i) & M32
    self.P = W[256:768]; self.Q = W[768:1280]; self.i = 0
    # 1024 pasos sin salida: P[j] = (P[j] + g1(...)) ^ h1(P[j-12])
    for i in range(1024):
        j = i & 511
        if i < 512:
            P = self.P
            P[j] = ((P[j] + self._g1(P[(j - 3) & 511], P[(j - 10) & 511], P[(j - 511) & 511])) & M32) ^ self._h1(P[(j - 12) & 511])
        else:
            Q = self.Q
            Q[j] = ((Q[j] + self._g2(Q[(j - 3) & 511], Q[(j - 10) & 511], Q[(j - 511) & 511])) & M32) ^ self._h2(Q[(j - 12) & 511])
    self.i = 0


HC128.__init__ = _init_fix


# ---------------------------------------------------------------- cabecera
def parse_header(b: bytes):
    w = list(struct.unpack_from("<14I", b, 0))
    return {"key4": w[0], "num": w[1], "key2": w[2], "chunk": w[3], "key1": w[4],
            "sizes": w[5:10], "w10": w[10], "w11": w[11], "w12": w[12], "key3": w[13], "raw": b[:0x38]}


def build_header(h):
    return struct.pack("<14I", h["key4"], h["num"], h["key2"], h["chunk"], h["key1"], *h["sizes"],
                       h["w10"], h["w11"], h["w12"], h["key3"])


def secret_key(h):
    return struct.pack("<4I", h["key1"] ^ 0x5156B456, h["key2"] ^ 0x28CBD70B,
                       h["key3"] ^ 0x4B5AEFFC, h["key4"] ^ 0x6165E84B)


def init_vector(hraw: bytes, num: int, track: int):
    unk = ((8 - num) * 4) // num + 1
    iv = bytearray(16)
    for i in range(16):
        b = hraw[((track * unk + i % unk) - track) + num * 4 + 0x14]
        last = iv[i - 1] if i else 0
        iv[i] = (b ^ (last + (~b) + i + track)) & 0xFF   # precedencia C: '+' antes que '^'
    return bytes(iv)


# ---------------------------------------------------------------- (des)intercalado
def deinterleave(data: bytes, h):
    """Filas de 'chunk' bytes por pista (pistas cortas rellenas con ceros hasta la más larga);
    la última fila mide max_len % chunk por pista."""
    num, ch, sizes = h["num"], h["chunk"], h["sizes"][:h["num"]]
    mx = max(sizes)
    out = [bytearray() for _ in range(num)]
    pos = 0x38; done = 0
    while done < mx:
        row = min(ch, mx - done)
        for t in range(num):
            out[t] += data[pos:pos + row]; pos += row
        done += row
    return [bytes(o[:sizes[t]]) for t, o in enumerate(out)], pos


def interleave(encs, h):
    num, ch = h["num"], h["chunk"]
    mx = max(len(e) for e in encs)
    padded = [e + bytes(mx - len(e)) for e in encs]
    parts = [build_header(h)]; done = 0
    while done < mx:
        row = min(ch, mx - done)
        for t in range(num):
            parts.append(padded[t][done:done + row])
        done += row
    return b"".join(parts)


def track_plain(enc: bytes, h, t):
    total = sum(h["sizes"][:h["num"]])
    p = bytearray(HC128(secret_key(h), init_vector(h["raw"], h["num"], t)).crypt(enc))
    a, b = struct.unpack_from("<2I", p, 0)
    struct.pack_into("<2I", p, 0, a ^ total, b ^ total)
    return bytes(p)


def track_cipher(plain: bytes, h, t):
    total = sum(h["sizes"][:h["num"]])
    p = bytearray(plain)
    a, b = struct.unpack_from("<2I", p, 0)
    struct.pack_into("<2I", p, 0, a ^ total, b ^ total)
    return HC128(secret_key(h), init_vector(h["raw"], h["num"], t)).crypt(bytes(p))


def at3_info(b):
    """Comprueba que es un RIFF ATRAC3 como los del juego (mono, 44,1 kHz, bloques de 192 B)."""
    if b[:4] != b"RIFF" or b[8:12] != b"WAVE":
        raise ValueError("no es RIFF/WAVE")
    o = 12; info = {}
    while o + 8 <= len(b):
        cid, sz = b[o:o + 4], struct.unpack_from("<I", b, o + 4)[0]
        if cid == b"fmt ":
            tag, ch, sr, br, align = struct.unpack_from("<HHIIH", b, o + 8)
            info.update(tag=tag, ch=ch, sr=sr, align=align)
        elif cid == b"data":
            info["data"] = sz
            break
        o += 8 + sz + (sz & 1)
    return info


def riff_chunks(b):
    o = 12; out = {}
    while o + 8 <= len(b):
        cid, sz = b[o:o + 4], struct.unpack_from("<I", b, o + 4)[0]
        out[cid] = (o + 8, sz)
        if cid == b"data":
            break
        o += 8 + sz + (sz & 1)
    return out


END_MARGIN = 2 * 44100   # el lector de audio no entrega el último ~1 s del archivo: declarar el fin 2 s antes


def at3_to_mono(stereo_at3: bytes, official_header_at3: bytes, end_margin=END_MARGIN) -> bytes:
    """atracdenc (entrada mono, modo LP2 132 kbps, tramas de 384 B) duplica el canal en las dos mitades de cada
    trama ("No mono mode for atrac3, just make duplicate"). Nos quedamos con la 1.ª mitad (192 B) = una trama
    mono como las del juego, y ponemos la cabecera fmt/fact de una pista OFICIAL con los tamaños corregidos."""
    ch = riff_chunks(stereo_at3)
    fo, fs = ch[b"fmt "]
    tag, nch, sr, br, align = struct.unpack_from("<HHIIH", stereo_at3, fo)
    if (tag, sr, align) != (0x270, 44100, 384):
        raise ValueError(f"se esperaba ATRAC3 44100 con bloques de 384 B (LP2); hay tag={tag:#x} sr={sr} bloque={align}")
    do, ds = ch[b"data"]
    data = stereo_at3[do:do + ds]
    n = len(data) // 384
    frames = []
    for i in range(n):
        a = data[i * 384:i * 384 + 192]
        if data[i * 384 + 192:i * 384 + 384] != a:
            raise ValueError(f"trama {i}: las dos mitades no son iguales (¿entrada no mono o modo estéreo conjunto?)")
        frames.append(a)
    mono = b"".join(frames)
    # cabecera oficial: RIFF/WAVE + fmt (mono, 192) + fact; se corrigen tamaños y nº de muestras
    oc = riff_chunks(official_header_at3)
    hdr_end = oc[b"data"][0] - 8
    hdr = bytearray(official_header_at3[:hdr_end])
    if b"fact" in oc:
        fo2, fs2 = oc[b"fact"]
        # misma relación que la pista oficial: muestras = tramas*1024 - (retardo del códec)
        off_frames = oc[b"data"][1] // 192
        off_samples = struct.unpack_from("<I", official_header_at3, fo2)[0]
        delay = off_frames * 1024 - off_samples
        # el juego da la canción por terminada cuando el decodificador llega al fin del bucle; como el lector no entrega
        # el último ~1 s, ese fin debe quedar dentro de los datos que sí se leen (cae en el silencio final de stems2wav)
        samples = max(0, n * 1024 - delay - end_margin)
        struct.pack_into("<I", hdr, fo2, samples)
        # 'smpl' (bucle): el decodificador da el audio por TERMINADO al llegar al fin del bucle. Si se deja el de la
        # pista de referencia, la canción "acaba" a la duración de aquella (bug visto: Kickstart se cortaba a 191 s).
        # Relación oficial: inicio = retardo, fin = muestras + retardo - 1.
        if b"smpl" in oc:
            so, ss = oc[b"smpl"]
            nloops = struct.unpack_from("<I", hdr, so + 28)[0]
            for k in range(nloops):
                lo = so + 36 + 24 * k
                d2 = struct.unpack_from("<I", hdr, fo2 + 4)[0] if fs2 >= 8 else delay   # retardo declarado en 'fact'
                struct.pack_into("<II", hdr, lo + 8, d2, samples + d2 - 1)
    out = hdr + b"data" + struct.pack("<I", len(mono)) + mono
    struct.pack_into("<I", out, 4, len(out) - 8)
    return bytes(out)


def preview_from_oma(oma: bytes, official_preview: bytes) -> bytes:
    """Vista previa (Z_PREVIEW.AT3): ATRAC3plus estéreo 352,8 kbps (tramas de 2048 B), como las oficiales.
    atracdenc 0.2.3 (Windows) no escribe RIFF para ATRAC3plus pero sí OMA (cabecera EA3 de 0x60 B + tramas).
    Se meten esas tramas bajo la cabecera fmt/fact/smpl de una vista previa oficial (mismos parámetros de códec),
    corrigiendo tamaños, nº de muestras y el bucle (que debe acabar en el final real del audio)."""
    if oma[:3] != b"EA3":
        raise ValueError("no es OMA (EA3)")
    if oma[0x20:0x24] != official_preview[official_preview.index(b"fmt ") + 8 + 0x28:][:4]:
        print("aviso: parámetros de códec distintos a los oficiales:", oma[0x20:0x24].hex())
    frames = oma[0x60:]
    if len(frames) % 2048:
        raise ValueError(f"datos no múltiplo de 2048 ({len(frames)})")
    n = len(frames) // 2048
    oc = riff_chunks(official_preview)
    hdr = bytearray(official_preview[:oc[b"data"][0] - 8])
    fo, fs = oc[b"fact"]
    off_samples, d2 = struct.unpack_from("<II", official_preview, fo)
    diff = (oc[b"data"][1] // 2048) * 2048 - off_samples
    samples = max(0, n * 2048 - diff)
    struct.pack_into("<I", hdr, fo, samples)
    if b"smpl" in oc:
        so, ss = oc[b"smpl"]
        for k in range(struct.unpack_from("<I", hdr, so + 28)[0]):
            struct.pack_into("<II", hdr, so + 36 + 24 * k + 8, d2, samples + d2 - 1)
    out = hdr + b"data" + struct.pack("<I", len(frames)) + frames
    struct.pack_into("<I", out, 4, len(out) - 8)
    return bytes(out)


def build(at3_paths, out_path):
    """5 .at3 (batería, bajo, guitarra, voz, fill) -> .ATM. Todas deben durar lo mismo."""
    datas = [open(p, "rb").read() for p in at3_paths]
    infos = [at3_info(b) for b in datas]
    for p, i in zip(at3_paths, infos):
        if (i.get("tag"), i.get("ch"), i.get("sr"), i.get("align")) != (0x270, 1, 44100, 192):
            raise ValueError(f"{p}: formato {i} (se esperaba ATRAC3 0x270, mono, 44100, bloque 192)")
    if len({len(b) for b in datas}) != 1:
        raise ValueError("las 5 pistas no miden lo mismo: " + str([len(b) for b in datas]))
    h = {"key4": 0xDEADBEEF, "num": 5, "key2": 0xDEADBEEF, "chunk": 400, "key1": 0xDEADBEEF,
         "sizes": [len(b) for b in datas], "w10": 0xDEADBEEF, "w11": 0xDEADBEEF, "w12": 0xDEADBEEF, "key3": 0xDEADBEEF}
    h["raw"] = build_header(h)
    encs = [track_cipher(b, h, t) for t, b in enumerate(datas)]
    out = interleave(encs, h)
    open(out_path, "wb").write(out)
    # verificación de ida y vuelta
    h2 = parse_header(out)
    back, _ = deinterleave(out, h2)
    for t in range(5):
        assert track_plain(back[t], h2, t) == datas[t], f"pista {t} no vuelve igual"
    return len(out)


def main():
    cmd = sys.argv[1]
    if cmd == "at3mono":
        # atm.py at3mono <entrada_lp2.at3> <cabecera_oficial.at3> <salida.at3>
        o = at3_to_mono(open(sys.argv[2], "rb").read(), open(sys.argv[3], "rb").read())
        open(sys.argv[4], "wb").write(o)
        print("mono", sys.argv[4], len(o), "bytes", at3_info(o))
        return
    if cmd == "preview":
        # atm.py preview <entrada.oma> <vista_previa_oficial.AT3> <salida_PREVIEW.AT3>
        o = preview_from_oma(open(sys.argv[2], "rb").read(), open(sys.argv[3], "rb").read())
        open(sys.argv[4], "wb").write(o)
        print("vista previa", sys.argv[4], len(o), "bytes")
        return
    if cmd == "build":
        n = build(sys.argv[2:7], sys.argv[7])
        print("ATM escrito", sys.argv[7], n, "bytes (verificado ida y vuelta)")
        return
    if cmd == "info":
        b = open(sys.argv[2], "rb").read()
        h = parse_header(b)
        print({k: (hex(v) if isinstance(v, int) else v) for k, v in h.items() if k != "raw"})
        print("tamaño fichero", len(b), "datos", len(b) - 0x38, "suma pistas", sum(h["sizes"]),
              "max*num", max(h["sizes"]) * h["num"])
    elif cmd == "decode":
        b = open(sys.argv[2], "rb").read(); outd = sys.argv[3]; os.makedirs(outd, exist_ok=True)
        h = parse_header(b)
        encs, end = deinterleave(b, h)
        print("fin de datos leído", end, "de", len(b))
        for t in range(h["num"]):
            pl = track_plain(encs[t], h, t)
            open(os.path.join(outd, TRACKS[t] + ".at3"), "wb").write(pl)
            print(TRACKS[t], len(pl), pl[:4], pl[8:12])


if __name__ == "__main__":
    main()
