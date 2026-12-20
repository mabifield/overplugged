"""Proyecto del editor (JSON) -> .rbu, con las MISMAS funciones que los conversores (chart2rbu):
frases por compás, duraciones, byte F, estrella, solos, colas recortadas, final de canción.

Formato (versión 1):
  res, sync          mapa de tempo tal como venía de la fuente (líneas "tick = B bpm*1000" / "tick = TS n d", ticks en res)
  end_tick           final del mapa de compases (ticks 480)
  titulo, artista, banda, genero, epoca, inicial, dificultades[5]
  niveles[0..3]      Fácil, Medio, Difícil, Experto -> {drums|bass|guitar|vocals: {gemas:[{t,lanes,len}], estrella:[[a,b]],
                     solos:[[a,b]]}}  (ticks 480; lanes 1 rojo, 2 amarillo, 4 verde, 8 azul)

Uso: python proyecto.py <proyecto.json> <salida.rbu>
"""
import os, sys, json, struct

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chart2rbu as C

ORDER = ["drums", "bass", "guitar", "vocals"]


def fixed(s, n=48):
    b = s.encode("utf-8")[:n - 1]
    while True:
        try:
            b.decode("utf-8"); break
        except UnicodeDecodeError:
            b = b[:-1]
    return b + bytes(n - len(b))


# HUECO tras una nota larga (usuario, 2026-11-29: «que no toquen con la siguiente, para que haya tiempo de levantar el
# botón y volver a pulsarlo»). Oficiales Fácil/Medio: una larga NUNCA toca la siguiente (mín. ~70-80 ms, 1 % < ~110 ms);
# en Difícil/Experto Harmonix a veces sí, pero el usuario lo quiere en todas. Si la cola se queda en menos de 1/8 (240),
# pasa a nota normal (como el editor).
HUECO_COLA_MS = 110
HUECO_COLA_TICKS = 120
COLA_MIN = 240


def separar_colas(pj, ms_de=None):
    """Recorta las notas largas para que acaben al menos HUECO_COLA_MS (y 1/16) antes de la nota siguiente, en todas las
    pistas y dificultades. Devuelve cuántas ha recortado."""
    if ms_de is None:
        tm = C.TempoMap(pj["sync"], pj["res"]); ms_de = lambda t: C.tm_ms(tm, t)
    n = 0
    for nv in pj["niveles"]:
        for k in ORDER:
            g = sorted(nv[k]["gemas"], key=lambda x: x["t"])
            for a, b in zip(g, g[1:]):
                if not a.get("len") or b["t"] <= a["t"]: continue
                fin = b["t"] - HUECO_COLA_TICKS                     # último tick permitido para el final de la cola
                lim_ms = ms_de(b["t"]) - HUECO_COLA_MS
                while fin > a["t"] and ms_de(fin) > lim_ms: fin -= 10
                if a["t"] + a["len"] > fin:
                    a["len"] = max(0, fin - a["t"])
                    if a["len"] < COLA_MIN: a["len"] = 0
                    n += 1
            nv[k]["gemas"] = g
    return n


def validar(pj):
    """Arregla lo que el editor no debe poder romper; devuelve avisos."""
    avisos = []
    for lv, nv in enumerate(pj["niveles"]):
        for n in ORDER:
            g = nv[n]["gemas"]
            limpio = {}
            for x in g:
                t = int(x["t"]); lanes = int(x["lanes"]) & 15
                if lanes == 0 or t < 0:
                    continue
                if t in limpio:                                   # misma posición: se funden en un acorde
                    limpio[t]["lanes"] |= lanes
                    limpio[t]["len"] = max(limpio[t]["len"], int(x.get("len", 0)))
                else:
                    limpio[t] = {"t": t, "lanes": lanes, "len": max(0, int(x.get("len", 0)))}
            nv[n]["gemas"] = [limpio[t] for t in sorted(limpio)]
            if len(nv[n]["solos"]) > 3:
                avisos.append(f"nivel {lv} {n}: {len(nv[n]['solos'])} solos -> se quedan los 3 primeros")
                nv[n]["solos"] = nv[n]["solos"][:3]
    try:
        nc = separar_colas(pj)
    except Exception as e:                                        # (sin mapa de tempo válido no se recorta)
        nc = 0; avisos.append(f"no se pudieron separar las notas largas: {e}")
    if nc: avisos.append(f"{nc} notas largas recortadas para dejar hueco antes de la siguiente")
    # REGLA: ninguna pista vacía en ninguna dificultad (si no, la canción no termina)
    todas = [x for nv in pj["niveles"] for n in ORDER for x in nv[n]["gemas"]]
    if not todas:
        raise ValueError("la partitura no tiene ninguna nota")
    last = max(x["t"] + x["len"] for x in todas)
    for lv, nv in enumerate(pj["niveles"]):
        for n in ORDER:
            if not nv[n]["gemas"]:
                nv[n]["gemas"] = [{"t": last, "lanes": C.RED, "len": 0}]
                avisos.append(f"nivel {lv} {n}: vacía -> 1 nota de relleno al final")
    # el mapa de compases tiene que llegar más allá de la última nota
    pj["end_tick"] = max(int(pj["end_tick"]), last + 2 * 1920)
    return avisos


# PISTA INICIAL (usuario, 2026-11-30: «debe empezar el instrumento que tenga la primera nota»; antes siempre 2 = guitarra).
# Índice del juego = ORDER (0 batería, 1 bajo, 2 guitarra, 3 voz). Se mira en Experto (si una pista está vacía allí, en
# el nivel más alto que tenga notas). Las que entran a menos de 1/16 (120 ticks) de la primera cuentan como empate
# (p. ej. Master of Puppets: bajo, guitarra y batería a la vez) y gana guitarra, bajo, batería, voz, por ese orden.
PREFERENCIA_INICIAL = [2, 1, 0, 3]
EMPATE_INICIAL = 120


def pista_inicial(pj):
    primera = {}
    for i, n in enumerate(ORDER):
        for nv in reversed(pj["niveles"]):
            g = nv[n]["gemas"]
            if g:
                primera[i] = min(x["t"] for x in g); break
    if not primera:
        return int(pj.get("inicial", 2))
    t0 = min(primera.values())
    return next(i for i in PREFERENCIA_INICIAL if i in primera and primera[i] - t0 < EMPATE_INICIAL)


# FIN DEL AUDIO (2026-12-09, «parón al final»): el aviso de audio terminado no llega con las customs y rbcustoms daba
# la canción por acabada tras ver el reloj parado 0,5 s (medido en el laboratorio: 0,57 s de banda congelada). Ahora el
# tick donde se acaba el audio va en la cabecera (bytes 120..127 de los 124 reservados: u32 tick, u32 'FIN1') y rbcustoms
# 0.7 termina la canción al llegar ahí. El reloj se para ~80 ms antes del fin declarado en el .ATM (medido): se pone
# FIN_ANTES_MS antes, cuando ya solo suena el silencio final (el importador deja >= 2 s de silencio antes de ese fin).
FIN_MAGIA = 0x314E4946                       # 'FIN1'
FIN_ANTES_MS = 250


def cola_cabecera(pj):
    t = pj.get("fin_audio_tick")
    if not t: return bytes(124)
    return struct.pack("<2I", int(t), FIN_MAGIA) + bytes(116)


def fin_audio_ms(atm_path):
    """ms donde acaba el audio declarado del .ATM (bloque fact de la 1.ª pista: el reloj de la canción se para ahí)."""
    import atm
    b = open(atm_path, "rb").read(); h = atm.parse_header(b)
    enc, _ = atm.deinterleave(b, h)
    p = atm.track_plain(enc[0][:4096], h, 0)                # cifrado en flujo: basta el principio
    o = p.find(b"fact")
    if o < 0: raise ValueError("el .ATM no tiene bloque fact")
    return struct.unpack_from("<I", p, o + 8)[0] / 44.1


def poner_fin_audio(pj, atm_path):
    """pj["fin_audio_tick"] a partir del .ATM. -> el tick (o None si no se pudo)."""
    try:
        ms = fin_audio_ms(atm_path) - FIN_ANTES_MS
        tm = C.TempoMap(pj["sync"], pj["res"])
        pj["fin_audio_tick"] = int(tm.tick_from_ms(ms) * C.RES_OUT / tm.res)
        return pj["fin_audio_tick"]
    except Exception:
        return None


def compilar(pj):
    """-> (bytes del .rbu, avisos, ms del final de la partitura)"""
    avisos = validar(pj)
    tm = C.TempoMap(pj["sync"], pj["res"])
    (tempo_b, n_tempo), (beat_b, n_beat), (meas_b, n_meas), bars = C.build_maps(tm, pj["end_tick"])
    td = pj["dificultades"]
    td_bits = td[0] | (td[1] << 4) | (td[2] << 8) | (td[3] << 12) | (td[4] << 16)
    hdr = (struct.pack("<i", 2) + fixed(pj["titulo"]) + fixed(pj["artista"])
           + struct.pack("<4iI", pj["banda"], pj["genero"], pj["epoca"], pista_inicial(pj), td_bits) + cola_cabecera(pj))
    body = struct.pack("<I", n_tempo) + tempo_b + struct.pack("<I", n_beat) + beat_b + struct.pack("<I", n_meas) + meas_b
    for nv in pj["niveles"]:
        sec = b""; bar_parts = []; solo_parts = []
        for n in ORDER:
            g = [dict(x) for x in nv[n]["gemas"]]
            recs, data, sev = C.build_gems(g, tm, [tuple(x) for x in nv[n]["estrella"]], [tuple(x) for x in nv[n]["solos"]])
            sec += struct.pack("<I", len(recs)) + data
            bb, nb = C.build_bars(recs, bars, tm)
            bar_parts.append(struct.pack("<I", nb) + bb)
            solo_parts.append(struct.pack("<I", len(sev)) + b"".join(struct.pack("<ffiii", *s) for s in sev))
        sec += b"".join(bar_parts) + b"".join(solo_parts)
        body += struct.pack("<I", len(sec)) + sec
    todas = [x for nv in pj["niveles"] for n in ORDER for x in nv[n]["gemas"]]
    end_ms = C.tm_ms(tm, max(x["t"] + max(x["len"], C.SHORT_TICKS) for x in todas) + 1920)
    return hdr + body, avisos, end_ms


def mapa_tiempo(pj):
    """Para el editor: tramos de tempo [[tick480, ms, ms_por_tick]] y compases [[tick inicio, tick fin]]."""
    tm = C.TempoMap(pj["sync"], pj["res"])
    _, _, _, bars = C.build_maps(tm, pj["end_tick"])
    tempo = []
    for t, bpm in tm.pts:
        tk = tm.tick_out(t)
        tempo.append([tk, C.tm_ms(tm, tk), 60000.0 / (bpm / 1000.0) / 480.0])
    return {"tempo": tempo, "compases": [[int(a), int(b)] for a, b in bars]}


if __name__ == "__main__":
    pj = json.load(open(sys.argv[1], encoding="utf-8"))
    data, avisos, end_ms = compilar(pj)
    open(sys.argv[2], "wb").write(data)
    for a in avisos:
        print("AVISO", a)
    print(f"escrito {sys.argv[2]}: {len(data)} B; final de la partitura {end_ms / 1000:.2f} s")
