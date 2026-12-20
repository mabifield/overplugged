"""Fila nativa MULTIJUGADOR en el menú principal (en lugar de la tienda). menutest.py <salida>"""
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
    # 1) ○ dentro de nuestro menú vuelve al menú principal sin abrir la tienda
    a.press("up"); time.sleep(1); a.shot("fila")
    a.press("cross"); time.sleep(1.5)
    check(a.st()['phase'] == 'MENU', "× en MULTIJUGADOR abre el menú del multijugador (P1)"); a.shot("multi")
    time.sleep(2); check(a.st()['top'] == "MainMenu", "la tienda no se abre (top sigue MainMenu): " + a.st()['top'])
    a.press("circle"); time.sleep(1.5)
    check(a.st()['phase'] == 'OFF' and a.st()['top'] == "MainMenu", "○ vuelve al menú principal")
    a.shot("vuelta")
    # 2) otra fila sigue funcionando normal: Partida rápida
    a.press("down"); time.sleep(1); a.press("cross"); time.sleep(4)
    check(a.st()['top'] == "QuickPlaySelect", "PARTIDA RÁPIDA sigue igual: " + a.st()['top'])
    a.press("circle"); time.sleep(4)
    for k in range(5):
        if a.st()['top'] == "MainMenu": break
        a.press("circle"); time.sleep(3)
    check(a.st()['top'] == "MainMenu", "de vuelta al menú principal")
    # 2b) crear partida y cancelar con ○ mientras busca: vuelve al menú principal (no a la portada)
    a.press("up"); time.sleep(1); a.press("cross"); time.sleep(1.5); a.press("cross"); time.sleep(2)
    check(a.st()['phase'] == 'LINK', "crear partida -> buscando compañero")
    a.press("circle"); time.sleep(2)
    check(a.st()['phase'] == 'OFF' and a.st()['top'] == "MainMenu", "○ cancela y se queda en el menú principal: " + a.st()['top'])
    a.shot("cancelado")
    a.press("down"); time.sleep(1)       # la fila vuelve a PARTIDA RÁPIDA para el paso 3
    # 3) enlazar: P1 anfitrión, P2 invitado, los dos por la fila nativa
    a.press("up"); time.sleep(1); a.press("cross"); time.sleep(1.5); a.press("cross")
    time.sleep(1)
    b.press("up"); time.sleep(1); b.press("cross"); time.sleep(1.5); b.press("down"); time.sleep(.5); b.press("cross")
    until(lambda: all(c.st()['phase'] == 'PICK' for c in cs), 60, "enlazados por la fila nativa")
    for c in cs: c.shot("enlazados")
    check(True, "enlace hecho")
    # 4) el anfitrión entra solo en PARTIDA RÁPIDA y no puede salir con ○ ni abrir la lista con △
    until(lambda: a.st()['top'] == "QuickPlaySelect", 20, "anfitrión llevado a PARTIDA RÁPIDA")
    time.sleep(3)
    for btn in ("circle", "triangle", "circle"):
        a.press(btn); time.sleep(2)
        check(a.st()['top'] == "QuickPlaySelect" and a.st()['phase'] == 'PICK', f"{btn} no saca de la lista: {a.st()['top']}")
    a.shot("lista_bloqueada")
    # 5) jugar una canción, forzar el final y volver los dos solos a elegir

    a.press("down"); time.sleep(1); a.press("down"); time.sleep(1); a.press("down"); time.sleep(1)
    a.press("cross"); until(lambda: a.st()['top'] == "Difficulty", 15, "dificultad"); time.sleep(1)
    a.press("cross"); until(lambda: all(c.st()['phase'] == 'SETUP' for c in cs), 10, "reparto"); time.sleep(2)
    a.press("start"); time.sleep(.4); a.press("cross")
    for k in range(6):                     # si hubo que enviar la canción, hay que volver a pulsar ¡A TOCAR!
        time.sleep(8)
        if a.st()['phase'] != 'SETUP': break
        a.press("cross")
    until(lambda: all(c.st()['phase'] == 'PLAY' for c in cs), 120, "en marcha")
    for c in cs: c.w(0x08b7d808, c.d.u32(0x08b7d808) | 1 | 0x2000)
    time.sleep(6)
    for c in cs: c.w(0x08b7d80c, 1)
    seen = set()
    e = time.time() + 90
    while time.time() < e and not all(c.st()['phase'] == 'PICK' for c in cs):
        for c in cs:
            t = c.st()['top']; seen.add((c.n, t))
            if t == "Success": c.press("cross")
        time.sleep(1.5)
    log("pantallas vistas", sorted(seen))
    for c in cs: c.shot("tras_cancion")
    check(all(c.st()['phase'] == 'PICK' for c in cs), "los dos vuelven a elegir canción sin tocar REPETIR/ABANDONAR")
    time.sleep(4)
    check(a.st()['top'] == "QuickPlaySelect", "anfitrión otra vez en la lista: " + a.st()['top'])
finally:
    time.sleep(1)
    for c in cs: c.p.kill()
    time.sleep(2)                                # no dejar la canción de prueba recibida y pendiente en P2
    for x in os.listdir(M2):
        if x == "ZFINCORTA" or x.startswith("TMP_"): shutil.rmtree(M2 + "\\" + x)
    open(B + r"\p2\memstick\PSP\PLUGINS\rbmulti\recibidas.bin", "wb").write(b"RCV1" + bytes(4))
