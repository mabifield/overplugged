"""1.1: solos en VERSUS. Quien tiene el solo lo toca; el otro sigue con sus notas y sumando. En COOP, como siempre.
solotest.py <salida>     (oculto y mudo: usa el escritorio y los ajustes de contra_pc.py)"""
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
    tc = lambda c: struct.unpack("<f", c.d.read(c.d.u32(0x08b7d828) + 0x658, 4))[0] / 1000
    t = time.time()
    while solo(due) != PISTA and tc(due) < 114 and time.time() - t < 240: time.sleep(.3)
    log(nom, f"canción en {tc(due):.1f}/{tc(otro):.1f} s tras {time.time() - t:.0f} s reales")
    hasta(lambda: solo(due) == PISTA, 1, nom + ": el dueño entra en su solo"); time.sleep(1.5); t = time.time(); p = []; f = []; k = 0
    if caos: a.cmd(18, 10, 3, 5000)
    while time.time() - t < 45 and solo(due) == PISTA:
        p.append([ve(due)["own"], ve(otro)["own"]]); f.append(solo(otro)); k += 1
        if k == 8: [c.shot(nom) for c in cs]
        time.sleep(.5)
    log(nom, f"{time.time() - t:.0f} s de solo · puntos dueño/otro {p[0]} -> {p[-1]} · otro con solo {sum(x >= 0 for x in f)}/{len(f)}")
    quieto = m = 0
    for i in range(1, len(p)): m = 0 if p[i][1] != p[i - 1][1] else m + 1; quieto = max(quieto, m)
    if not duelo: check(p[-1][0] > p[0][0], nom + f": el dueño suma en su solo {p[0][0]} -> {p[-1][0]}")
    if caos: check(max(solo(c) for c in cs) == -1 and "intercambio" not in "", nom + ": al cambiar la guitarra de manos no queda nadie parado"); time.sleep(4); n = [ve(c)["own"] for c in (due, otro)]; check(n[0] > p[-1][0] and n[1] > p[-1][1], nom + f": los dos suman tras el cambio {n}")
    elif versus and not duelo:
        check(max(f) == -1, nom + ": el otro no entra en ningún solo"); check(p[-1][1] > p[0][1] * 1.05, nom + f": el otro sigue sumando (parón máximo {quieto / 2:.1f} s)")
    else: check(min(f) == PISTA, nom + ": los dos ven el solo, como siempre")
    time.sleep(6); q = [ve(c)["own"] for c in (due, otro)]; check(q[0] > p[-1][0] and fases() == ["PLAY"] * 2, nom + f": al acabar siguen los dos {q}")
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
