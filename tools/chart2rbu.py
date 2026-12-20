"""Conversor de partituras Clone Hero (.chart) -> Rock Band Unplugged (.rbu v2, el formato que lee rbcustoms).

Reglas sacadas de las partituras OFICIALES (Wake Up Dead en Experto, volcado de RAM; ver DISEÑO.md):
  * 480 ticks por negra.
  * Una FRASE por compás en las 4 pistas, rango de gemas [inicio, fin) (compases vacíos = (k, k)).
  * Gema (0x14 B): ms f32, tick u32, durMs u16, durMs+94 u16, durTicks u16, carriles u8 (1 rojo, 2 amarillo,
    4 verde, 8 azul), byte F, flags u32.
      - durTicks: notas cortas ~58 ticks; largas = su duración. El juego calcula el FIN DE PISTA con
        tick + durTicks de la última gema (¡nada de 0x7FFF como mid2rbu!).
      - byte F: 0x08 base | 0x02 si es corta | 0x01 si cambia de carril y llega a <=170 ticks de la anterior.
      - flags: 0x02000000 nota de estrella, 0x06000000 última de la frase de estrella; solos:
        0x08000000 dentro, 0x18000000|nº en la primera, 0x28000000 en la última.
  * Ninguna pista puede quedar vacía en ninguna dificultad (si no, la canción no termina).
Pistas del .rbu: 0 batería, 1 bajo, 2 guitarra, 3 voz.

Uso:
  chart2rbu.py <carpeta_custom> <salida.rbu> [--drums gemas.json] [--vocals gemas.json] [--initial 2]
"""
import struct, sys, os, re, json, argparse, bisect

RES_OUT = 480
SHORT_TICKS = 58
HOPO_TICKS = 170
TAIL_GAP = 120          # hueco mínimo entre el final de una nota larga y la siguiente (1/16)
RED, YELLOW, GREEN, BLUE = 1, 2, 4, 8
LANE_BITS = [RED, YELLOW, GREEN, BLUE]

GENRES = ["alternative", "blues", "classic rock", "country", "emo", "fusion", "glam", "grunge", "indie rock",
          "jazz", "metal", "novelty", "nu-metal", "pop-rock", "prog", "punk", "rock", "southern rock", "urban", "other"]


# ------------------------------------------------------------------ lectura .chart
def parse_chart(path):
    txt = open(path, encoding="utf-8-sig", errors="replace").read()
    sec = {}
    for m in re.finditer(r"\[(\w+)\]\s*\{(.*?)\}", txt, re.S):
        sec[m.group(1)] = [l.strip() for l in m.group(2).splitlines() if l.strip()]
    song = {}
    for l in sec.get("Song", []):
        k, _, v = l.partition("=")
        song[k.strip()] = v.strip().strip('"')
    return song, sec


def parse_ini(path):
    d = {}
    if os.path.exists(path):
        for l in open(path, encoding="utf-8-sig", errors="replace"):
            k, sep, v = l.partition("=")
            if sep:
                d[k.strip().lower()] = v.strip()
    return d


class TempoMap:
    """ticks (en 480/negra) <-> ms, con los B (bpm*1000) del .chart."""

    def __init__(self, sync, res):
        self.res = res
        pts = []
        self.ts = []
        for l in sync:
            m = re.match(r"(\d+)\s*=\s*(\w+)\s+(\d+)(?:\s+(\d+))?", l)
            if not m:
                continue
            t, kind, a, b = int(m.group(1)), m.group(2), int(m.group(3)), m.group(4)
            if kind == "B":
                pts.append((t, a))
            elif kind == "TS":
                self.ts.append((t, a, 2 ** int(b) if b else 4))
        pts.sort()
        if not pts or pts[0][0] != 0:
            pts.insert(0, (0, pts[0][1] if pts else 120000))
        # dedup por tick
        dd = {}
        for t, b in pts:
            dd[t] = b
        self.pts = sorted(dd.items())
        if not self.ts or self.ts[0][0] != 0:
            self.ts.insert(0, (0, 4, 4))
        # precálculo ms en cada cambio
        self.ms_at = []
        ms = 0.0
        for i, (t, bpm) in enumerate(self.pts):
            if i:
                pt, pb = self.pts[i - 1]
                ms += (t - pt) / res * 60000.0 / (pb / 1000.0)
            self.ms_at.append(ms)
        self.ticks = [p[0] for p in self.pts]

    def tick_out(self, t):
        return int(round(t * RES_OUT / self.res))

    def ms(self, t):
        i = bisect.bisect_right(self.ticks, t) - 1
        pt, pb = self.pts[i]
        return self.ms_at[i] + (t - pt) / self.res * 60000.0 / (pb / 1000.0)

    def tick_from_ms(self, ms):
        i = bisect.bisect_right(self.ms_at, ms) - 1
        i = max(i, 0)
        pt, pb = self.pts[i]
        return pt + (ms - self.ms_at[i]) / 60000.0 * (pb / 1000.0) * self.res


# ------------------------------------------------------------------ notas de guitarra/bajo
# Guitar Hero Live (6 botones: 3 blancos abajo, 3 negros arriba, en 3 columnas) -> posición 0..3 de carril
# por columna; el negro sube un carril para no perder el dibujo: W1 rojo, B1/W2 amarillo, B2/W3 verde, B3 azul.
# .chart: 0 W1, 1 W2, 2 W3, 3 B1, 4 B2, 8 B3, 7 abierta (5 forzada, 6 tap).
GHL_CHART = {0: 0, 1: 1, 2: 2, 3: 1, 4: 2, 8: 3, 7: -1}
GHL_SECS = {"guitar": "ExpertGHLGuitar", "bass": "ExpertGHLBass"}


def read_notes(lines, ghl=False):
    """-> lista de dicts {t, frets:set, len, sp, solo} (ticks en resolución del .chart).
    ghl=True: pista de 6 botones; los «trastes» que devuelve ya son posiciones 0..3 (o -1 abierta)."""
    by_t = {}
    sp = []
    solo_on = []
    solo_off = []
    for l in lines:
        m = re.match(r"(\d+)\s*=\s*(\w)\s+(\S+)(?:\s+(\d+))?", l)
        if not m:
            continue
        t, k, a, b = int(m.group(1)), m.group(2), m.group(3), m.group(4)
        if k == "N":
            f = int(a); ln = int(b or 0)
            n = by_t.setdefault(t, {"t": t, "frets": set(), "len": 0})
            if ghl:
                if f in GHL_CHART:
                    n["frets"].add(GHL_CHART[f])
            elif f <= 4:
                n["frets"].add(f)
            elif f == 7:
                n["frets"].add(-1)          # nota abierta
            n["len"] = max(n["len"], ln)
        elif k == "S" and a == "2":
            sp.append((t, t + int(b or 0)))
        elif k == "E":
            if a == "solo":
                solo_on.append(t)
            elif a == "soloend":
                solo_off.append(t)
    notes = [n for n in sorted(by_t.values(), key=lambda n: n["t"]) if n["frets"]]
    return notes, sp, list(zip(solo_on, solo_off))


def drums_from_chart(lines, tm):
    """[ExpertDrums] del .chart -> gemas de batería con el mismo criterio que rbmid2rbu (oficiales de RBU):
    bombo (0, 32 = doble bombo) -> verde, caja (1) -> amarillo, charles/amarillo (2) -> rojo solo si no hay bombo ni
    caja, azul/naranja/verde (3, 4, 5) -> azul. Como mucho 2 carriles."""
    by_t = {}
    for l in lines:
        m = re.match(r"(\d+)\s*=\s*N\s+(\d+)", l)
        if m:
            by_t.setdefault(int(m.group(1)), set()).add(int(m.group(2)))
    res = []
    for t in sorted(by_t):
        p = by_t[t]
        lanes = 0
        if p & {0, 32}: lanes |= GREEN
        if 1 in p: lanes |= YELLOW
        if p & {3, 4, 5}: lanes |= BLUE
        if 2 in p and not (lanes & (GREEN | YELLOW)): lanes |= RED
        bits = [b for b in (YELLOW, GREEN, BLUE, RED) if lanes & b][:2]
        if bits:
            res.append({"t": tm.tick_out(t), "lanes": sum(bits), "len": 0})
    return res


def frets_to_lanes(notes):
    """5 trastes -> 4 carriles conservando el contorno.
    Mapa base G,R,Y,B,O -> rojo, amarillo, verde, azul, azul; abierta -> rojo.
    Si una nota azul (B) va pegada a una naranja (O) se baja la B a verde para que no se pierda el movimiento.
    Acordes de más de 2 carriles se quedan en los dos extremos."""
    base = {-1: 0, 0: 0, 1: 1, 2: 2, 3: 3, 4: 3}
    pos = []
    for n in notes:
        pos.append(sorted({base[f] for f in n["frets"]}))
    for i, n in enumerate(notes):
        if n["frets"] == {3}:
            for j in (i - 1, i + 1):
                if 0 <= j < len(notes) and 4 in notes[j]["frets"] and abs(notes[j]["t"] - n["t"]) <= 2 * 192:
                    pos[i] = [2]
    out = []
    for p in pos:
        if len(p) > 2:
            p = [p[0], p[-1]]
        m = 0
        for x in p:
            m |= LANE_BITS[x]
        out.append(m)
    return out


# ------------------------------------------------------------------ reducción de dificultad
def lanes_single(m, prefer_high=True):
    bits = [b for b in LANE_BITS if m & b]
    return (bits[-1] if prefer_high else bits[0]) if bits else RED


def reduce_track(gems, level):
    """gems: lista de dicts {t (ticks 480), lanes, len, sp, solo}. level 0 fácil .. 3 experto."""
    if level == 3:
        return gems
    min_gap = {2: 160, 1: 320, 0: 640}[level]
    out = []
    last_t = -10 ** 9
    for g in gems:
        if g["t"] - last_t < min_gap:
            continue
        h = dict(g)
        nb = bin(h["lanes"]).count("1")
        if level <= 1 and nb > 1:
            h["lanes"] = lanes_single(h["lanes"])
        if level == 0:
            # fácil: solo rojo/amarillo/verde (sin azul)
            if h["lanes"] == BLUE:
                h["lanes"] = GREEN
        out.append(h)
        last_t = g["t"]
    if not out and gems:
        out = [dict(gems[0])]
    return out


# ------------------------------------------------------------------ construcción de gemas
def build_gems(gems, tm, sp_ranges, solos):
    """gems: [{t (ticks 480), lanes, len (ticks 480)}] -> bytes de gemas + info de solos."""
    gems = sorted(gems, key=lambda g: g["t"])
    # Con botones no hay media pulsación: una nota larga tiene que acabar antes de la siguiente (hueco de 1/16).
    # Si tras recortarla queda más corta que 1/8, pasa a nota normal.
    trimmed = 0
    for i in range(len(gems) - 1):
        g = gems[i]
        if g.get("len", 0) > 0:
            room = gems[i + 1]["t"] - g["t"] - TAIL_GAP
            if g["len"] > room:
                g = dict(g); g["len"] = room if room >= 240 else 0; gems[i] = g; trimmed += 1
    build_gems.trimmed = getattr(build_gems, "trimmed", 0) + trimmed
    recs = []
    prev = None
    for i, g in enumerate(gems):
        t = g["t"]
        ms = tm_ms(tm, t)
        long_note = g.get("len", 0) >= 240
        dur_t = g["len"] if long_note else SHORT_TICKS
        dur_ms = tm_ms(tm, t + dur_t) - ms
        fbyte = 0x08 | (0 if long_note else 0x02)
        if prev is not None and g["lanes"] != prev["lanes"] and t - prev["t"] <= HOPO_TICKS:
            fbyte |= 0x01
        flags = 0
        for a, b in sp_ranges:
            if a <= t <= b:
                flags |= 0x02000000
        recs.append([ms, t, int(min(dur_ms, 65000)), int(min(dur_ms + 94, 65535)), int(min(dur_t, 65535)),
                     g["lanes"] & 15, fbyte, flags])
        prev = g
    # última gema de cada frase de estrella
    for a, b in sp_ranges:
        idx = [k for k, r in enumerate(recs) if a <= r[1] <= b]
        if idx:
            recs[idx[-1]][7] |= 0x04000000
    # solos
    solo_events = []
    for a, b in solos:
        idx = [k for k, r in enumerate(recs) if a <= r[1] <= b]
        if not idx:
            continue
        for k in idx:
            recs[k][7] |= 0x08000000
        # nº de notas del solo = BOTONES (un acorde de 2 cuenta 2), como las oficiales (13/13 solos con acordes);
        # contando registros, tocar un acorde sumaba 2 aciertos sobre 1 y el juego daba más del 100 % (usuario: 103 %)
        botones = sum(bin(recs[k][5] & 15).count("1") for k in idx)
        recs[idx[0]][7] = (recs[idx[0]][7] & 0xFFFF0000) | 0x10000000 | 0x08000000 | min(botones, 0xFFFF)
        recs[idx[-1]][7] = (recs[idx[-1]][7] & 0xFFFF0000) | 0x20000000 | 0x08000000
        s_ms, e_ms = tm_ms(tm, a), tm_ms(tm, b)
        solo_events.append((s_ms, e_ms - s_ms, a, b - a, botones))
    data = b"".join(struct.pack("<fIHHHBBI", *r) for r in recs)
    return recs, data, solo_events


def tm_ms(tm, t480):
    return tm.ms(t480 * tm.res / RES_OUT)


# ------------------------------------------------------------------ compases, pulsos, tempo
def build_maps(tm, end_tick480):
    # tempo: {ms, tick, us por negra}
    tempo = b"".join(struct.pack("<fiI", tm.ms_at[i], tm.tick_out(t), int(round(60_000_000_000 / b)))
                     for i, (t, b) in enumerate(tm.pts))
    n_tempo = len(tm.pts)
    # compases y pulsos
    ts = [(tm.tick_out(t), n, d) for t, n, d in tm.ts]
    measures = []      # (nº compás, num, den, tick)
    beats = []         # (tick, nivel)
    bars = []          # (tick inicio, tick fin) de cada compás = frase
    t = 0; mi = 0; k = 0
    while t < end_tick480:
        while k + 1 < len(ts) and ts[k + 1][0] <= t:
            k += 1
        num, den = ts[k][1], ts[k][2]
        if not measures or (measures[-1][1], measures[-1][2]) != (num, den):
            measures.append((mi, num, den, t))
        beat_len = RES_OUT * 4 // den
        mlen = beat_len * num
        for b in range(num):
            beats.append((t + b * beat_len, 1 if b == 0 else 0))
        bars.append((t, t + mlen))
        t += mlen; mi += 1
    meas_b = b"".join(struct.pack("<4i", *m) for m in measures)
    beat_b = b"".join(struct.pack("<2i", *b) for b in beats)
    return (tempo, n_tempo), (beat_b, len(beats)), (meas_b, len(measures)), bars


def build_bars(recs, bars, tm):
    out = []
    ticks = [r[1] for r in recs]
    for a, b in bars:
        i0 = bisect.bisect_left(ticks, a)
        i1 = bisect.bisect_left(ticks, b)
        out.append(struct.pack("<iiff", i0, i1, tm_ms(tm, a), tm_ms(tm, b)))
    return b"".join(out), len(bars)


# ------------------------------------------------------------------ proyecto del editor
def write_project(path, pj):
    """Proyecto = TODO lo que entra en build_gems/build_maps; proyecto.py lo compila al mismo .rbu byte a byte."""
    pj = dict(pj, version=1, instrumentos=["drums", "bass", "guitar", "vocals"])
    json.dump(pj, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


# ------------------------------------------------------------------ principal
def convert(folder, out_path, drums_json=None, vocals_json=None, initial=2, report=print, audio_s=None, proyecto=None):
    song, sec = parse_chart(os.path.join(folder, "notes.chart"))
    ini = parse_ini(os.path.join(folder, "song.ini"))
    res = int(song.get("Resolution", 192))
    tm = TempoMap(sec.get("SyncTrack", []), res)

    tracks480 = {}
    sp480 = {}
    solo480 = {}
    for name, secname in (("guitar", "ExpertSingle"), ("bass", "ExpertDoubleBass")):
        ghl = False
        if not read_notes(sec.get(secname, []))[0] and read_notes(sec.get(GHL_SECS[name], []), True)[0]:
            secname, ghl = GHL_SECS[name], True           # canción de Guitar Hero Live: solo trae la de 6 botones
        if not read_notes(sec.get(secname, []), ghl)[0]:
            continue
        notes, sp, solos = read_notes(sec[secname], ghl)
        lanes = frets_to_lanes(notes)
        g = []
        for n, m in zip(notes, lanes):
            g.append({"t": tm.tick_out(n["t"]), "lanes": m, "len": tm.tick_out(n["len"])})
        tracks480[name] = g
        sp480[name] = [(tm.tick_out(a), tm.tick_out(b)) for a, b in sp]
        # fundir solos pegados (el autor a veces parte un solo largo en trozos; el juego mostraría el final del solo
        # a mitad): separación < 2 s -> un solo. Además el juego guarda como mucho 3 solos por pista.
        merged = []
        for a, b in sorted((tm.tick_out(a), tm.tick_out(b)) for a, b in solos):
            if merged and tm_ms(tm, a) - tm_ms(tm, merged[-1][1]) < 2000:
                merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
            else:
                merged.append((a, b))
        if len(merged) != len(solos):
            report(f"{name}: solos fundidos {len(solos)} -> {len(merged)} (trozos pegados)")
        solo480[name] = merged
        report(f"{name}: {len(g)} gemas de Experto desde [{secname}]{' (6 botones, Guitar Hero Live)' if ghl else ''}, estrella {len(sp)}, solos {len(solos)}")
    if sec.get("ExpertDrums"):
        tracks480["drums"] = drums_from_chart(sec["ExpertDrums"], tm)
        report(f"drums: {len(tracks480['drums'])} gemas de Experto desde [ExpertDrums] (charteada a mano)")
    for name, js in (("drums", drums_json), ("vocals", vocals_json)):
        if name in tracks480:
            continue
        if js and os.path.exists(js):
            g = json.load(open(js))
            tracks480[name] = [{"t": int(x["t"]), "lanes": int(x["lanes"]), "len": int(x.get("len", 0))} for x in g]
            report(f"{name}: {len(g)} gemas generadas ({os.path.basename(js)})")

    # final de la canción: último evento + 2 compases
    last = max((g[-1]["t"] + g[-1]["len"] for g in tracks480.values() if g), default=0)
    song_len_ms = float(ini.get("song_length", 0) or 0)
    end_tick = max(last + 2 * 1920, int(tm.tick_out(tm.tick_from_ms(song_len_ms))) if song_len_ms else 0)
    (tempo_b, n_tempo), (beat_b, n_beat), (meas_b, n_meas), bars = build_maps(tm, end_tick)

    order = ["drums", "bass", "guitar", "vocals"]
    for name in order:
        if not tracks480.get(name):
            # REGLA: ninguna pista vacía. Si no hay fuente, una única nota muda al final del contenido
            tracks480[name] = [{"t": max(0, last), "lanes": RED, "len": 0}]
            report(f"AVISO {name}: sin partitura -> 1 gema de relleno (la canción debe poder terminar)")

    # cabecera
    title = ini.get("name") or song.get("Name", "Custom")
    artist = ini.get("artist") or song.get("Artist", "Unknown")
    year = int(re.sub(r"\D", "", ini.get("year", song.get("Year", "")) or "0") or 0)
    era = 0 if year < 1970 else 1 if year < 1980 else 2 if year < 1990 else 3 if year < 2000 else 4
    gname = (ini.get("genre") or song.get("Genre", "rock")).lower()
    genre = next((i for i, gn in enumerate(GENRES) if gn in gname), 16)
    if "glam" in gname:
        genre = 6
    def d(k, default=3):
        try:
            return max(0, min(6, int(ini.get(k, default))))
        except ValueError:
            return default
    tdiff = (d("diff_drums", 3), d("diff_guitar", 3), d("diff_bass", 3), d("diff_vocals", 3), d("diff_band", 3))
    band = tdiff[4]
    td_bits = tdiff[0] | (tdiff[1] << 4) | (tdiff[2] << 8) | (tdiff[3] << 12) | (tdiff[4] << 16)

    def fixed(s, n=48):
        b = s.encode("utf-8")[:n - 1]
        while True:
            try:
                b.decode("utf-8"); break
            except UnicodeDecodeError:
                b = b[:-1]
        return b + bytes(n - len(b))

    hdr = struct.pack("<i", 2) + fixed(title) + fixed(artist) + struct.pack("<4iI", band, genre, era, initial, td_bits) + bytes(124)
    assert len(hdr) == 244
    body = struct.pack("<I", n_tempo) + tempo_b + struct.pack("<I", n_beat) + beat_b + struct.pack("<I", n_meas) + meas_b

    summary = {}
    niveles_pj = []
    for level in range(4):
        sec_b = b""
        bar_parts = []
        solo_parts = []
        counts = []
        niveles_pj.append({})
        for name in order:
            g = reduce_track(tracks480[name], level)
            sp_l = sp480.get(name, []) if level == 3 else []
            so_l = solo480.get(name, [])[:3] if level == 3 else []          # el juego guarda como mucho 3 solos por pista
            niveles_pj[-1][name] = {"gemas": [dict(x) for x in g], "estrella": [list(x) for x in sp_l],
                                    "solos": [list(x) for x in so_l]}
            recs, data, solo_ev = build_gems(g, tm, sp_l, so_l)
            sec_b += struct.pack("<I", len(recs)) + data
            bb, nb = build_bars(recs, bars, tm)
            bar_parts.append(struct.pack("<I", nb) + bb)
            solo_parts.append(struct.pack("<I", len(solo_ev)) + b"".join(struct.pack("<ffiii", *s) for s in solo_ev))
            counts.append(len(recs))
        sec_b += b"".join(bar_parts) + b"".join(solo_parts)
        body += struct.pack("<I", len(sec_b)) + sec_b
        summary[["facil", "medio", "dificil", "experto"][level]] = counts
    # el reloj sale del audio: la canción solo termina si el audio dura más que (última nota + 1920 ticks)
    end_ms = tm_ms(tm, max(g["t"] + max(g["len"], SHORT_TICKS) for g in sum(tracks480.values(), [])) + 1920)
    report(f"final de la partitura (ultima nota + 1920 ticks): {end_ms/1000:.2f} s")
    if audio_s is not None and end_ms / 1000 > audio_s - 3.0:   # 2 s de margen del fin declarado + 1 s
        raise SystemExit(f"ERROR: el audio ({audio_s:.2f} s) no deja 1,5 s de margen tras el final ({end_ms/1000:.2f} s): "
                         "la canción se congelaría. Añade silencio al final (stems2wav --tail-s).")
    open(out_path, "wb").write(hdr + body)
    if proyecto:
        write_project(proyecto, {"origen": os.path.abspath(folder), "formato": "chart", "res": res,
                                 "sync": sec.get("SyncTrack", []), "end_tick": end_tick, "titulo": title,
                                 "artista": artist, "banda": band, "genero": genre, "epoca": era, "inicial": initial,
                                 "dificultades": list(tdiff), "niveles": niveles_pj})
        report(f"proyecto del editor: {proyecto}")
    report(f"escrito {out_path}: {len(hdr) + len(body)} B, tempo {n_tempo}, pulsos {n_beat}, compases(TS) {n_meas}, frases {len(bars)}")
    report("gemas por dificultad (bateria/bajo/guitarra/voz): " + json.dumps(summary))
    report(f"titulo '{title}' artista '{artist}' genero {genre} epoca {era} dificultades {tdiff}")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("out")
    ap.add_argument("--drums"); ap.add_argument("--vocals")
    ap.add_argument("--initial", type=int, default=2)
    ap.add_argument("--audio-seconds", type=float, help="duración del audio final, para comprobar el margen del final")
    ap.add_argument("--proyecto", help="escribir también el proyecto del editor (JSON)")
    a = ap.parse_args()
    convert(a.folder, a.out, a.drums, a.vocals, a.initial, audio_s=a.audio_seconds, proyecto=a.proyecto)
