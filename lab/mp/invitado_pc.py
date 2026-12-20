"""Invitado automático en este PC para probar el multijugador con una consola real (la Deck crea la partida).
Usa la copia p2: IP real de la red, se une solo, acepta canciones, toca con piloto automático y se vuelve a unir.
invitado_pc.py <carpeta de capturas> [minutos]     (crear «parar.txt» en esa carpeta para cerrarlo)"""
import os, re, struct, sys, time, shutil
B = r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"
OUTD = sys.argv[1]; MINS = float(sys.argv[2]) if len(sys.argv) > 2 else 180
src = open(B + r"\mptest.py", encoding="utf-8").read()
sys.argv = ["x", OUTD, "0", "0"]
exec(src[:src.index("a=C(1);")])
PH.append("KEEP")
INI = B + r"\p2\memstick\PSP\SYSTEM\ppsspp.ini"; BAK = INI + ".lab"
ELF = r"E:\Claude Code\SteamDeck-RockBandMP\rbu-multiplayer-unstable\plugin\rbmulti.elf"


def simbolos():
    d = open(ELF, "rb").read(); r = {}
    off, = struct.unpack_from("<I", d, 32); esz, n = struct.unpack_from("<HH", d, 46)
    S = [struct.unpack_from("<10I", d, off + i * esz) for i in range(n)]
    for s in S:
        if s[1] != 2: continue
        st = S[s[6]][4]
        for o in range(s[4], s[4] + s[5], 16):
            nm, v = struct.unpack_from("<II", d, o); e = d.index(b"\0", st + nm); r[d[st + nm:e].decode()] = v
    return r


def ip(v): return ".".join(str(b) for b in struct.pack("<I", v))


# 127.0.0.1 hace que PPSSPP use direcciones de bucle local; con otro servidor usa la IP real (no se conecta a él)
if not os.path.exists(BAK): shutil.copy2(INI, BAK)
t = open(BAK, encoding="utf-8-sig", newline="").read()
for k, v in dict(NickName="PC", proAdhocServer="socom.cc", EnableAdhocServer="False").items():
    t, c_ = re.subn(rf"(?m)^{k} =[^\r\n]*", f"{k} = {v}", t); assert c_, k
open(INI, "w", encoding="utf-8-sig", newline="").write(t)
SY = simbolos(); STOP = os.path.join(OUTD, "parar.txt")
if os.path.exists(STOP): os.remove(STOP)
b = C(2); cs = [b]
try:
    b.conn(); time.sleep(8); b.press("cross"); time.sleep(12); b.find()
    v = lambda n: b.d.u32(b.base + SY[n] - SY["g_dbg"])
    for _ in range(25):
        if b.st()["top"] == "MainMenu": break
        b.press("cross"); time.sleep(3)
    log("en el menú principal:", b.st()["top"])
    fin = time.time() + MINS * 60; ant = None; tp = 0; ncap = 0; tend = 0
    while time.time() < fin and not os.path.exists(STOP) and b.p.poll() is None:
        s = b.st(); ph = s["phase"]
        clave = (ph, s["top"], s["net"], s["peers"], ip(v("g_net_peer_ip")), v("x_state") & 255)
        if clave != ant:
            log("fase", ph, "|", s["top"], "| red", s["net"], "| compañero", s["peers"], clave[4], "| yo", ip(v("g_net_my_ip")), "| envío", clave[5])
            ant = clave; ncap += 1; b.shot(f"{ncap:03d}_{ph}")
        if ph != "END": tend = 0
        if ph == "OFF" and s["top"] == "MainMenu": log("me uno"); b.cmd(4, 2)
        elif ph == "SETUP" and clave[5] == 1: b.press("cross")                       # «versión distinta»: vale
        elif ph == "PLAY":
            f = b.d.u32(0x08b7d808)
            # Solo piloto automático, NUNCA 0x2000 (sin fallo): el juego dejaría de marcar las pistas caídas del compañero.
            # Con el piloto puesto al fallar, el juego se clava sin sacar Failed_QP: se suelta en cuanto cae una pista y,
            # mientras, se le mantiene la energía a mano (fallo1.py modo «antes»).
            g = b.d.u32(0x08b7d828)
            if 0x08800000 <= g < 0x0c000000:
                fl = b.d.u32(g + 0x664); mias = v("my_mask") & 15
                caida = fl & 0x200 or any(b.d.u32(g + 0xb8 + i * 0x130) for i in range(4))
                nf = f & ~1 if caida else f | 1
                if nf != f: b.w(0x08b7d808, nf); log("suelto el piloto (pista caída)" if caida else "piloto puesto")
                if caida and not fl & 0x200:
                    for i in range(4):
                        if mias >> i & 1: b.w(g + 0xd0 + i * 0x130, 0x3F800000)
            if time.time() - tp > 20: tp = time.time(); log("tocando", "off", s["off"], "env", s["sent"], "rec", s["applied"], "perd", s["dropped"], b.game())
        elif ph == "END":                                                            # como un jugador: ve el resumen y sigue
            if tend == 0: tend = time.time()
            elif time.time() - tend > 8: b.press("cross"); tend = time.time() - 5
        elif ph == "KEEP" and v("keep_stage") & 255 in (1, 2): b.press("start"); b.press("cross")   # lo que venga marcado
        elif ph == "KEEP" and v("keep_stage") & 255 == 4: b.press("cross")
        time.sleep(.25 if ph == "PLAY" else 1)
finally:
    b.p.kill(); time.sleep(1); shutil.copy2(BAK, INI); os.remove(BAK); log("cerrado")
