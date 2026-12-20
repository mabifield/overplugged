"""Exploración (integración UI): qué código mete OPCIONES en la pila de menús. opc_explora.py <salida>"""
import sys, os, time, struct
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
from ppdbg import PPDbg
from emushot import launch, wshot
B = r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"
ISO = r"E:\Claude Code\RockBandModded\Rock Band Unplugged EUR.PSP-LoCAL.iso"
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
t0 = time.time()
def log(*a): print(f"{time.time()-t0:6.1f}", *a, flush=True)
p = launch([B + r"\p1\PPSSPPWindows64.exe", ISO])
for _ in range(60):
    try: d = PPDbg(45681); break
    except OSError: time.sleep(1)
def press(b):
    d.call("input.buttons.send", buttons={b: True}); time.sleep(.12)
    d.call("input.buttons.send", buttons={b: False}); time.sleep(.25)
def shot(n):
    try: wshot(p, os.path.join(OUT, n + ".png"))
    except Exception as e: log("captura", e)
def stack():
    ui = d.u32(0x08B89444); st = d.u32(ui + 0x1E0); n = d.u32(st + 0x88)
    names = []
    for i in range(1, min(n, 16) + 1):
        m = d.u32(st + 0x44 + 4 * i)
        names.append((hex(m), d.read(m + 0x10, 24).split(b"\0")[0].decode("latin1")))
    return st, n, names
def sel():
    ui = d.u32(0x08B89444); st = d.u32(ui + 0x1E0); n = d.u32(st + 0x88); m = d.u32(st + 0x44 + 4 * n)
    for i in range(4):
        w = d.u32(m + 0x168 + 4 * i)
        if 0x08800000 <= w < 0x0C000000: return d.u32(w + 0xC) * d.u32(w + 8) + d.u32(w + 0x10)
    return -1
try:
    time.sleep(8); press("cross"); time.sleep(12)
    for k in range(20):
        st, n, names = stack()
        if names and names[-1][1] == "MainMenu": break
        press("cross"); time.sleep(3)
    time.sleep(2)
    log("pila", stack())
    shot("01_menu")
    # cursor a EXTRAS (fila 4); por dentro se pone el índice a 3 (OPCIONES) y se pulsa ×
    for k in range(10):
        s_ = sel()
        if s_ == 4: break
        press("down" if s_ < 4 else "up"); time.sleep(.6)
    log("fila", sel()); shot("01b_extras")
    ui = d.u32(0x08B89444); st = d.u32(ui + 0x1E0); n = d.u32(st + 0x88); m = d.u32(st + 0x44 + 4 * n)
    for i in range(4):
        w = d.u32(m + 0x168 + 4 * i)
        if 0x08800000 <= w < 0x0C000000: break
    log("grid", hex(w), [hex(d.u32(w + 4*j)) for j in range(12)])
    d.call("memory.write_u32", address=w + 0xC, value=3)
    time.sleep(.05); log("fila tras escribir", sel()); shot("01c_tras_escribir")
    press("cross")
    time.sleep(3)
    log("pila tras ×", stack(), "fila", sel())
    shot("02_opciones")
    pass
finally:
    time.sleep(1)
    p.kill()
