"""Enlace de dos jugadores entrando por la pantalla nativa (Options con las filas del multijugador). nativo_enlace.py <salida>"""
import sys, time
B = r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"
src = open(B + r"\mptest.py", encoding="utf-8").read()
OUTD = sys.argv[1]
sys.argv = ["x", OUTD, "0", "0"]
exec(src[:src.index("a=C(1);")])
PH.append('KEEP')
def check(ok, what): log(("BIEN  " if ok else "FALLO ") + what); return ok
import os, shutil
M2 = B + r"\p2\memstick\PSP\GAME\ULES01243\MUSIC"
for x in os.listdir(M2):                    # la canción de prueba solo la tiene P1 (se envía en el paso 5)
    if x == "ZFINCORTA" or x.startswith("TMP_"): shutil.rmtree(M2 + "\\" + x)
open(B + r"\p2\memstick\PSP\PLUGINS\rbmulti\recibidas.bin", "wb").write(b"RCV1" + bytes(4))
a = C(1); time.sleep(3); b = C(2); cs = [a, b]
try:
    for c in cs: c.conn()
    time.sleep(8)
    for c in cs: c.press("cross")
    time.sleep(12)
    for c in cs: c.find()
    for k in range(20):
        ts = [c.st()['top'] for c in cs]
        if all(t == "MainMenu" for t in ts): break
        for c, t in zip(cs, ts):
            if t != "MainMenu": c.press("cross")
        time.sleep(3)
    time.sleep(2)
    for c in cs: c.shot("menu")
    # texto de la tabla
    o = a.d.u32(0x08B88F0C); t = a.d.u32(o + 4 * a.d.u32(0x08B88F98)); p = a.d.u32(t + 0x1CE * 4)
    check(a.d.read(p, 12) == b"MULTIJUGADOR", "tabla de textos: ranura 0x1CE = MULTIJUGADOR")
    # 1) P1 anfitrión: MULTIJUGADOR (arriba desde PARTIDA RÁPIDA da la vuelta a la fila 5) -> CREAR PARTIDA
    a.press("up"); time.sleep(1); a.press("cross"); time.sleep(2.5)
    check(a.st()['top'] == "Options", "P1: × en MULTIJUGADOR abre la pantalla nativa: " + a.st()['top']); a.shot("p1_nativa")
    a.press("cross"); time.sleep(1.5)
    # 2) P2 invitado: MULTIJUGADOR -> UNIRSE A UNA PARTIDA
    b.press("up"); time.sleep(1); b.press("cross"); time.sleep(2.5)
    check(b.st()['top'] == "Options", "P2: × en MULTIJUGADOR abre la pantalla nativa: " + b.st()['top']); b.shot("p2_nativa")
    b.press("down"); time.sleep(.6); b.press("cross")
    until(lambda: all(c.st()['phase'] == 'PICK' for c in cs), 60, "enlazados por la pantalla nativa")
    check(True, "enlace hecho")
    until(lambda: a.st()['top'] == "QuickPlaySelect", 25, "anfitrión llevado a PARTIDA RÁPIDA")
    time.sleep(3)
    for c in cs: c.shot("tras_enlace")
    log("tops", [c.st()['top'] for c in cs], "fases", [c.st()['phase'] for c in cs])
finally:
    for c in cs:
        try: c.p.kill()
        except Exception: pass
    for n in (1, 2):
        L = open(B + rf"\p{n}\memstick\PSP\PLUGINS\rbmulti\log.txt", encoding="utf-8", errors="replace").read().splitlines()
        log(f"P{n}:\n" + "\n".join(l for l in L if "menu:" in l)[-1500:])
