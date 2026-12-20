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
    a.press("up"); time.sleep(1); a.press("cross"); time.sleep(1.5); a.press("cross"); time.sleep(1)
    b.press("up"); time.sleep(1); b.press("cross"); time.sleep(1.5); b.press("down"); time.sleep(.5); b.press("cross")
    until(lambda: all(c.st()['phase'] == 'PICK' for c in cs), 60, "enlazados")
    until(lambda: a.st()['top'] == "QuickPlaySelect", 20, "lista"); time.sleep(3)
    for _ in range(3): a.press("down"); time.sleep(1)
    a.press("cross"); until(lambda: a.st()['top'] == "Difficulty", 15, "dificultad"); time.sleep(1)
    a.press("cross"); until(lambda: all(c.st()['phase'] == 'SETUP' for c in cs), 10, "reparto"); time.sleep(2)
    for _ in range(6): a.press("down"); time.sleep(.3)
    a.press("right"); time.sleep(1); a.shot("sinfallo_off")
    a.press("start"); time.sleep(.4); a.press("cross")
    for k in range(6):
        time.sleep(8)
        if a.st()['phase'] != 'SETUP': break
        a.press("cross")
    until(lambda: all(c.st()['phase'] == 'PLAY' for c in cs), 120, "en marcha")
    import struct
    zero = struct.unpack("<I", struct.pack("<f", 0.0))[0]
    tf = {}; ok8 = set(); seen = set(); e = time.time() + 120
    while time.time() < e and not all(c.st()['phase'] == 'PICK' for c in cs):
        for c in cs:
            st = c.st(); seen.add((c.n, st['top'], st['phase']))
            g = c.d.u32(0x08b7d828)
            if st['phase'] == 'PLAY' and 0x08800000 <= g < 0x0c000000:
                for i in range(4): c.w(g + 0xd0 + i * 0x130, zero)
            if st['top'] == "Success": c.press("cross")
            if st['top'] == "Failed_QP" and st['phase'] == 'END':     # el resumen se queda hasta que se cierra con ×
                tf.setdefault(c.n, time.time())
                if time.time() - tf[c.n] > 8:
                    if c.n not in ok8: ok8.add(c.n); c.shot("fallada")
                    c.press("cross")
        time.sleep(1)
    log("vistas", sorted(seen))
    check(ok8 == {1, 2}, f"el resumen aguanta 8 s en los dos: {ok8}")
    for c in cs: c.shot("tras_fallo")
    check(all(c.st()['phase'] == 'PICK' for c in cs), "tras fallar, los dos vuelven a elegir canción")
    time.sleep(4); check(a.st()['top'] == "QuickPlaySelect", "anfitrión en la lista: " + a.st()['top'])
finally:
    time.sleep(1)
    for c in cs: c.p.kill()
    time.sleep(2)                                # no dejar la canción de prueba recibida y pendiente en P2
    for x in os.listdir(M2):
        if x == "ZFINCORTA" or x.startswith("TMP_"): shutil.rmtree(M2 + "\\" + x)
    open(B + r"\p2\memstick\PSP\PLUGINS\rbmulti\recibidas.bin", "wb").write(b"RCV1" + bytes(4))
