"""1.1: solos en VERSUS. Quien tiene el solo lo toca; el otro sigue con sus notas y sumando. En COOP, como siempre.
manotest.py <salida>     (oculto y mudo: usa el escritorio y los ajustes de contra_pc.py)"""
import os, sys, ctypes; OUTD = sys.argv[1]; os.environ["RBU_PRUEBA"] = "1"
import contra_pc as Q
Q.prepara(); _d = Q.u.CreateDesktopW("rbu_rival", None, None, 0, 0x10000000, None); Q.u.SetThreadDesktop.argtypes = [ctypes.c_void_p]; Q.u.SetThreadDesktop(_d)
exec(open(os.path.join(Q.B, "comun.py"), encoding="utf-8").read())
launch = Q.Oculto; import zlib; SONG = zlib.crc32(b"ZLUXTERNA"); PISTA = 2      # solo de guitarra a ~70 s; batería y bajo siguen con notas
cs = []
def hasta(f, s, q):
    e = time.time() + s
    while time.time() < e:
        if f(): return check(True, q)
        time.sleep(.1)
    [c.shot("fallo") for c in cs]; check(False, q + f" {fases()} {[top(c) for c in cs]}"); raise SystemExit(1)
fases = lambda: [c.st()["phase"] for c in cs]
def ve(c): return dict(zip(("versus", "own", "peer"), struct.unpack("<3I", c.d.read(c.base + 204, 12))))
def solo(c): g = c.d.u32(0x08b7d828); return (c.d.u32(g + 0x678) if c.d.u32(g + 0x664) & 0x10 else -1) if ok_(g) else -1
def ronda(nom, versus, mask, duelo=0, caos=0):
    a, b = cs; a.cmd(12, SONG); hasta(lambda: top(a) in ("QuickPlaySelect", "Difficulty"), 40, "lista"); time.sleep(3)
    if top(a) == "QuickPlaySelect": a.press("cross"); hasta(lambda: top(a) == "Difficulty", 15, "dificultad"); time.sleep(1)
    for _ in range(3): a.press("down"); time.sleep(.3)
    a.press("cross"); hasta(lambda: fases() == ["SETUP"] * 2, 10, "reparto"); time.sleep(2.5)
    a.cmd(15, mask); a.cmd(32, versus); a.cmd(13, duelo); time.sleep(1); check([ve(c)["versus"] for c in cs] == [versus] * 2, nom + ": modo en los dos")
    if versus and mask == 12 and not duelo and not caos:
        for _ in range(4): a.press("down")
        time.sleep(.5); a.shot("reparto_solos")
    a.press("start"); time.sleep(.5); a.press("cross"); hasta(lambda: fases() == ["PLAY"] * 2, 90, "en marcha")
    for c in cs: c.w(0x08b7d808, c.d.u32(0x08b7d808) | 1)
    due, otro = (a, b) if mask >> PISTA & 1 else (b, a)
    import threading
    tc = lambda c: struct.unpack("<f", c.d.read(c.d.u32(0x08b7d828) + 0x658, 4))[0]
    def gemas(c, t):
        r = c.d.u32; sg = r(0x08b7d824); q = r(r(sg + 0xd4) + 4 * t) * 4; o = r(r(r(r(sg + 0xec) + q)) + 4 * t); n = r(o + 0x10); G = c.d.read(r(o + 8), n * 20)
        return [(struct.unpack_from("<f", G, x * 20)[0], G[x * 20 + 14]) for x in range(n)]
    while tc(due) < 92000: time.sleep(1)
    due.w(0x08b7d808, due.d.u32(0x08b7d808) & ~1)                    # desde aquí el dueño toca «a mano»: botones de verdad
    log(nom, "piloto del dueño fuera, t", round(tc(due) / 1000, 1))
    ADE = (eval(os.environ["ADE"]) if "ADE" in os.environ else (45,)); tramos = []
    g0 = due.d.u32(0x08b7d828); act = lambda: (due.d.u32(g0 + 0x65c), due.d.u32(due.d.u32(0x08b7d824) + 0x19c + 0x8c))
    B4 = ((1, "left"), (2, "up"), (4, "triangle"), (8, "circle"))
    G = [q for q in gemas(due, PISTA) if q[0] > 105000]; x = 0; dentro = 0; en = []; ini = None; fin = None; ult = ve(due)["own"], ve(otro)["own"]; pul = 0; ref = time.time(); t0m = tc(due); foto = 0
    # pocas lecturas (frenan el emulador): se lee la hora de la canción cada ~0,8 s y entre medias se cuenta con el reloj
    base, reloj, prox = tc(due), time.perf_counter(), 0
    while True:
        now = time.perf_counter()
        if now > prox and (x >= len(G) or G[x][0] - (base + (now - reloj) * 1000) > 90 or now > prox + 1.5):
            a0 = time.perf_counter(); m = tc(due); reloj = (a0 + time.perf_counter()) / 2; base = m; sl = solo(due); prox = time.perf_counter() + .8
            if base > 138000 or (fin and base > 131500): break
            if sl == PISTA and ini is None: ini = (ve(due)["own"], ve(otro)["own"]); log("entra en el solo", round(base / 1000, 1), "juego/bm", act(), ini)
            if ini and sl != PISTA and fin is None: fin = (ve(due)["own"], ve(otro)["own"]); log("sale del solo", round(base / 1000, 1), fin)
            if sl == PISTA: en.append(act()); tramos.append((round(base), pul, due.d.u32(g0 + 0x6c8)))
        t = base + (time.perf_counter() - reloj) * 1000
        while x < len(G) and G[x][0] < t - 260: x += 1
        if ini and x < len(G) and G[x][0] - t < ADE[int(G[x][0] // 2500) % len(ADE)]:
            bs = [b for m, b in B4 if G[x][1] & m]
            due.d.call("input.buttons.send", buttons={b: True for b in bs}); time.sleep(.04); due.d.call("input.buttons.send", buttons={b: False for b in bs})
            x += 1; pul += 1
        else: time.sleep(.003)
    import collections
    log("ms, pulsadas, aciertos:", tramos)
    log(nom, "pulsadas", pul, "canción dueño/otro", round(tc(due)), round(tc(otro)), "aciertos/total del solo", due.d.u32(g0 + 0x6c8), due.d.u32(g0 + 0x6d0), "pistas (juego, bm) durante el solo", dict(collections.Counter(en)))
    check(bool(en) and sum(e == (PISTA, PISTA) for e in en) > .97 * len(en), nom + ": una persona se queda en su solo")
    check(bool(fin) and fin[0] > ini[0], nom + f": y suma tocándolo {ini} -> {fin}"); check(bool(fin) and fin[1] > ini[1] * 1.05 if versus else True, nom + ": el otro también")
    a.press("start"); hasta(lambda: fases() == ["PAUSE"] * 2 and top(a) == top(b) == "PauseMenu", 8, "pausa"); time.sleep(.6); a.press("up"); time.sleep(.3); a.press("cross"); hasta(lambda: fases() == ["PICK"] * 2, 40, "abandonan")
try:
    for n in (1, 2): cs.append(C(n)); time.sleep(2)
    for c in cs: c.conn()
    time.sleep(8); [c.press("cross") for c in cs]; time.sleep(10); [c.find() for c in cs]
    for _ in range(30):
        E = [c.st() for c in cs]
        if all(s["top"] == "MainMenu" and s["phase"] == "OFF" for s in E): break
        for c, s in zip(cs, E):
            if s["phase"] == "KEEP": c.press("start"); c.press("cross")
            elif s["top"] != "MainMenu": c.press("cross")
        time.sleep(2.5)
    a, b = cs; b.cmd(4, 2); time.sleep(1); a.cmd(4, 1); hasta(lambda: fases() == ["PICK"] * 2, 60, "enlazados"); a.press("cross")
    R = {"1": ("versus_solo_P1", 1, 12), "2": ("versus_solo_P2", 1, 3), "3": ("versus_cambio", 1, 12, 0, 1), "4": ("versus_duelo", 1, 12, 1), "5": ("coop", 0, 12)}
    for k in sys.argv[2:] or R: ronda(*R[k])
finally:
    for n in (1, 2): log(f"P{n}\n" + logs(n, ("solo", "hooks:", "WD"))[-900:])
    cierra(cs); time.sleep(1.5); Q.restaura(); log(f"RESULTADO {sum(RES)}/{len(RES)}")
