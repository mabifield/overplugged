"""¿Dónde guarda el menú principal a qué pantalla lleva cada fila? mm_destinos.py <salida>"""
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
def ok(a): return 0x08800000 <= a < 0x0C000000
def stack():
    ui = d.u32(0x08B89444); st = d.u32(ui + 0x1E0); n = d.u32(st + 0x88)
    return [(d.u32(st + 0x44 + 4 * i), d.read(d.u32(st + 0x44 + 4 * i) + 0x10, 24).split(b"\0")[0].decode("latin1")) for i in range(1, min(n, 16) + 1)]
def top(): s = stack(); return s[-1][1] if s else ""
def tree(root):
    out = []; st = [(root, 0)]
    while st and len(out) < 800:
        a, dep = st.pop()
        nm = d.read(a + 0x10, 32).split(b"\0")[0].decode("latin1", "replace")
        out.append((dep, nm, a, d.u32(a), d.u32(a + 0x190)))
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
    ui = d.u32(0x08B89444)
    log("ui", hex(ui), "pila", [(hex(a), n) for a, n in stack()])
    mm = stack()[-1][0]
    t = tree(mm)
    with open(os.path.join(OUT, "arbol_mainmenu.txt"), "w", encoding="utf-8") as f:
        for dep, nm, a, vt, tid in t: f.write(f"{'  '*dep}{nm} @{a:08x} vt={vt:08x} +190={tid:x}\n")
    for dep, nm, a, vt, tid in t:
        if vt == 0x08B351E8: log("etiqueta", nm, hex(a), hex(tid))
    # todas las pantallas registradas: buscar en el objeto UI y su pila punteros a objetos cuyo +0x10 sea un nombre
    # buscar referencias a "Options"/"StoreMenu" (como cadena) y al objeto Options en la RAM del montón
    ram = d.read(0x08800000, 0x02000000)
    open(os.path.join(OUT, "ram.bin"), "wb").write(ram)
    def find_all(b):
        r = []; i = ram.find(b)
        while i >= 0 and len(r) < 60: r.append(0x08800000 + i); i = ram.find(b, i + 1)
        return r
    for nm in (b"Options\0", b"StoreMenu\0", b"Extras\0", b"QuickPlaySelect\0"):
        log(nm, [hex(x) for x in find_all(nm)])
    log("MainMenu obj", hex(mm))
finally:
    time.sleep(1); p.kill()
