"""MIDI de Rock Band (notes.mid: PART GUITAR / BASS / DRUMS / VOCALS) -> .rbu v2 para rbcustoms.

Usa las CUATRO dificultades charteadas a mano en el MIDI (no reduce nada) y las reglas de chart2rbu
(frase por compás, duraciones reales, byte F, estrella, solos <= 3, ninguna pista vacía).

Notas MIDI de Rock Band (por dificultad: Fácil 60, Medio 72, Difícil 84, Experto 96):
  guitarra/bajo: +0 verde, +1 rojo, +2 amarillo, +3 azul, +4 naranja
  batería:       +0 bombo, +1 caja (rojo), +2 amarillo (charles / tom si 110), +3 azul (ride/tom si 111),
                 +4 verde (plato / tom si 112)
  116 = estrella (overdrive), 103 = solo; voz: notas 36..84 con tono, 105/106 = frases.

Uso: python rbmid2rbu.py <carpeta (notes.mid, song.ini)> <salida.rbu> [--audio-seconds N] [--initial 2]
"""
import sys, os, argparse, json
import mido

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chart2rbu as C

BASES = {0: 60, 1: 72, 2: 84, 3: 96}          # fácil, medio, difícil, experto
# Guitar Hero Live (PART GUITAR GHL / PART BASS GHL): Fácil 58, Medio 70, Difícil 82, Experto 94;
# +0 abierta, +1..+3 blancos W1-W3, +4..+6 negros B1-B3 -> posición de carril como chart2rbu.GHL_CHART
GHL_BASES = {0: 58, 1: 70, 2: 82, 3: 94}
GHL_MID = {0: -1, 1: 0, 2: 1, 3: 2, 4: 1, 5: 2, 6: 3}
GHL_PART = {"PART GUITAR": "PART GUITAR GHL", "PART BASS": "PART BASS GHL"}


def tempo_from_midi(mid):
    lines = []
    t = 0
    for msg in mid.tracks[0]:
        t += msg.time
        if msg.type == "set_tempo":
            bpm1000 = int(round(60_000_000_000 / msg.tempo))
            lines.append(f"{t} = B {bpm1000}")
        elif msg.type == "time_signature":
            den_exp = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4}.get(msg.denominator, 2)
            lines.append(f"{t} = TS {msg.numerator} {den_exp}")
    tempo_from_midi.lines = lines
    return C.TempoMap(lines, mid.ticks_per_beat)


def notes_of(track):
    """-> lista (inicio, fin, nota) en ticks del MIDI."""
    t = 0; on = {}; out = []
    for msg in track:
        t += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            on.setdefault(msg.note, []).append(t)
        elif msg.type in ("note_off", "note_on"):
            if on.get(msg.note):
                s = on[msg.note].pop(0)
                out.append((s, t, msg.note))
    return sorted(out)


def ranges(notes, pitch):
    return [(s, e) for s, e, n in notes if n == pitch]


def fret_track(notes, level, tm, ghl=False):
    base = (GHL_BASES if ghl else BASES)[level]
    top = 6 if ghl else 4
    by_t = {}
    for s, e, n in notes:
        if base <= n <= base + top:
            g = by_t.setdefault(s, {"t": s, "frets": set(), "len": 0})
            g["frets"].add(GHL_MID[n - base] if ghl else n - base)
            g["len"] = max(g["len"], e - s)
    lst = [g for g in sorted(by_t.values(), key=lambda g: g["t"])]
    lanes = C.frets_to_lanes(lst)
    res = []
    for g, m in zip(lst, lanes):
        ln = g["len"] if g["len"] >= 160 else 0          # en RB las notas cortas duran ~1/16
        res.append({"t": tm.tick_out(g["t"]), "lanes": m, "len": tm.tick_out(ln)})
    return res


def drum_track(notes, level, tm):
    """Regla de Harmonix en RBU (tools/bateria.py, referencia Afterlife): bombo/platos en los extremos (R, Z),
    caja/toms en el centro (A, V), golpes fuertes = acorde de dos manos, lo rápido alternado entre manos.
    Pads de RB: +0 bombo, +1 caja, +2 amarillo, +3 azul, +4 verde; son platos salvo marca de tom 110/111/112."""
    import bateria as B
    base = BASES[level]
    toms = {2: ranges(notes, 110), 3: ranges(notes, 111), 4: ranges(notes, 112)}
    es_tom = lambda pad, t: any(s <= t < e for s, e in toms[pad])
    by_t = {}
    for s, e, n in notes:
        if base <= n <= base + 4:
            pad = n - base
            pap = "K" if pad == 0 else "S" if pad == 1 else (("Ty" if pad == 2 else "T") if es_tom(pad, s) else "C")
            by_t.setdefault(s, set()).add(pap)
    res = []
    for t in sorted(by_t):
        lanes = B.carriles(by_t[t])
        if lanes:
            res.append({"t": tm.tick_out(t), "lanes": lanes, "len": 0})
    B.alternar(res, lambda tk: C.tm_ms(tm, tk))
    return res


def vocal_track(notes, level, tm):
    """Voz con tono -> 4 carriles por altura. RBU la quiere escasa: por frase, el primer ataque y los que llegan
    tras un silencio; más notas cuanto mayor la dificultad. Notas largas si la sílaba dura >= 1 tiempo."""
    sung = [(s, e, n) for s, e, n in notes if 36 <= n <= 84]
    if not sung:
        return []
    pitches = sorted(n for _, _, n in sung)
    q = [pitches[len(pitches) * k // 4] for k in (1, 2, 3)]
    phrases = ranges(notes, 105) or ranges(notes, 106)
    gap_need = {3: 480, 2: 720, 1: 960, 0: 1440}[level]        # silencio previo para contar como ataque
    per_phrase = {3: 4, 2: 3, 1: 2, 0: 1}[level]
    res = []
    for ps, pe in phrases or [(0, 10 ** 9)]:
        inph = [x for x in sung if ps <= x[0] < pe]
        chosen = []; last_end = -10 ** 9
        for s, e, n in inph:
            if not chosen or s - last_end >= gap_need:
                chosen.append((s, e, n))
            last_end = e
        for s, e, n in chosen[:per_phrase]:
            lane = [C.RED, C.YELLOW, C.GREEN, C.BLUE][sum(n > x for x in q)]
            ln = e - s if e - s >= 480 else 0
            res.append({"t": tm.tick_out(s), "lanes": lane, "len": tm.tick_out(min(ln, 1920))})
    dedup = {}
    for g in res:
        dedup.setdefault(g["t"], g)
    return [dedup[k] for k in sorted(dedup)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("out")
    ap.add_argument("--audio-seconds", type=float)
    ap.add_argument("--initial", type=int, default=2)
    ap.add_argument("--proyecto", help="escribir también el proyecto del editor (JSON)")
    a = ap.parse_args()
    mid = mido.MidiFile(os.path.join(a.folder, "notes.mid"), clip=True)
    ini = C.parse_ini(os.path.join(a.folder, "song.ini"))
    tm = tempo_from_midi(mid)
    tm_lines = tempo_from_midi.lines
    tracks = {}
    for t in mid.tracks:
        name = next((x.name for x in t if x.type == "track_name"), "")
        tracks[name] = notes_of(t)
    src = {"drums": "PART DRUMS", "bass": "PART BASS", "guitar": "PART GUITAR", "vocals": "PART VOCALS"}
    per_level = {lv: {} for lv in range(4)}
    sp, solos = {}, {}
    for name, part in src.items():
        nt = tracks.get(part, [])
        ghl = False
        if part in GHL_PART and not nt and tracks.get(GHL_PART[part]):
            part, ghl = GHL_PART[part], True                 # canción de Guitar Hero Live: solo trae la de 6 botones
            nt = tracks[part]
            print(f"{name}: desde {part} (6 botones, Guitar Hero Live)")
        sp[name] = [(tm.tick_out(s), tm.tick_out(e)) for s, e in ranges(nt, 116)]
        so = sorted((tm.tick_out(s), tm.tick_out(e)) for s, e in ranges(nt, 103))
        merged = []
        for s, e in so:
            if merged and C.tm_ms(tm, s) - C.tm_ms(tm, merged[-1][1]) < 2000:
                merged[-1] = (merged[-1][0], max(e, merged[-1][1]))
            else:
                merged.append((s, e))
        solos[name] = merged[:3]
        for lv in range(4):
            if name in ("guitar", "bass"):
                g = fret_track(nt, lv, tm, ghl)
            elif name == "drums":
                g = drum_track(nt, lv, tm)
            else:
                g = vocal_track(nt, lv, tm)
            per_level[lv][name] = g
        print(f"{name:7s} " + " / ".join(f"{['F','M','D','X'][lv]} {len(per_level[lv][name])}" for lv in range(4))
              + f"   estrella {len(sp[name])}  solos {len(solos[name])}")

    order = ["drums", "bass", "guitar", "vocals"]
    allg = [g for lv in range(4) for n in order for g in per_level[lv][n]]
    last = max(g["t"] + g["len"] for g in allg)
    for lv in range(4):
        for n in order:
            if not per_level[lv][n]:
                per_level[lv][n] = [{"t": last, "lanes": C.RED, "len": 0}]
                print(f"AVISO {n} dificultad {lv}: vacía -> 1 gema de relleno")
    end_tick = last + 2 * 1920
    (tempo_b, n_tempo), (beat_b, n_beat), (meas_b, n_meas), bars = C.build_maps(tm, end_tick)

    end_ms = C.tm_ms(tm, max(g["t"] + max(g["len"], C.SHORT_TICKS) for g in allg) + 1920)
    print(f"final de la partitura (ultima nota + 1920 ticks): {end_ms/1000:.2f} s")
    if a.audio_seconds is not None and end_ms / 1000 > a.audio_seconds - 3.0:
        raise SystemExit(f"ERROR: el audio ({a.audio_seconds:.2f} s) no deja margen tras el final ({end_ms/1000:.2f} s)")

    title = ini.get("name", "Custom"); artist = ini.get("artist", "Unknown")
    year = int("".join(ch for ch in ini.get("year", "0") if ch.isdigit()) or 0)
    era = 0 if year < 1970 else 1 if year < 1980 else 2 if year < 1990 else 3 if year < 2000 else 4
    gname = ini.get("genre", "rock").lower()
    genre = 6 if "glam" in gname else next((i for i, gn in enumerate(C.GENRES) if gn in gname), 16)
    def d(k):
        try: return max(0, min(6, int(ini.get(k, 3))))
        except ValueError: return 3
    tdiff = (d("diff_drums"), d("diff_guitar"), d("diff_bass"), d("diff_vocals"), d("diff_band"))
    td_bits = tdiff[0] | (tdiff[1] << 4) | (tdiff[2] << 8) | (tdiff[3] << 12) | (tdiff[4] << 16)
    def fixed(s, n=48):
        b = s.encode("utf-8")[:n - 1]
        while True:
            try: b.decode("utf-8"); break
            except UnicodeDecodeError: b = b[:-1]
        return b + bytes(n - len(b))
    import struct
    hdr = struct.pack("<i", 2) + fixed(title) + fixed(artist) + struct.pack("<4iI", tdiff[4], genre, era, a.initial, td_bits) + bytes(124)
    body = struct.pack("<I", n_tempo) + tempo_b + struct.pack("<I", n_beat) + beat_b + struct.pack("<I", n_meas) + meas_b
    niveles_pj = []
    for lv in range(4):
        sec = b""; bar_parts = []; solo_parts = []
        niveles_pj.append({})
        for n in order:
            niveles_pj[-1][n] = {"gemas": [dict(x) for x in per_level[lv][n]], "estrella": [list(x) for x in sp[n]],
                                 "solos": [list(x) for x in solos[n]]}
            recs, data, sev = C.build_gems(per_level[lv][n], tm, sp[n], solos[n])
            sec += struct.pack("<I", len(recs)) + data
            bb, nb = C.build_bars(recs, bars, tm)
            bar_parts.append(struct.pack("<I", nb) + bb)
            solo_parts.append(struct.pack("<I", len(sev)) + b"".join(struct.pack("<ffiii", *s) for s in sev))
        sec += b"".join(bar_parts) + b"".join(solo_parts)
        body += struct.pack("<I", len(sec)) + sec
    open(a.out, "wb").write(hdr + body)
    if a.proyecto:
        C.write_project(a.proyecto, {"origen": os.path.abspath(a.folder), "formato": "mid", "res": mid.ticks_per_beat,
                                     "sync": tm_lines, "end_tick": end_tick, "titulo": title, "artista": artist,
                                     "banda": tdiff[4], "genero": genre, "epoca": era, "inicial": a.initial,
                                     "dificultades": list(tdiff), "niveles": niveles_pj})
        print(f"proyecto del editor: {a.proyecto}")
    print(f"notas largas recortadas para no pisar a la siguiente: {getattr(C.build_gems, 'trimmed', 0)}")
    print(f"escrito {a.out}: {len(hdr)+len(body)} B, tempo {n_tempo}, pulsos {n_beat}, frases {len(bars)}; "
          f"'{title}' / '{artist}' genero {genre} epoca {era} dif {tdiff}")


if __name__ == "__main__":
    main()
