"""Falla SOLO el anfitrión (como en la Deck real); el invitado toca bien. fallo1.py <salida> bot|suelta|antes|nobot
bot = invitado con piloto siempre; suelta = lo suelta ~1 s tras fallar; nobot = energía a 1 a mano."""
import sys, time, struct, zlib
B = r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"
src = open(B + r"\mptest.py", encoding="utf-8").read()
OUTD, MODO = sys.argv[1:3]
sys.argv = ["x", OUTD, "0", "0"]
exec(src[:src.index("a=C(1);")]); PH.append("KEEP")
FB = lambda v: struct.unpack("<I", struct.pack("<f", v))[0]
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
    a.cmd(4, 1); time.sleep(1); b.cmd(4, 2)
    until(lambda: all(c.st()['phase'] == 'PICK' for c in cs), 60, "enlazados")
    a.cmd(12, zlib.crc32(b"ZROSEPRECISA")); until(lambda: a.st()['top'] == "QuickPlaySelect", 30, "lista"); time.sleep(3)
    a.press("cross"); until(lambda: a.st()['top'] == "Difficulty", 15, "dificultad"); time.sleep(1)
    for _ in range(3): a.press("down"); time.sleep(.3)
    a.press("cross"); until(lambda: all(c.st()['phase'] == 'SETUP' for c in cs), 10, "reparto"); time.sleep(3)
    a.cmd(23, 0); time.sleep(1); a.press("start"); time.sleep(.5); a.press("cross")
    until(lambda: all(c.st()['phase'] == 'PLAY' for c in cs), 120, "en marcha")
    t1 = time.time(); ant = None; n = 0; tfa = None
    while time.time() - t1 < 110:
        for c in cs:
            s = c.st(); g = c.d.u32(0x08b7d828)
            if s['phase'] != 'PLAY' or not 0x08800000 <= g < 0x0c000000: continue
            f = c.d.u32(g + 0x664)
            if c is a:
                if time.time() - t1 > 8:
                    for i in (2, 3): c.w(g + 0xd0 + i * 0x130, FB(0.0))
                elif not f & 0x200:
                    for i in (2, 3): c.w(g + 0xd0 + i * 0x130, FB(1.0))
            elif MODO == "nobot":
                if not f & 0x200:
                    for i in (0, 1): c.w(g + 0xd0 + i * 0x130, FB(1.0))
            elif MODO == "antes":            # lo que hace invitado_pc.py: sin piloto mientras haya una pista caída
                caida = f & 0x200 or any(c.d.u32(g + 0xb8 + i * 0x130) for i in range(4))
                cfg = c.d.u32(0x08b7d808); c.w(0x08b7d808, cfg & ~1 if caida else cfg | 1)
                if caida and not f & 0x200:
                    for i in (0, 1): c.w(g + 0xd0 + i * 0x130, FB(1.0))
            elif f & 0x200 and MODO == "suelta":
                tfa = tfa or time.time()
                if time.time() - tfa > 1: c.w(0x08b7d808, c.d.u32(0x08b7d808) & ~1)
            else: c.w(0x08b7d808, c.d.u32(0x08b7d808) | 1)
        k = tuple((c.st()['phase'], c.st()['top']) for c in cs)
        if k != ant:
            ant = k; n += 1; log("P1", k[0], "| P2", k[1])
            for c in cs: c.shot(f"{n:02d}")
        time.sleep(.2)
finally:
    for c in cs: c.p.kill()
    for x in (1, 2):
        L = open(B + rf"\p{x}\memstick\PSP\PLUGINS\rbmulti\log.txt", encoding="utf-8", errors="replace").read().splitlines()
        log(f"P{x}:\n" + "\n".join(l for l in L if "mp:" in l)[-900:])
