"""Chivato de guiones: × en varias filas del menú principal y vuelta. spy_run.py <salida>"""
import sys, os, time
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
from ppdbg import PPDbg
from emushot import launch, wshot
B = r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"
ISO = r"E:\Claude Code\RockBandModded\Rock Band Unplugged EUR.PSP-LoCAL.iso"
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
LOG = B + r"\p1\memstick\PSP\PLUGINS\rbmulti\log.txt"
t0 = time.time()
def log(*a): print(f"{time.time()-t0:6.1f}", *a, flush=True)
p = launch([B + r"\p1\PPSSPPWindows64.exe", ISO])
for _ in range(60):
    try: d = PPDbg(45681); break
    except OSError: time.sleep(1)
def press(b):
    d.call("input.buttons.send", buttons={b: True}); time.sleep(.12)
    d.call("input.buttons.send", buttons={b: False}); time.sleep(.25)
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
def goto(r):
    for k in range(10):
        s = sel()
        if s == r: return
        press("down" if s < r else "up"); time.sleep(.6)
try:
    time.sleep(8); press("cross"); time.sleep(12)
    for k in range(20):
        if top() == "MainMenu": break
        press("cross"); time.sleep(3)
    time.sleep(3)
    for r in ([int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else (3, 4, 0)):
        goto(r); time.sleep(1)
        press("cross")
        for k in range(8): wshot(p, os.path.join(OUT, f"f{r}_{k}.png")); time.sleep(.4)
        time.sleep(1); log("fila", r, "->", top(), "sel", sel())
        for k in range(4):
            if top() == "MainMenu": break
            press("circle"); time.sleep(4)
        log("vuelta", top())
    # una ram con todo cargado
    open(os.path.join(OUT, "ram.bin"), "wb").write(d.read(0x08800000, 0x02000000))
finally:
    time.sleep(1); p.kill()
    L = open(LOG, encoding="utf-8", errors="replace").read().splitlines()
    open(os.path.join(OUT, "spy.txt"), "w", encoding="utf-8").write("\n".join(l for l in L if "spy" in l))
    log(sum("spy f=" in l for l in L), "lineas")
