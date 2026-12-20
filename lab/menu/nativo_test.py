"""Piloto fase 3: MULTIJUGADOR abre la pantalla Options nativa. nativo_test.py <salida>"""
import sys, os, time, struct
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
from ppdbg import PPDbg
from emushot import launch, wshot
B = r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"
ISO = r"E:\Claude Code\RockBandModded\Rock Band Unplugged EUR.PSP-LoCAL.iso"
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
LOG = B + r"\p1\memstick\PSP\PLUGINS\rbmulti\log.txt"
t0 = time.time()
res = []
def log(*a): print(f"{time.time()-t0:6.1f}", *a, flush=True)
def check(ok, what): res.append(ok); log(("BIEN  " if ok else "FALLO ") + what); return ok
p = launch([B + r"\p1\PPSSPPWindows64.exe", ISO])
for _ in range(60):
    try: d = PPDbg(45681); break
    except OSError: time.sleep(1)
def press(b, hold=.12):
    d.call("input.buttons.send", buttons={b: True}); time.sleep(hold)
    d.call("input.buttons.send", buttons={b: False}); time.sleep(.25)
def shot(n):
    try: wshot(p, os.path.join(OUT, n + ".png"))
    except Exception as e: log("captura", e)
def ok(a): return 0x08800000 <= a < 0x0C000000
def stack():
    ui = d.u32(0x08B89444); st = d.u32(ui + 0x1E0); n = d.u32(st + 0x88)
    return [(d.u32(st + 0x44 + 4 * i), d.read(d.u32(st + 0x44 + 4 * i) + 0x10, 24).split(b"\0")[0].decode("latin1")) for i in range(1, min(n, 16) + 1)]
def top(): s = stack(); return s[-1][1] if s else ""
def sel():
    m = stack()[-1][0]
    for i in range(4):
        w = d.u32(m + 0x168 + 4 * i)
        if ok(w): return d.u32(w + 0xC) * d.u32(w + 8) + d.u32(w + 0x10)
    return -1
def node(root, name):
    st = [root]; n = 0
    while st and n < 3000:
        a = st.pop(); n += 1
        if d.read(a + 0x10, 32).split(b"\0")[0] == name.encode(): return a
        for o in (0x158, 0x154):
            x = d.u32(a + o)
            if ok(x): st.append(x)
    return 0
def burst(prefix, n=10):
    for k in range(n): shot(f"{prefix}{k:02d}")
try:
    time.sleep(8); press("cross"); time.sleep(12)
    for k in range(20):
        if top() == "MainMenu": break
        press("cross"); time.sleep(3)
    time.sleep(2)
    mm = stack()[-1][0]; opt_lbl = node(mm, "Option")
    for k in range(10):
        s = sel()
        if s == 5: break
        press("down" if s < 5 else "up"); time.sleep(.6)
    shot("00_fila_multi")
    check(sel() == 5, "cursor en MULTIJUGADOR")
    # ida
    d.call("input.buttons.send", buttons={"cross": True}); burst("ida", 8)
    d.call("input.buttons.send", buttons={"cross": False})
    time.sleep(2)
    check(top() == "Options", "× en MULTIJUGADOR abre la pantalla Options: " + top())
    shot("10_multi_nativo")
    om = stack()[-1][0]
    ctl = node(om, "Controls")
    # texto de la etiqueta: no sabemos su campo; se comprueba en la captura y en el log
    # bajar a UNIRSE y volver arriba: el cursor del juego funciona
    press("down"); time.sleep(.6); check(sel() == 1, "abajo -> fila 1"); shot("11_unirse")
    press("up"); time.sleep(.6)
    # CREAR PARTIDA -> buscando compañero, ○ cancela y seguimos en la pantalla
    press("cross"); time.sleep(2); shot("12_crear")
    check(top() == "Options", "crear partida: seguimos en Options con el panel de búsqueda encima")
    press("circle"); time.sleep(2); shot("13_cancelado")
    check(top() == "Options", "○ cancela la búsqueda y deja la pantalla: " + top())
    # vuelta con ○
    d.call("input.buttons.send", buttons={"circle": True}); burst("vuelta", 8)
    d.call("input.buttons.send", buttons={"circle": False})
    time.sleep(2)
    check(top() == "MainMenu", "○ vuelve al menú principal: " + top())
    check(sel() == 5, f"cursor de nuevo en MULTIJUGADOR: {sel()}")
    shot("20_menu_vuelta")
    import struct
    fl = lambda a: struct.unpack("<f", struct.pack("<I", d.u32(a)))[0]
    mm = stack()[-1][0]; opt = node(mm, "Option"); ms = node(mm, "MusicStore")
    check(opt and fl(opt + 0x74) == 69.0 and fl(opt + 0x1E4) == 155.0 and fl(ms + 0x74) == 115.0,
          f"etiquetas en su sitio: OPCIONES y={fl(opt + 0x74)}/{fl(opt + 0x1E4)} fila5 y={fl(ms + 0x74)}")
    keys = []
    for a in range(0x09000000, 0x09C00000, 0x100000):
        blk = d.read(a, 0x100000)
        i = blk.find(struct.pack("<II", 0x08C8E0A8, 0xF2EE9143))
        if i >= 0 and i % 4 == 0:
            tr = d.u32(a + i + 8); kd = d.u32(tr + 4); kp = d.u32(kd + 0xC)
            keys = [fl(d.u32(kp + 4 * k) + 0x14) for k in range(d.u32(kd))]
            break
    check(keys and keys[-1] == -118.0, f"animación de OPCIONES repuesta: claves y {keys}")
    # OPCIONES de verdad sigue igual
    for k in range(6):
        s = sel()
        if s == 3: break
        press("down" if s < 3 else "up"); time.sleep(.6)
    press("cross"); time.sleep(3)
    check(top() == "Options", "OPCIONES normal abre Options")
    shot("30_opciones_normal")
    press("cross"); time.sleep(3)
    check(top() not in ("Options", "MainMenu"), "× en CONTROLES abre su pantalla (no es nuestra): " + top())
    shot("31_controles")
    press("circle"); time.sleep(2.5); press("circle"); time.sleep(3)
    check(top() == "MainMenu", "de vuelta: " + top())
    # SALIR (fila 2) en el menú nativo
    for k in range(6):
        s = sel()
        if s == 5: break
        press("down" if s < 5 else "up"); time.sleep(.6)
    press("cross"); time.sleep(2.5)
    press("down"); time.sleep(.5); press("down"); time.sleep(.5); shot("40_salir")
    press("cross"); time.sleep(3)
    check(top() == "MainMenu" and sel() == 5, f"SALIR vuelve al menú principal en MULTIJUGADOR: {top()} {sel()}")
    log(f"{sum(res)}/{len(res)}")
finally:
    time.sleep(1); p.kill()
    try:
        L = open(LOG, encoding="utf-8", errors="replace").read().splitlines()
        log("\n".join(l for l in L if "menu:" in l or "mp:" in l))
    except Exception as e: log("log", e)
