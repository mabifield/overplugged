"""Descarga de customs entre dos PPSSPP. desctest.py <salida>"""
import sys, os, time, zlib, hashlib, shutil, subprocess
B = r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"
OUTD = sys.argv[1]
exec(open(B + r"\comun.py", encoding="utf-8").read())          # clase C, until, log… (oculto y mudo)
M1 = B + r"\p1\memstick\PSP\GAME\ULES01243\MUSIC"
M2 = B + r"\p2\memstick\PSP\GAME\ULES01243\MUSIC"
H = lambda n: zlib.crc32(n.encode())


def md(d):
    try:
        h = hashlib.md5()
        for f in sorted(os.listdir(d)): h.update(f.encode()); h.update(open(d + "\\" + f, 'rb').read())
        return h.hexdigest()[:10]
    except FileNotFoundError: return None          # no está, o el plugin la está cambiando de nombre ahora mismo


def ls(): return [x for x in os.listdir(M2) if x.startswith(("TMP_", "COPIA_")) or x in ("ZROSE", "ZWELCOMETOTHEFAMILY")]


def check(ok, what): log(("BIEN  " if ok else "FALLO ") + what)


def boot():
    global a, b, cs
    a = C(1); time.sleep(3); b = C(2); cs = [a, b]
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


def kill():
    for c in cs: c.p.kill()
    time.sleep(2)


def link():
    a.cmd(4, 1); time.sleep(1); b.cmd(4, 2)
    until(lambda: all(c.st()['phase'] == 'PICK' for c in cs), 60, "enlazados")


def pick(name, first=True):
    a.cmd(12, H(name))
    # desde 2026-12-10 el anfitrión con sesión entra solo en PARTIDA RÁPIDA
    until(lambda: a.st()['top'] in ("QuickPlaySelect", "Difficulty"), 30, "lista"); time.sleep(3)
    if a.st()['top'] == "QuickPlaySelect":
        a.press("cross"); until(lambda: a.st()['top'] == "Difficulty", 15, "dificultad"); time.sleep(1)
    a.press("cross"); until(lambda: all(c.st()['phase'] == 'SETUP' for c in cs), 10, "reparto " + name); time.sleep(3)


def go(): a.press("start"); time.sleep(.4); a.press("cross")


def play(secs=8):
    go(); until(lambda: all(c.st()['phase'] == 'PLAY' for c in cs), 120, "en marcha")
    for c in cs: c.w(0x08b7d808, c.d.u32(0x08b7d808) | 1 | 0x2000)
    time.sleep(secs)
    log("puntos", [c.game()['score'] for c in cs], "fin", [c.game()['fin'] for c in cs])
    for c in cs: c.w(0x08b7d80c, 1)
    time.sleep(6)
    for _ in range(14):
        if all(c.st()['phase'] == 'PICK' for c in cs): break
        for c in cs:
            if c.st()['phase'] != 'PICK': c.press("cross")
        time.sleep(3)
    check(all(c.st()['phase'] == 'PICK' for c in cs), "vuelta a elegir canción")


W, R = "ZWELCOMETOTHEFAMILY", "ZROSE"
hostW, hostR, ownR = md(M1 + "\\" + W), md(M1 + "\\" + R), md(M2 + "\\" + R)
log("antes", ls(), hostW, hostR, ownR)
assert W not in ls() and ownR != hostR
try:
    boot(); link()
    # 1) cancelar a medias
    pick(W); a.cmd(30, 4); go(); time.sleep(1.2)
    for c in cs: c.shot("barra")
    b.press("circle"); time.sleep(4)
    check(not any(x.startswith("TMP_") for x in ls()) and W not in ls(), f"cancelar no deja restos {ls()}")
    # 2) que falta, perdiendo 1 de cada 10
    a.cmd(30, 10); go()
    until(lambda: md(M2 + "\\" + W) == hostW, 90, "recibida identica (10% perdidas)"); time.sleep(3)
    for c in cs: c.shot("recibida")
    a.cmd(30, 0); play()
    # 3) versión distinta, con el invitado ya en la lista
    pick(R); go(); time.sleep(2); b.shot("distinta"); b.press("cross")
    until(lambda: md(M2 + "\\" + R) == hostR, 60, "version del anfitrion puesta"); time.sleep(3)
    check(md(M2 + "\\COPIA_" + R) == ownR, "la suya está a salvo en COPIA_")
    play()
    # 4) salir: preguntar
    a.cmd(6); time.sleep(1); b.cmd(6); until(lambda: b.st()['phase'] == 'KEEP', 10, "pregunta"); time.sleep(6)
    b.shot("pregunta"); log(b.st()['top'])
    # 5) apagar sin contestar y volver: tiene que preguntar otra vez
    kill(); log("tras apagon", ls()); boot()
    until(lambda: b.st()['phase'] == 'KEEP', 15, "pregunta tras apagon"); time.sleep(1); b.shot("pregunta2")
    b.press("cross")                    # 1.ª (WTTF): borrar
    time.sleep(.5); b.shot("pregunta3"); b.press("start"); time.sleep(.4); b.press("cross"); time.sleep(5)
    log(b.st()['phase'], ls())
    check(W not in ls(), "WTTF borrada"); check(md(M2 + "\\" + R) == ownR, "ROSE es otra vez la suya"); check("COPIA_" + R not in ls(), "sin copias sueltas")
    b.shot("despues")
    # 6) volver a pedirla en la misma sesión y quedársela
    link(); pick(W); go(); until(lambda: md(M2 + "\\" + W) == hostW, 60, "recibida otra vez"); time.sleep(3); play(4)
    a.press("cross"); time.sleep(2)
    # 7) sustituir
    pick(R)
    of = lambda: open(B + r"\p1\memstick\PSP\PLUGINS\rbmulti\log.txt", encoding="utf-8", errors="replace").read().count("ofrezco")
    n0 = of(); go(); time.sleep(1)
    for _ in range(10):                 # × no hace nada mientras pone «Comprobando la canción…»: se repite hasta que la ofrece
        if of() > n0: break
        a.press("cross"); time.sleep(1.5)
    log("ofrecida", of() - n0); time.sleep(1); b.press("cross"); until(lambda: md(M2 + "\\" + R) == hostR, 60, "ROSE del anfitrion"); time.sleep(3)
    a.press("circle"); time.sleep(2); a.cmd(6); time.sleep(1); b.cmd(6)
    until(lambda: b.st()['phase'] in ('KEEP',), 15, "pregunta"); time.sleep(6)
    b.press("down"); b.press("cross"); b.press("start"); time.sleep(.4); b.press("cross"); time.sleep(1); b.shot("confirmar"); b.press("cross"); time.sleep(5)
    check(md(M2 + "\\" + W) == hostW, "WTTF se queda"); check(md(M2 + "\\" + R) == hostR and "COPIA_" + R not in ls(), "ROSE sustituida")
    log(b.st()['phase'], ls())
    # 8) apagón del invitado a medias
    time.sleep(1); link(); shutil.rmtree(M2 + "\\" + W); pick(W); a.cmd(30, 4); go(); time.sleep(1.5); log("a medias", ls()); b.p.kill(); time.sleep(8)
    log("anfitrion", a.st()['phase'])
    kill(); boot(); log(ls()); check(not any(x.startswith("TMP_") for x in ls()), "restos del corte limpiados")
    check(b.st()['phase'] == 'OFF', "no pregunta de más")
finally:
    kill()
    for x in (W,):
        if os.path.isdir(M2 + "\\" + x): shutil.rmtree(M2 + "\\" + x)
    # deja la ROSE distinta como estaba
    S = r"E:\Claude Code\RockBandModded\CUSTOMS\lab\ppsspp\memstick\PSP\GAME\ULES01243\MUSIC"
    shutil.copy2(S + r"\ZNANA2\ZNANA2.rbu", M2 + r"\ZROSE\ZROSE.rbu")
    log("final", ls())
