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
    # renombrar nodos: la etiqueta Extras (fila 4) se llama "Option" y la de OPCIONES "Extras"
    mm = int(stack()[2][-1][0], 16)
    def node(root, name):
        st_ = [root]
        while st_:
            a_ = st_.pop()
            if d.read(a_ + 0x10, 32).split(b"\0")[0] == name: return a_
            for o in (0x158, 0x154):
                x = d.u32(a_ + o)
                if 0x08800000 <= x < 0x0C000000: st_.append(x)
        return 0
    o5 = node(mm, b"option05"); o4 = node(mm, b"option04"); o6 = node(mm, b"option06")
    log("refs", [hex(d.u32(x + 0x228)) for x in (o4, o5, o6)], [hex(d.u32(x + 0x218)) for x in (o4, o5, o6)], [hex(d.u32(x + 0x238)) for x in (o4, o5, o6)])
    # guion de activar de la fila 5 (EXTRAS) = banco[ref & 0xffff]; su f418 apunta al evento de EXTRAS
    def bank_script(ref):
        # tabla del banco 0x0820: se busca por el guion conocido de OPCIONES (0x082000a5)
        return None
    ref = d.u32(o6 + 0x228)
    # banco: base = dirección del guion de la fila OPCIONES menos su índice
    bank = None
    for x in range(0x09A00000, 0x09B00000, 0x10000):
        pass
    sc = 0x09a8a7c0
    log("ref fila5", hex(ref), "guion", [hex(d.u32(sc + 4*k)) for k in range(4)])

    for k in range(10):
        s_ = sel()
        if s_ == 5: break
        press("down" if s_ < 5 else "up"); time.sleep(.6)
    log("fila", sel())
    def dump(tag):
        for n in (0x099f28a0, 0x099f2570, 0x099f2f00):
            buf = d.u32(n + 0x198)
            txt = d.read(buf, 24).split(b"\0")[0] if 0x08800000 <= buf < 0x0a000000 else b"-"
            log(tag, hex(n), d.read(n + 0x10, 16).split(b"\0")[0], "id", hex(d.u32(n + 0x190)), "cap", d.u32(n + 0x18c), "len", d.u32(n + 0x170), "buf", txt, "flags", hex(d.u32(n + 100)))
    dump("antes")
    press("cross"); time.sleep(3); dump("en multi")
    press("circle"); time.sleep(3); dump("vuelta")
    for k in range(6):
        s_ = sel()
        if s_ == 3: break
        press("down" if s_ < 3 else "up"); time.sleep(.6)
    press("cross"); time.sleep(3); dump("opciones real"); shot("real")
finally:
    time.sleep(1)
    p.kill()
