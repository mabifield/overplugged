"""Datos de ENTRENAMIENTO: las canciones oficiales de Rock Band Unplugged (disco + DLC del usuario).

Cada canción oficial trae justo lo que necesita un transcriptor:
  - <N>.ATM: 5 pistas de estudio SEPARADAS (batería, bajo, guitarra, voz, resto), ATRAC3 cifrado (atm.py lo abre).
  - BEATMATCH.STR(.EDAT): imagen de memoria del juego con la partitura OFICIAL de Harmonix: mapa de tempo, compases
    y gemas de los 4 instrumentos en las 4 dificultades.

Formato de la imagen (medido en 3SAND7S, validado en todas):
  - 4 bloques idénticos de 0xe3800 B a partir de 0x4800; basta con el primero.
  - Punteros absolutos (RAM): base = puntero - desplazamiento en el fichero; se saca del vector del mapa de tempo,
    que va en línea: [vtable, ptr, n, cap] + n registros {f32 ms, i32 tick, u32 µs por negra}  (ticks: 480 por negra).
  - Gemas: vector [pista 0..3, umbral HOPO en ticks (0xAA=170 o 0x5A=90), ptr, n, cap], 4 por pista en orden Fácil..Experto. Gema de 20 B:
    {f32 ms, u32 tick, u16 durMs, u16 durMs+94, u16 durTicks, u8 carriles, u8 byteF, u32 banderas}
    (el mismo registro que nuestro .rbu). Pistas: 0 batería, 1 bajo, 2 guitarra, 3 voz (orden del .rbu).
  - Compases: registros {i32 nº compás, i32 num, i32 den, i32 tick}.

Salida: CUSTOMS/datos/oficiales/<CANCION>/partitura.json y rasgos.npz (espectrograma mel de cada pista y de la mezcla).

Uso:  venv-ai\\Scripts\\python.exe oficiales.py listar
      venv-ai\\Scripts\\python.exe oficiales.py partitura <CANCION>         (solo lee y resume la partitura)
      venv-ai\\Scripts\\python.exe oficiales.py extraer [CANCION ...]       (todas si no se dan nombres)
"""
import os, sys, json, struct, subprocess, tempfile, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CUSTOMS = os.path.dirname(HERE)
RBM = os.path.dirname(CUSTOMS)
DISCO = os.path.join(RBM, "work", "iso", "PSP_GAME", "USRDIR", "MUSIC")
DLC = os.path.join(RBM, "ULES01243", "MUSIC")
SALIDA = os.path.join(CUSTOMS, "datos", "oficiales")
FFMPEG = shutil.which("ffmpeg") or r"C:\ffmpeg\bin\ffmpeg.exe"
INSTR = ["drums", "bass", "guitar", "vocals"]
PISTAS_ATM = ["drums", "bass", "guitar", "vocals", "fill"]
BLOQUE0, BLOQUE = 0x4800, 0xe3800

# rasgos de audio: 24 kHz, 100 cuadros/s, 96 bandas mel hasta 12 kHz (log)
SR, HOP, NFFT, NMEL, FMAX = 24000, 240, 2048, 96, 12000
NFFT_T, NTONO = 4096, 72        # + espectro por semitonos (bajo, guitarra, voz)


def canciones():
    out = {}
    for base, chart in ((DISCO, "BEATMATCH.STR"), (DLC, "BEATMATCH.STR.EDAT")):
        if not os.path.isdir(base): continue
        for n in sorted(os.listdir(base)):
            d = os.path.join(base, n)
            if n.startswith("Z") or (base == DISCO and len(n) == 3 and n[0] == "T" and n[1:].isdigit()):
                continue                       # customs (ZALMOSTEASY = copia de AFTERLIFE) y tutoriales
            atm, ch = os.path.join(d, n + ".ATM"), os.path.join(d, chart)
            if os.path.exists(atm) and os.path.exists(ch):
                out[n] = {"atm": atm, "chart": ch, "origen": "disco" if base == DISCO else "dlc"}
    return out


# ------------------------------------------------------------------------------------------ partitura
def leer_partitura(path):
    b = open(path, "rb").read()
    blk = b
    n4 = len(blk) // 4 * 4
    u = np.frombuffer(blk[:n4], "<u4"); f = np.frombuffer(blk[:n4], "<f4")

    # 1. mapa de tempo (en línea tras su cabecera) -> base de los punteros
    tempo, base = None, None
    cand = np.where((u[4:-6] == 0) & (u[5:-5] == 0) & (u[6:-4] >= 150000) & (u[6:-4] <= 3000000)
                    & (u[2:-8] == u[3:-7]) & (u[2:-8] >= 1) & (u[2:-8] < 5000))[0] + 4
    for i in cand:
        n = int(u[i - 2]); recs = []
        for k in range(n):
            ms, t, us = struct.unpack_from("<fiI", blk, (i + 3 * k) * 4)
            if not (0 <= ms < 2e6 and 0 <= t < 1e8 and 1e5 <= us <= 4e6) or (recs and t <= recs[-1][1]): break
            recs.append([float(ms), int(t), int(us)])
        if len(recs) == n and (tempo is None or n > len(tempo)):
            tempo, base = recs, int(u[i - 3]) - i * 4
    if tempo is None:
        raise ValueError("no encuentro el mapa de tempo")

    # 2. gemas: vectores [pista, 0xAA, ptr, n, cap]
    vec = np.where((u[:-4] <= 3) & (u[1:-3] >= 1) & (u[1:-3] <= 1000) & (u[2:-2] >= 0x08800000) & (u[2:-2] < 0x0c000000)
                   & (u[3:-1] == u[4:]) & (u[3:-1] < 20000))[0]
    por_pista = {t: [] for t in range(4)}
    for i in vec:
        t, ptr, n = int(u[i]), int(u[i + 2]), int(u[i + 3])
        off = ptr - base
        if n == 0:
            por_pista[t].append((i, [], int(u[i + 1]))); continue
        if not (0 <= off and off + 20 * n <= len(blk)): continue
        g = []
        for k in range(n):
            ms, tick, dms, dms94, dt, ln, fb, fl = struct.unpack_from("<fIHHHBBI", blk, off + 20 * k)
            g.append([round(float(ms), 3), int(tick), int(dms), int(dt), int(ln), int(fb), int(fl)])
        ok = all(0 <= x[0] < 2e6 and 0 <= x[4] <= 15 for x in g) and all(a[1] <= b_[1] for a, b_ in zip(g, g[1:]))
        if ok: por_pista[t].append((i, g, int(u[i + 1])))
    gemas, hopo = {}, {}
    for t in range(4):
        # las 4 dificultades: 4 vectores seguidos de la misma pista, mismo umbral y a la misma distancia uno de otro
        # (0x130 B en batería, 0xE0 en el resto); el bloque 0 es el primero (los demás son copias)
        L = sorted(por_pista[t], key=lambda x: x[0])
        v = []
        for k in range(len(L) - 3):
            q = L[k:k + 4]; d = {q[j + 1][0] - q[j][0] for j in range(3)}
            if len(d) == 1 and d.pop() * 4 <= 0x200 and len({x[2] for x in q}) == 1 and all(len(x[1]) for x in q):
                v = q; break
        if len(v) != 4:
            raise ValueError(f"pista {t}: no encuentro las 4 dificultades")
        gemas[INSTR[t]] = [g for _, g, _ in v]
        hopo[INSTR[t]] = v[0][2]

    # 3. compases {nº, num, den, tick} (nº 0 en tick 0)
    compases = None
    cand = np.where((u[:-4] == 0) & (u[1:-3] >= 1) & (u[1:-3] <= 15) & np.isin(u[2:-2], [2, 4, 8, 16]) & (u[3:-1] == 0))[0]
    for i in cand:
        n = int(u[i - 1]) if u[i - 1] == u[i - 2] and 0 < u[i - 1] < 2000 else 0
        if not n: continue
        recs = [list(struct.unpack_from("<4i", blk, (i + 4 * k) * 4)) for k in range(n)]
        if all(a[0] < b_[0] and a[3] < b_[3] for a, b_ in zip(recs, recs[1:])):
            compases = recs; break
    return {"tempo": tempo, "compases": compases or [[0, 4, 4, 0]], "gemas": gemas, "hopo": hopo}


def resumen(p):
    niv = ["Fácil", "Medio", "Difícil", "Experto"]
    s = [f"tempo: {len(p['tempo'])} cambios, {60e6 / p['tempo'][0][2]:.1f} bpm al empezar; compases: {p['compases'][:3]}"]
    for k in INSTR:
        s.append(f"  {k:7s} " + "  ".join(f"{niv[d]} {len(p['gemas'][k][d])}" for d in range(4)))
    return "\n".join(s)


# ------------------------------------------------------------------------------------------ audio
_MEL = None
def mel_fb():
    global _MEL
    if _MEL is None:
        hz2mel = lambda h: 2595 * np.log10(1 + h / 700); mel2hz = lambda m: 700 * (10 ** (m / 2595) - 1)
        pts = mel2hz(np.linspace(hz2mel(30), hz2mel(FMAX), NMEL + 2))
        fr = np.fft.rfftfreq(NFFT, 1 / SR)
        fb = np.zeros((NMEL, len(fr)), np.float32)
        for m in range(NMEL):
            a, c, d = pts[m], pts[m + 1], pts[m + 2]
            fb[m] = np.clip(np.minimum((fr - a) / (c - a), (d - fr) / (d - c)), 0, None)
        _MEL = fb
    return _MEL


def decodificar(path_at3):
    r = subprocess.run([FFMPEG, "-v", "error", "-i", path_at3, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def mel(y):
    """log-mel, 100 cuadros/s; cuadro i centrado en i*10 ms."""
    from scipy.signal import stft
    _, _, Z = stft(y, SR, window="hann", nperseg=NFFT, noverlap=NFFT - HOP, boundary="zeros", padded=True)
    S = mel_fb() @ (np.abs(Z) ** 2)
    return np.log1p(S * 100).astype(np.float16)          # (NMEL, cuadros)


_TONO = None
def tono_fb():
    """banco de semitonos: 72 bandas de E1 (41 Hz) a E7, triangulares sobre un STFT de 4096 (para elegir carril por tono)."""
    global _TONO
    if _TONO is None:
        fr = np.fft.rfftfreq(NFFT_T, 1 / SR)
        c = 41.2034 * 2 ** (np.arange(-1, NTONO + 1) / 12)
        fb = np.zeros((NTONO, len(fr)), np.float32)
        for m in range(NTONO):
            a, cc, d = c[m], c[m + 1], c[m + 2]
            fb[m] = np.clip(np.minimum((fr - a) / (cc - a), (d - fr) / (d - cc)), 0, None)
        fb /= fb.sum(1, keepdims=True) + 1e-9
        _TONO = fb
    return _TONO


def tono(y):
    from scipy.signal import stft
    _, _, Z = stft(y, SR, window="hann", nperseg=NFFT_T, noverlap=NFFT_T - HOP, boundary="zeros", padded=True)
    S = tono_fb() @ (np.abs(Z) ** 2)
    return np.log1p(S * 1000).astype(np.float16)


def extraer(nombre, info, forzar=False):
    import atm
    d = os.path.join(SALIDA, nombre); os.makedirs(d, exist_ok=True)
    pj, rz = os.path.join(d, "partitura.json"), os.path.join(d, "rasgos.npz")
    if not forzar and os.path.exists(pj) and os.path.exists(rz):
        return "ya estaba"
    p = leer_partitura(info["chart"])
    p["cancion"] = nombre; p["origen"] = info["origen"]
    tmp = tempfile.mkdtemp(prefix="rbu_of_")
    try:
        b = open(info["atm"], "rb").read(); h = atm.parse_header(b)
        encs, _ = atm.deinterleave(b, h)
        ys = {}
        for t in range(h["num"]):
            f = os.path.join(tmp, PISTAS_ATM[t] + ".at3")
            open(f, "wb").write(atm.track_plain(encs[t], h, t))
            ys[PISTAS_ATM[t]] = decodificar(f)
        n = max(len(y) for y in ys.values())
        mezcla = np.zeros(n, np.float32)
        for y in ys.values(): mezcla[:len(y)] += y
        R = {k: mel(y) for k, y in ys.items()}
        R["mix"] = mel(mezcla)
        for k in ("bass", "guitar", "vocals"):
            R[k + "_tono"] = tono(ys[k])
        p["audio_s"] = n / SR
        np.savez_compressed(rz, **R)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    json.dump(p, open(pj, "w", encoding="utf-8"), separators=(",", ":"))
    return f"{p['audio_s']:.0f} s"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "listar"
    C = canciones()
    if cmd == "listar":
        for n, i in C.items(): print(f"{n:24s} {i['origen']}")
        print(len(C), "canciones")
    elif cmd == "partitura":
        print(resumen(leer_partitura(C[sys.argv[2]]["chart"])))
    elif cmd == "extraer":
        import time
        nombres = [x for x in sys.argv[2:] if not x.startswith("--")] or list(C)
        for k, n in enumerate(nombres):
            t0 = time.time()
            try:
                r = extraer(n, C[n], "--forzar" in sys.argv)
                print(f"[{k + 1}/{len(nombres)}] {n}: {r} ({time.time() - t0:.0f} s)", flush=True)
            except Exception as e:
                print(f"[{k + 1}/{len(nombres)}] {n}: ERROR {e}", flush=True)
