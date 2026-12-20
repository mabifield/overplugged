"""Árbol de nodos de la pantalla Options (etiquetas y sus textos). opc_arbol.py <salida>"""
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
    return [(d.u32(st + 0x44 + 4 * i), d.read(d.u32(st + 0x44 + 4 * i) + 0x10, 24).split(b"\0")[0].decode("latin1")) for i in range(1, min(n, 16) + 1)]
def top(): s = stack(); return s[-1][1] if s else ""
def sel():
    m = stack()[-1][0]
    for i in range(4):
        w = d.u32(m + 0x168 + 4 * i)
        if 0x08800000 <= w < 0x0C000000: return d.u32(w + 0xC) * d.u32(w + 8) + d.u32(w + 0x10)
    return -1
def ok(a): return 0x08800000 <= a < 0x0C000000
def tree(root):
    out = []; st = [(root, 0)]
    while st and len(out) < 600:
        a, dep = st.pop()
        nm = d.read(a + 0x10, 32).split(b"\0")[0].decode("latin1", "replace")
        vt = d.u32(a); tid = d.u32(a + 0x190)
        alpha = struct.unpack("<f", d.read(a + 0x9C, 4))[0]
        out.append(f"{'  '*dep}{nm}  @{a:08x} vt={vt:08x} txt={tid:x} alfa={alpha:.2f}")
        nx, ch = d.u32(a + 0x158), d.u32(a + 0x154)
        if ok(nx): st.append((nx, dep))
        if ok(ch): st.append((ch, dep + 1))
    return out
try:
    time.sleep(8); press("cross"); time.sleep(12)
    for k in range(20):
        if top() == "MainMenu": break
        press("cross"); time.sleep(3)
    time.sleep(2)
    for k in range(10):
        s = sel()
        if s == 3: break
        press("down" if s < 3 else "up"); time.sleep(.6)
    press("cross"); time.sleep(3)
    st1 = stack(); log("pila", [(hex(a), n) for a, n in st1])
    m = st1[-1][0]
    t = tree(m)
    open(os.path.join(OUT, "arbol_options.txt"), "w", encoding="utf-8").write("\n".join(t))
    log("nodos", len(t))
    for l in t:
        if "351e8" in l: log(l)
    # cursor de Options
    for i in range(4):
        w = d.u32(m + 0x168 + 4 * i)
        if ok(w): log("grid", i, hex(w), [hex(d.u32(w + 4 * j)) for j in range(8)])
    shot("opciones")
    press("circle"); time.sleep(3); log("tras ○", top(), "fila", sel())
    press("cross"); time.sleep(3); log("de nuevo", [(hex(a), n) for a, n in stack()])
finally:
    time.sleep(1); p.kill()
