"""Toma para el vídeo de demostración (multijugador + descarga de custom + modo práctica). demo2.py <carpeta>
Graba las dos ventanas a 30 fps sin quitar el foco (grab.py) y el sonido de la consola 1."""
import sys, os, time, struct
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True); VOUT = OUT
s = open('desctest.py', encoding='utf-8').read(); sys.argv = ['x', OUT + r"\tmp"]
exec(s[:s.index('W, R =')] if 'W, R =' in s else s[:s.index('def boot')])
exec(s[s.index('def boot'):s.index('def pick')])
from grab import place, Rec
W = "ZWELCOMETOTHEFAMILY"
if os.path.isdir(M2 + "\\" + W): raise SystemExit("La consola 2 ya tiene la canción")
open(B + r"\p2\memstick\PSP\PLUGINS\rbmulti\recibidas.bin", "wb").write(b"RCV1\0\0\0\0")
PR = ["OFF", "RESTART", "WAIT", "SKIP", "PLAY"]
def pr(c):
    v = struct.unpack("<6i", c.d.read(c.base + 180, 24)); return dict(st=PR[v[0]] if 0 <= v[0] < 5 else v[0], a=v[1], b=v[2], loops=v[3], ui=v[4], last=v[5])
def secs(c):
    p = c.d.u32(0x08B7E034); return c.d.u32(p + 0x32c) / 44100 if 0x08800000 <= p < 0x0a000000 else -1
AUTO = lambda c, on: c.w(0x08b7d808, (c.d.u32(0x08b7d808) | 1) if on else (c.d.u32(0x08b7d808) & ~1))
R1 = R2 = None
boot()
log('wav existentes', os.listdir(B + r'\p1\memstick\PSP\AUDIO') if os.path.isdir(B + r'\p1\memstick\PSP\AUDIO') else None)
try:
    place(a.p.pid, 0, 0, 1440, 816); place(b.p.pid, 480, 200, 960, 544); time.sleep(2)
    R1 = Rec(a.p.pid, VOUT + r"\p1", 1440, 816); R2 = Rec(b.p.pid, VOUT + r"\p2", 960, 544, audio=False)
    M = R1.mark
    time.sleep(2); M("menu")
    a.press("up"); time.sleep(1.5); b.press("up"); time.sleep(1.2)
    M("multi abierto"); a.press("cross"); time.sleep(1.2); b.press("cross"); time.sleep(2)
    M("crear / unirse"); a.press("cross"); time.sleep(1.5); b.press("down"); time.sleep(.6); b.press("cross")
    until(lambda: all(c.st()['phase'] == 'PICK' for c in cs), 60, "enlazados"); M("enlazados"); time.sleep(2)
    a.cmd(12, H(W)); until(lambda: a.st()['top'] in ("QuickPlaySelect", "Difficulty"), 30, "lista"); time.sleep(3)
    M("anfitrion elige")
    if a.st()['top'] == "QuickPlaySelect": a.press("cross"); until(lambda: a.st()['top'] == "Difficulty", 15, "dificultad"); time.sleep(1.5)
    for _ in range(3): a.press("down"); time.sleep(.3)
    a.press("cross"); until(lambda: all(c.st()['phase'] == 'SETUP' for c in cs), 10, "reparto"); M("aviso falta cancion"); time.sleep(4)
    M("enviar"); a.press("start"); time.sleep(1.5); a.press("cross"); time.sleep(3)
    b.press("right"); time.sleep(2); b.press("right")
    until(lambda: b.st()['phase'] == 'SETUP' and md(M2 + "\\" + W) == md(M1 + "\\" + W), 120, "recibida", 1); M("recibida"); time.sleep(4)
    M("a tocar"); a.press("start"); time.sleep(.5); a.press("cross")
    until(lambda: all(c.st()['phase'] == 'PLAY' for c in cs), 120, "en marcha")
    for c in cs: AUTO(c, 1); c.w(0x08b7d808, c.d.u32(0x08b7d808) | 0x2000)
    M("tocando juntos"); time.sleep(30)
    for c in cs: c.w(0x08b7d80c, 1)
    time.sleep(6); M("final")
    for _ in range(14):
        if all(c.st()['phase'] == 'PICK' for c in cs): break
        for c in cs:
            if c.st()['phase'] != 'PICK': c.press("cross")
        time.sleep(3)
    M("salir del multi"); a.cmd(6); time.sleep(1); b.cmd(6); until(lambda: b.st()['phase'] == 'KEEP', 10, "pregunta"); time.sleep(5)
    b.press("cross"); time.sleep(3); b.press("start"); time.sleep(1.5); b.press("cross"); time.sleep(4)
    log("borrada en invitado:", not os.path.isdir(M2 + "\\" + W))
    R2.close(); R2 = None
    # --- modo práctica en la consola 1 ---
    for k in range(12):
        t = a.st()
        if t['top'] == "MainMenu" and t['phase'] == 'OFF': break
        a.press("circle"); time.sleep(2.5)
    for k in range(6):                                      # el cursor puede estar en MULTIJUGADOR o en PARTIDA RÁPIDA
        a.press("cross"); time.sleep(3); t = a.st()
        if t['top'] == "QuickPlaySelect": break
        log("no es la lista:", t['top'], t['phase']); a.press("circle"); time.sleep(3)
        a.press("down" if t['phase'] == 'MENU' else "up"); time.sleep(1)
    until(lambda: a.st()['top'] == "QuickPlaySelect", 20, "lista sola"); time.sleep(2)
    a.press("cross"); until(lambda: a.st()['top'] == "Difficulty", 15, "dificultad"); time.sleep(1)
    t = a.d.u32(0x08C0B8DC); names = {}
    for i in range(min(a.d.u32(t + 0x30), 400)):
        names[a.d.read(a.d.u32(t + 0x3C + i * 0x114), 32).split(b"\0")[0].decode("latin1").lower()] = a.d.u32(t + 0x34 + i * 0x114)
    p = a.d.u32(0x08B7B960); a.w(p, names["zrose"]); a.w(p + 0x190, 1); a.w(p + 0x198, 0)
    for _ in range(3): a.press("down"); time.sleep(.3)
    a.press("cross"); until(lambda: a.st()['top'] == "HUD", 60, "cancion sola")
    AUTO(a, 0); a.w(0x08B7D808, a.d.u32(0x08B7D808) & ~0x2000)
    M("practica: cancion sola"); until(lambda: secs(a) > 45 or a.st()['top'] == "Failed_QP", 120, "45 s o fallada")
    g = a.d.u32(0x08b7d828); M("fallando")
    for k in range(600 if a.st()['top'] == "HUD" else 0):
        for i in range(4): a.w(g + 0xd0 + i * 0x130, 0)
        if a.d.u32(g + 0x664) & 0x200 and any(a.d.u32(g + 0xb8 + i * 0x130) == 1 for i in range(4)): break
        time.sleep(.1)
    until(lambda: a.st()['top'] == "Failed_QP", 60, "fallada"); time.sleep(1.5); M("pantalla fallada"); time.sleep(2.5)
    a.press("down"); time.sleep(1.5); M("abre panel"); a.press("cross"); time.sleep(2.5)
    a.press("left"); time.sleep(.8); a.press("up"); time.sleep(1.5); M("empezar"); a.press("cross")
    until(lambda: pr(a)['st'] == "PLAY", 40, "practicando"); AUTO(a, 1); M("practicando")
    until(lambda: pr(a)['loops'] >= 1, 60, "vuelta"); until(lambda: pr(a)['st'] == "PLAY", 30, "otra vez"); M("vuelta 2"); time.sleep(6)
    M("select"); a.press("select"); time.sleep(3); a.press("circle"); time.sleep(4)
    M("fin")
finally:
    for r in (R2, R1):
        if r: r.close()
    kill()
    import glob, json
    w = sorted(glob.glob(B + r"\p1\memstick\PSP\AUDIO\*.wav"), key=os.path.getmtime)
    if w and R1:
        j = json.load(open(VOUT + r"\p1.json")); j["wav"] = w[-1]; j["wav_ctime"] = os.path.getctime(w[-1]); json.dump(j, open(VOUT + r"\p1.json", "w"), indent=1)
        print("wav", w[-1], "empieza", round(j["wav_ctime"] - j["t0_wall"], 2), "s respecto al vídeo")
