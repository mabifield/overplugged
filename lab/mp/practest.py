"""MODO PRÁCTICA dentro de rbmulti (una consola, P1). practest.py <salida> [n_cancion_en_lista]
Partida rápida → canción → fallar (energía a 0, sin «sin fallos») → ENTRENAMIENTO → panel → empezar → salto al tramo →
vuelta al llegar al final → SELECT (panel) → ○ seguir → SELECT → START salir."""
import sys, time, struct
B = r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"
src = open(B + r"\mptest.py", encoding="utf-8").read()
OUTD = sys.argv[1]; NDOWN = int(sys.argv[2]) if len(sys.argv) > 2 else 0
sys.argv = ["x", OUTD, "0", "0"]
exec(src[:src.index("a=C(1);")])
PR = ["OFF", "RESTART", "WAIT", "SKIP", "PLAY"]
def check(ok, what): log(("BIEN  " if ok else "FALLO ") + what); return ok
def pr(c):
    v = struct.unpack("<6i", c.d.read(c.base + 180, 24))
    return dict(st=PR[v[0]] if 0 <= v[0] < 5 else v[0], a=v[1], b=v[2], loops=v[3], ui=v[4], last=v[5])
def secs(c):
    p = c.d.u32(0x08B7E034)
    return c.d.u32(p + 0x32c) / 44100 if 0x08800000 <= p < 0x0a000000 else -1
fl0 = struct.unpack("<I", struct.pack("<f", 0.0))[0]
a = C(1); cs = [a]
try:
    a.conn(); time.sleep(8); a.press("cross"); time.sleep(12); a.find()
    for k in range(20):
        if a.st()['top'] == "MainMenu": break
        a.press("cross"); time.sleep(3)
    a.press("cross"); until(lambda: a.st()['top'] == "QuickPlaySelect", 20, "lista"); time.sleep(3)
    WANT = os.environ.get("SONG", "")
    def cur_song():
        p = a.d.u32(0x08B7B960); h = a.d.u32(p + 4 * a.d.u32(p + 0x198)); t = a.d.u32(0x08C0B8DC)
        for i in range(min(a.d.u32(t + 0x30), 400)):
            if a.d.u32(t + 0x34 + i * 0x114) == h: return a.d.read(a.d.u32(t + 0x3C + i * 0x114), 32).split(b"\0")[0].decode("latin1")
        return "?"
    for _ in range(NDOWN): a.press("down"); time.sleep(.4)
    a.press("cross"); until(lambda: a.st()['top'] == "Difficulty", 15, "dificultad"); time.sleep(1)
    if WANT:                                    # como el anfitrión del multijugador: la canción se fija en la lista del juego
        t = a.d.u32(0x08C0B8DC); names = {}
        for i in range(min(a.d.u32(t + 0x30), 400)):
            names[a.d.read(a.d.u32(t + 0x3C + i * 0x114), 32).split(b"\0")[0].decode("latin1").lower()] = a.d.u32(t + 0x34 + i * 0x114)
        h = names.get(WANT.lower()); log("canciones con z:", [n for n in names if n.startswith("z")])
        assert h, "no encuentro " + WANT
        p = a.d.u32(0x08B7B960); a.w(p, h); a.w(p + 0x190, 1); a.w(p + 0x198, 0)
    log("cancion", cur_song())
    a.press("cross"); until(lambda: a.st()['top'] == "HUD", 60, "canción en marcha")
    a.w(0x08B7D808, a.d.u32(0x08B7D808) & ~0x2000)                 # que se pueda fallar
    until(lambda: secs(a) > 40, 90, "40 s de canción")
    a.shot("01_cancion")
    g = a.d.u32(0x08b7d828)
    for k in range(600):                                           # energía a 0 hasta que el juego da la canción por fallada
        for i in range(4): a.w(g + 0xd0 + i * 0x130, 0)
        if a.d.u32(g + 0x664) & 0x200 and any(a.d.u32(g + 0xb8 + i * 0x130) == 1 for i in range(4)): log("fallada en", round(secs(a), 1)); break
        time.sleep(.1)
    until(lambda: a.st()['top'] == "Failed_QP", 45, "pantalla de canción fallada"); time.sleep(3)
    log("practica", pr(a)); a.shot("02_fallada")
    def txt(c):
        o = c.d.u32(0x08B88F0C); t = c.d.u32(o + 4 * c.d.u32(0x08B88F98)); return c.d.read(c.d.u32(t + 0x1CB * 4), 16).split(b"\0")[0].decode("utf-8")
    check(txt(a) == "ENTRENAMIENTO", "la tabla de textos no se toca: " + txt(a))
    check(pr(a)['last'] > 35, f"segundo del fallo recordado: {pr(a)['last']}")
    a.press("down"); time.sleep(1); a.press("cross"); time.sleep(1.5)
    check(pr(a)['ui'] == 1, "× en ENTRENAMIENTO abre el panel de práctica")
    check(a.st()['top'] == "Failed_QP", "el juego no ha abierto el tutorial: " + a.st()['top'])
    time.sleep(1); a.shot("03_panel")
    a.press("right"); time.sleep(.4); a.press("up"); time.sleep(.4); a.shot("04_panel_cambiado")
    p0 = pr(a)
    a.press("cross")
    t0 = time.time(); seen = []
    while time.time() - t0 < 40:
        p = pr(a)
        if not seen or seen[-1] != p['st']: seen.append(p['st']); log("estado", p, "seg", round(secs(a), 1), a.st()['top'])
        if p['st'] == "RESTART" and time.time() - t0 > 1.5 and "c" not in globals(): pass
        if p['st'] == "PLAY": break
        if p['st'] in ("WAIT", "SKIP") and len(seen) <= 3: a.shot("05_cortina")
        time.sleep(.25)
    p = pr(a); s = secs(a)
    log("tramo", p['a'], p['b'], "seg", round(s, 1))
    check(p['st'] == "PLAY", "práctica en marcha tras el salto")
    check(p['a'] - 4.5 <= s <= p['a'] + 2, f"la canción va justo antes del tramo ({s:.1f} s, A={p['a']})")
    time.sleep(2); a.shot("06_practicando")
    check(a.d.u32(0x08B7D808) & 0x2000 != 0, "sin fallos puesto durante la práctica")
    # vuelta
    until(lambda: pr(a)['loops'] >= 1, p['b'] - p['a'] + 30, "primera vuelta")
    until(lambda: pr(a)['st'] == "PLAY", 30, "de nuevo tocando")
    s = secs(a); check(p['a'] - 4.5 <= s <= p['a'] + 2, f"vuelve al principio del tramo ({s:.1f} s)")
    # SELECT → panel → ○ seguir
    time.sleep(2); a.press("select"); time.sleep(1)
    check(pr(a)['ui'] == 1, "SELECT abre el panel durante la práctica"); a.shot("07_panel_en_cancion")
    check(a.st()['top'] == "HUD", "SELECT no ha llegado al juego: " + a.st()['top'])
    a.press("circle"); time.sleep(1)
    check(pr(a)['ui'] == 0 and pr(a)['st'] == "PLAY", "○ cierra el panel y sigue la práctica")
    check(a.st()['top'] == "HUD", "○ no ha llegado al juego: " + a.st()['top'])
    # SELECT → START salir
    a.press("select"); time.sleep(1); a.press("start"); time.sleep(1.5)
    check(pr(a)['st'] == "OFF", "START en el panel sale de la práctica")
    check(a.st()['top'] == "HUD", "START no ha pausado el juego: " + a.st()['top'])
    check(a.d.u32(0x08B7D808) & 0x2000 == 0, "sin fallos devuelto como estaba")
    a.shot("08_fuera")
    # salir de la canción (pausa → ABANDONAR → SÍ) y volver al menú principal: el texto vuelve a ser ENTRENAMIENTO
    a.press("start"); time.sleep(1.5)
    for _ in range(6): a.press("down"); time.sleep(.3)
    a.press("cross"); time.sleep(1.5); a.press("up"); time.sleep(.5); a.press("cross")
    until(lambda: not a.st()['top'] in ("HUD", "PauseMenu", "ConfirmationPopup"), 30, "fuera de la canción")
    for k in range(10):
        if a.st()['top'] == "MainMenu": break
        a.press("circle"); time.sleep(3)
    time.sleep(2); a.shot("09_menu")
    check(a.st()['top'] == "MainMenu", "de vuelta al menú principal: " + a.st()['top'])
    check(txt(a) == "ENTRENAMIENTO", "el texto vuelve a ser ENTRENAMIENTO: " + txt(a))
finally:
    time.sleep(1)
    if not os.environ.get("KEEP"): a.p.kill()
