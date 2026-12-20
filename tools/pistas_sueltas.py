"""IMPORTAR UNA PISTA SUELTA en el editor (2026-12-02): de un .chart, .mid o rb3con a cualquier instrumento del proyecto.

Todo pasa por TIEMPO ABSOLUTO (ms): la otra partitura puede tener otro tempo, otra resolución o empezar en otro instante.
  leer(ruta)                      -> {"titulo", "partes": [{id, nombre, tipo, cuenta[4], ...}]}  (notas en ms)
  desfase(src, wavs)              -> cuánto hay que mover (ms) y cuánto se estira, comparando con el audio del proyecto
  convertir(src, id, inst, pj, …) -> gemas de las 4 dificultades en ticks del proyecto

Prueba: python pistas_sueltas.py <fichero> [<proyecto.json>]
"""
import os, re, sys, bisect, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chart2rbu as C
import rbmid2rbu as M
import bateria as B

NIV = ["Easy", "Medium", "Hard", "Expert"]
CHART = {"Single": ("Guitarra", "trastes"), "DoubleGuitar": ("Guitarra cooperativa", "trastes"),
         "DoubleBass": ("Bajo", "trastes"), "DoubleRhythm": ("Guitarra rítmica", "trastes"),
         "Keyboard": ("Teclado / piano", "trastes"), "Drums": ("Batería", "bateria"),
         "GHLGuitar": ("Guitarra (6 botones, Guitar Hero Live)", "trastes"), "GHLBass": ("Bajo (6 botones, Guitar Hero Live)", "trastes")}
MIDI = {"PART GUITAR": ("Guitarra", "trastes"), "PART GUITAR COOP": ("Guitarra cooperativa", "trastes"),
        "T1 GEMS": ("Guitarra", "trastes"), "PART BASS": ("Bajo", "trastes"), "PART RHYTHM": ("Guitarra rítmica", "trastes"),
        "PART KEYS": ("Teclado / piano", "trastes"), "PART DRUMS": ("Batería", "bateria"), "PART DRUM": ("Batería", "bateria"),
        "PART VOCALS": ("Voz", "voz"), "HARM1": ("Coros 1", "voz"), "HARM2": ("Coros 2", "voz"), "HARM3": ("Coros 3", "voz"),
        "PART GUITAR GHL": ("Guitarra (6 botones, Guitar Hero Live)", "trastes"),
        "PART BASS GHL": ("Bajo (6 botones, Guitar Hero Live)", "trastes")}


# ------------------------------------------------------------------------------------------ lectura
def _parte(id_, nombre, tipo, niveles, estrella=(), solos=()):
    return {"id": id_, "nombre": nombre, "tipo": tipo, "niveles": niveles, "estrella": list(estrella), "solos": list(solos),
            "cuenta": [len(x) for x in niveles]}


def leer_chart(path):
    song, sec = C.parse_chart(path)
    tm = C.TempoMap(sec.get("SyncTrack", []), int(song.get("Resolution", 192)))
    ms = tm.ms
    partes = []
    for clave, (nombre, tipo) in CHART.items():
        niveles, est, sol = [], [], []
        for nv in NIV:
            lines = sec.get(nv + clave, [])
            notes, sp, solos = C.read_notes(lines, clave.startswith("GHL"))
            if tipo == "bateria":
                by_t = {}
                for l in lines:
                    m = re.match(r"(\d+)\s*=\s*N\s+(\d+)", l)
                    if m: by_t.setdefault(int(m.group(1)), set()).add(int(m.group(2)))
                pro = any(p & {66, 67, 68} for p in by_t.values())     # con marcas de plato: lo no marcado es tom
                out = []
                for t in sorted(by_t):
                    p = by_t[t]; pap = set()
                    if p & {0, 32}: pap.add("K")
                    if 1 in p: pap.add("S")
                    for pad, marca in ((2, 66), (3, 67), (4, 68)):
                        if pad in p: pap.add("C" if not pro or marca in p else ("Ty" if pad == 2 else "T"))
                    if 5 in p: pap.add("C")
                    if pap: out.append({"a": ms(t), "b": ms(t), "pap": sorted(pap)})
            else:
                out = [{"a": ms(n["t"]), "b": ms(n["t"] + n["len"]), "frets": sorted(n["frets"])} for n in notes]
            niveles.append(out)
            if sp: est = [(ms(a), ms(b)) for a, b in sp]
            if solos: sol = [(ms(a), ms(b)) for a, b in solos]
        if any(niveles): partes.append(_parte(clave, nombre, tipo, niveles, est, sol))
    return {"titulo": song.get("Name", ""), "partes": partes}


def leer_mid(path):
    import mido
    mid = mido.MidiFile(path, clip=True)
    tm = M.tempo_from_midi(mid); res = mid.ticks_per_beat
    ms = tm.ms
    partes, pk = [], {}
    for tr in mid.tracks:
        nom = next((x.name for x in tr if x.type == "track_name"), "").strip().upper()
        nt = M.notes_of(tr)
        if not nt: continue
        if nom.startswith("PART REAL_KEYS_"):
            pk[nom[-1]] = nt; continue
        if nom not in MIDI: continue
        nombre, tipo = MIDI[nom]
        est = [(ms(a), ms(b)) for a, b in M.ranges(nt, 116)]
        sol = [(ms(a), ms(b)) for a, b in M.ranges(nt, 103)]
        niveles = []
        if tipo == "voz":
            sil = {}                                             # «+» = la sílaba anterior sigue con otro tono: no es nota nueva
            t = 0
            for m in tr:
                t += m.time
                if m.type in ("lyrics", "text") and not m.text.startswith("["): sil[t] = m.text.strip()
            out = []
            for a, b, n in nt:
                if not 36 <= n <= 84: continue
                if out and sil.get(a, "").startswith("+"): out[-1]["b"] = ms(b); continue
                out.append({"a": ms(a), "b": ms(b), "tono": [n]})
            niveles = [[], [], [], out]
            est = [] if not est else est; sol = []
        else:
            toms = {p: M.ranges(nt, 108 + p) for p in (2, 3, 4)}
            ghl = nom.endswith(" GHL")
            for lv in range(4):
                base = (M.GHL_BASES if ghl else M.BASES)[lv]; by_t = {}
                for a, b, n in nt:
                    if base <= n <= base + (6 if ghl else 4):
                        g = by_t.setdefault(a, {"f": set(), "fin": b}); g["fin"] = max(g["fin"], b)
                        g["f"].add(M.GHL_MID[n - base] if ghl else n - base)
                out = []
                for a in sorted(by_t):
                    f, fin = by_t[a]["f"], by_t[a]["fin"]
                    if tipo == "bateria":
                        pap = set()
                        for pad in f:
                            tom = pad >= 2 and any(s <= a < e for s, e in toms[pad])
                            pap.add("K" if pad == 0 else "S" if pad == 1 else ("Ty" if pad == 2 else "T") if tom else "C")
                        out.append({"a": ms(a), "b": ms(a), "pap": sorted(pap)})
                    else:                                        # en Rock Band las notas cortas duran ~1/16
                        out.append({"a": ms(a), "b": ms(fin if fin - a >= res / 3 else a), "frets": sorted(f)})
                niveles.append(out)
        if any(niveles): partes.append(_parte(nom, nombre, tipo, niveles, est, sol))
    if pk:                                                        # teclado PRO: notas de piano de verdad (48..72)
        niveles = []
        for k in "EMHX":
            by_t = {}
            for a, b, n in pk.get(k, []):
                if 48 <= n <= 72:
                    g = by_t.setdefault(a, {"n": set(), "fin": b}); g["n"].add(n); g["fin"] = max(g["fin"], b)
            niveles.append([{"a": ms(a), "b": ms(g["fin"] if g["fin"] - a >= res / 3 else a), "tono": sorted(g["n"])}
                            for a, g in sorted(by_t.items())])
        x = pk.get("X", [])
        if any(niveles):
            partes.append(_parte("REAL_KEYS", "Piano (teclado pro)", "tono", niveles,
                                 [(ms(a), ms(b)) for a, b in M.ranges(x, 116)], [(ms(a), ms(b)) for a, b in M.ranges(x, 115)]))
    return {"titulo": "", "partes": partes}


def leer(path):
    """.chart / .mid / rb3con / carpeta de canción."""
    if os.path.isdir(path):
        for f in ("notes.mid", "notes.chart"):
            if os.path.exists(os.path.join(path, f)): return leer(os.path.join(path, f))
        raise ValueError("esa carpeta no tiene notes.mid ni notes.chart")
    with open(path, "rb") as f: cab = f.read(4)
    if cab in (b"CON ", b"LIVE"):
        import rb3con
        with tempfile.TemporaryDirectory() as tmp:
            r = rb3con.extraer(path, tmp)
            if "mid" not in r: raise ValueError("el paquete no trae partitura (.mid)")
            d = leer_mid(r["mid"])
        d["titulo"] = rb3con.titulo_artista(path)[0] or ""
    elif cab == b"MThd": d = leer_mid(path)
    elif path.lower().endswith(".chart"): d = leer_chart(path)
    else: raise ValueError("no es un .chart, un .mid ni un paquete rb3con")
    if not d["partes"]: raise ValueError("esa partitura no tiene ninguna pista con notas")
    return d


# ------------------------------------------------------------------------------------------ desfase con el audio
PASO = 10      # ms


def _flujo(wavs):
    """suma de los golpes (flujo espectral, 10 ms) de las pistas del proyecto, cada una normalizada."""
    import soundfile as sf
    tot = None
    for w in wavs:
        y, sr = sf.read(w, dtype="float32", always_2d=True); y = y.mean(1)
        if len(y) < sr or float(np.abs(y).max()) < 1e-3: continue
        h = int(sr * PASO / 1000); n = 2048 if sr > 30000 else 1024
        T = max(1, (len(y) - n) // h); win = np.hanning(n).astype(np.float32); prev = None
        fl = np.zeros(T + 1, np.float32)
        for k in range(0, T, 2000):
            idx = np.arange(k, min(T, k + 2000))
            S = np.log1p(50 * np.abs(np.fft.rfft(y[idx[:, None] * h + np.arange(n)] * win, axis=1)[:, :n // 4]))
            S0 = np.vstack([S[:1] if prev is None else prev, S[:-1]])
            fl[idx] = np.maximum(0, S - S0).sum(1); prev = S[-1:]
        # el cuadro k mira de k*h a k*h+n: el golpe se nota cuando entra en la mitad de la ventana
        fl = np.roll(fl, int(round(n / 2 / h))); fl = (fl - fl.mean()) / (fl.std() + 1e-6)
        fl = np.clip(fl, -1, 4)
        if tot is None: tot = fl
        else:
            m = min(len(tot), len(fl)); tot = tot[:m] + fl[:m]
    return tot


def _nota(fl, f):
    f = f[(f >= 0) & (f < len(fl))]
    return float(fl[f].mean()) if len(f) else -9.0


def desfase(src, wavs, rango=15000):
    """Mueve la partitura entera (todas sus pistas) sobre el audio: -> {"ms", "escala", "z", "dispersion", "fiable"}.
    ms_proyecto = ms_partitura * escala + ms"""
    fl = _flujo([w for w in wavs if os.path.exists(w)])
    if fl is None: return {"ms": 0.0, "escala": 1.0, "fiable": False, "z": 0.0, "dispersion": None}
    a = []
    for p in src["partes"]:
        lv = max(range(4), key=lambda k: len(p["niveles"][k]) if p["niveles"][k] else -1)
        a += [x["a"] for x in p["niveles"][3] or p["niveles"][lv]]
    a = np.unique(np.round(np.array(a) / PASO).astype(int))
    if len(a) < 30: return {"ms": 0.0, "escala": 1.0, "fiable": False, "z": 0.0, "dispersion": None}
    # correlación: golpes de la partitura contra golpes del audio
    L = max(len(fl), a.max() + 1) + 2 * rango // PASO; n = 1 << int(np.ceil(np.log2(L)))
    pt = np.zeros(n, np.float32); pt[a] = 1
    cc = np.fft.irfft(np.fft.rfft(fl, n) * np.conj(np.fft.rfft(pt)), n)
    R = rango // PASO; lags = np.arange(-R, R + 1); v = cc[lags]
    k = int(v.argmax()); off = int(lags[k]); z = float((v[k] - v.mean()) / (v.std() + 1e-6))
    # ajuste fino por trozos de 20 s (±150 ms): ¿se va separando poco a poco (otra velocidad)?
    xs, ys = [], []
    for t0 in range(0, int(a.max()) + 1, 2000):
        w = a[(a >= t0) & (a < t0 + 2000)]
        if len(w) < 12: continue
        s = np.array([_nota(fl, w + off + o) for o in range(-15, 16)])
        j = int(s.argmax())
        if s[j] - np.median(s) < 1.5 * s.std(): continue
        xs.append(w.mean()); ys.append(j - 15)
    escala, ms, disp = 1.0, float(off * PASO), None
    if len(xs) >= 4:
        xs, ys = np.array(xs), np.array(ys, float)
        # recta robusta: pendiente mediana entre trozos
        pend = [(ys[j] - ys[i]) / (xs[j] - xs[i]) for i in range(len(xs)) for j in range(i + 1, len(xs)) if xs[j] - xs[i] > 3000]
        m = float(np.median(pend)) if pend else 0.0
        if abs(m) * (xs.max() - xs.min()) < 8: m = 0.0                 # < 80 ms en toda la canción: ruido, no es otra velocidad
        b = float(np.median(ys - m * xs))
        disp = float(np.median(np.abs(ys - (m * xs + b))) * PASO)
        escala, ms = 1.0 + m, (off + b) * PASO
    fuera = None
    if len(xs) >= 4:
        fuera = float(np.mean(np.abs(ys - ((escala - 1) * xs + (ms / PASO - off))) > 4))      # trozos a > 40 ms de la recta
    if abs(ms) <= 25 and escala == 1.0: ms = 0.0                       # misma grabación
    return {"ms": round(ms, 1), "escala": round(escala, 6), "z": round(z, 1), "dispersion": disp, "trozos_fuera": fuera,
            "fiable": bool(disp is not None and disp <= 20 and fuera <= .35)}


# ------------------------------------------------------------------------------------------ conversión
IMAN_MS = 14           # si la nota cae a menos de esto de la rejilla (1/16 o 1/24) del proyecto, se pega a ella


def a_tick(tm, ms, pegar=True):
    t = tm.tick_from_ms(max(0.0, ms)) * 480.0 / tm.res
    if pegar:
        for g in (120, 80):
            c = round(t / g) * g
            if abs(C.tm_ms(tm, c) - ms) <= IMAN_MS: return int(c)
    return int(round(t))


def _carriles_tono(notas):
    """notas con altura -> carriles: posición dentro de lo que se toca alrededor (±4 s), así sigue el dibujo de la melodía."""
    med = [float(np.mean(n["tono"])) for n in notas]; t = [n["a"] for n in notas]; out = []
    for i, n in enumerate(notas):
        i0, i1 = bisect.bisect_left(t, t[i] - 4000), bisect.bisect_right(t, t[i] + 4000)
        lo, hi = min(med[i0:i1]), max(med[i0:i1])
        # con poco margen (menos de 4 semitonos) no se exagera: se queda en el centro
        amp = max(hi - lo, 4.0); c = (hi + lo) / 2
        pos = int(min(3, max(0, np.floor(((med[i] - c) / amp + .5) * 4 - 1e-9))))
        if len(n["tono"]) > 1 and n["tono"][-1] - n["tono"][0] >= 3:
            a = min(1, pos); out.append((1 << a) | (1 << max(2, pos)))
        else:
            out.append(1 << pos)
    return out


def _gemas(notas, tipo, lv):
    """-> [(ms inicio, ms fin, carriles)]"""
    if tipo == "bateria":
        return [(n["a"], n["a"], B.carriles(set(n["pap"]))) for n in notas]
    if tipo == "trastes":
        # frets_to_lanes mira la distancia entre notas en ticks (192 por tiempo): ~2,6 ms por tick a 120 bpm
        tmp = [{"t": n["a"] / 2.6, "frets": set(n["frets"])} for n in notas]
        return [(n["a"], n["b"], l) for n, l in zip(notas, C.frets_to_lanes(tmp))]
    if tipo == "voz":
        res, ult = [], -1e9
        ns = []
        for n in notas:                                           # una nota por sílaba; las pegadas (< 120 ms) se funden
            if n["a"] - ult < 120: continue
            ns.append(n); ult = n["a"]
        for n, l in zip(ns, _carriles_tono(ns)):
            res.append((n["a"], n["b"] if n["b"] - n["a"] >= 450 else n["a"], l))
        return res
    return [(n["a"], n["b"], l) for n, l in zip(notas, _carriles_tono(notas))]


def convertir(src, id_, inst, pj, ms=0.0, escala=1.0, reglas=True, mapa=None, pegar=True, fin_ms=None):
    """-> {"niveles": [gemas ×4], "estrella", "solos", "derivadas": [niveles sin partitura propia], "fuera": n}"""
    p = next((x for x in src["partes"] if x["id"] == id_), None)
    if p is None: raise ValueError("esa pista no está en el fichero")
    import proyecto as P
    tm = C.TempoMap(pj["sync"], pj["res"])
    f = lambda x: x * escala + ms
    niveles, fuera = [], 0
    for lv in range(4):
        dedup = {}
        for a, b, l in _gemas(p["niveles"][lv], p["tipo"], lv):
            if not l: continue
            if f(a) < 0 or (fin_ms is not None and f(a) > fin_ms): fuera += lv == 3; continue
            t = a_tick(tm, f(a), pegar)
            ln = max(0, a_tick(tm, f(b), pegar) - t) if b > a else 0
            if ln < 240: ln = 0
            if t in dedup: dedup[t]["lanes"] |= l
            else: dedup[t] = {"t": t, "lanes": l, "len": ln}
        niveles.append([dedup[t] for t in sorted(dedup)])
    for g in (x for nv in niveles for x in nv):                    # nunca más de 2 botones
        bits = [b for b in C.LANE_BITS if g["lanes"] & b]
        if len(bits) > 2: g["lanes"] = bits[0] | bits[-1]
    # dificultades que no trae: se sacan de la más difícil que haya
    mejor = next((k for k in (3, 2, 1, 0) if niveles[k]), None)
    if mejor is None: raise ValueError("ninguna nota de esa pista cae dentro de la canción (¿el desfase es correcto?)")
    deriv = [k for k in range(4) if not niveles[k]]
    for k in deriv:
        base = [dict(x) for x in niveles[mejor]]
        niveles[k] = base if k >= mejor else [{"t": x["t"], "lanes": x["lanes"], "len": x["len"]} for x in C.reduce_track(base, k)]
    tmp = {"sync": pj["sync"], "res": pj["res"], "end_tick": pj["end_tick"],
           "niveles": [{k: {"gemas": niveles[lv] if k == inst else [], "estrella": [], "solos": []} for k in P.ORDER} for lv in range(4)]}
    if reglas:
        import completar
        completar.aplicar_reglas(tmp, inst, mapa or P.mapa_tiempo(pj))
    P.separar_colas(tmp)
    niveles = [tmp["niveles"][lv][inst]["gemas"] for lv in range(4)]
    rango = lambda L: [[a_tick(tm, f(a)), a_tick(tm, f(b))] for a, b in L if f(b) > 0]
    solos = []
    for a, b in sorted(rango(p["solos"])):                         # como al importar: pegados se funden, 3 como mucho
        if solos and C.tm_ms(tm, a) - C.tm_ms(tm, solos[-1][1]) < 2000: solos[-1][1] = max(b, solos[-1][1])
        else: solos.append([a, b])
    return {"niveles": niveles, "estrella": rango(p["estrella"]), "solos": solos[:3], "derivadas": deriv, "fuera": int(fuera)}


if __name__ == "__main__":
    import json, glob
    sys.stdout.reconfigure(encoding="utf-8")
    s = leer(sys.argv[1])
    print(s["titulo"])
    for p in s["partes"]: print(" ", p["id"], "|", p["nombre"], p["tipo"], p["cuenta"], "estrella", len(p["estrella"]), "solos", len(p["solos"]))
    if len(sys.argv) > 2:
        pj = json.load(open(sys.argv[2], encoding="utf-8"))
        d = desfase(s, glob.glob(os.path.join(os.path.dirname(sys.argv[2]), "wav", "*.wav"))); print(d)
        for p in s["partes"]:
            for inst in ("guitar", "bass", "drums", "vocals"):
                r = convertir(s, p["id"], inst, pj, d["ms"], d["escala"])
                print(f"  {p['id']:14s} -> {inst:7s}", [len(x) for x in r["niveles"]], "derivadas", r["derivadas"], "fuera", r["fuera"],
                      "estrella", len(r["estrella"]), "solos", len(r["solos"]), "máx. botones", max(bin(g["lanes"]).count("1") for nv in r["niveles"] for g in nv))
