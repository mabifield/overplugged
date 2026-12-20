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
    # cursor del menú principal (debajo en la pila) a la fila 5 ANTES del ○
    mmp = [a_ for a_, n_ in stack() if n_ == "MainMenu"][0]
    for i in range(4):
        w = d.u32(mmp + 0x168 + 4 * i)
        if ok(w): break
    log("grid mm", hex(w), d.u32(w + 0xC))
    d.call("memory.write_u32", address=w + 0xC, value=5)
    time.sleep(.3); shot("15_tras_escribir")
    d.call("input.buttons.send", buttons={"circle": True}); burst("vuelta", 10)
    d.call("input.buttons.send", buttons={"circle": False})
    time.sleep(2)
    check(top() == "MainMenu", "○ vuelve al menú principal: " + top())
    check(sel() == 5, f"cursor de nuevo en MULTIJUGADOR: {sel()}")
    shot("20_menu_vuelta")
    log(f"{sum(res)}/{len(res)}")
finally:
    time.sleep(1); p.kill()
    try:
        L = open(LOG, encoding="utf-8", errors="replace").read().splitlines()
        log("\n".join(l for l in L if "menu:" in l or "mp:" in l))
    except Exception as e: log("log", e)
