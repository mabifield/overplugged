"""Laboratorio: quién lee los textos de icono de DLC (ш щ ъ en la tabla de textos) al desplazarse por la lista.
Uso: icon_bp3.py [exec|mem] [direcciones hex...]"""
import sys, time
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
sys.path.insert(0, r"E:\Claude Code\RockBandModded\CUSTOMS\tools")
from ppdbg import PPDbg
from emushot import launch
import labnav

modo = sys.argv[1] if len(sys.argv) > 1 else "mem"
addrs = [int(a, 16) for a in sys.argv[2:]] or [0x09d10884, 0x09d10887, 0x09d1088a]
PORT = 45679
proc = launch([labnav.LAB + r"\PPSSPPWindows64.exe", labnav.ISO])
seen = {}


def status():
    return d.call("cpu.status").get("stepping")


def registrar():
    pc = d.call("cpu.getReg", category=0, register=32)["uintValue"] if False else None
    st = d.call("cpu.status")
    pc = st.get("pc")
    g = lambda r: d.call("cpu.getReg", category=0, register=r)["uintValue"]
    ra, a0, a1, sp = g(31), g(4), g(5), g(29)
    try:
        bt = d.call("hle.backtrace")
        fr = [(hex(f.get("entry", 0)), hex(f.get("pc", 0))) for f in bt.get("frames", [])[:8]]
    except Exception as e:
        fr = str(e)
    k = (pc, ra)
    if k not in seen:
        print("pc", hex(pc), "ra", hex(ra), "a0", hex(a0), "a1", hex(a1), "bt", fr, flush=True)
    seen[k] = seen.get(k, 0) + 1


try:
    d = None
    for _ in range(60):
        try:
            d = PPDbg(PORT); break
        except OSError:
            time.sleep(1)
    while not d.call("game.status").get("game"):
        time.sleep(0.5)
    pasos = "w8;cross;w14;cross;w3;cross;w4" if modo == "newblk" else "" if modo == "boot" else ("w8;cross;w14;cross;w3" + (";cross;w4" if modo in ("mem", "memw") else ""))
    for st in [p for p in pasos.split(";") if p]:
        if st[0] == "w": time.sleep(float(st[1:]))
        else: labnav.press(d, st)
    d.pause()
    if modo == "newblk":
        ref = d.u32(0x098d9d58); print("ref ->", hex(ref), flush=True)
        blk = d.read(ref, 0x90 + 30 * 16)
        import struct
        print("count", struct.unpack_from("<I", blk, 8)[0], "hash11", struct.unpack_from("<H", blk, 0xc + 22)[0], "hash8", struct.unpack_from("<H", blk, 0xc + 16)[0])
        print("g28", blk[0x90 + 28 * 16: 0x90 + 29 * 16].hex(" "), "g8", blk[0x90 + 8 * 16: 0x90 + 9 * 16].hex(" "))
        addrs = [ref + 0xc + 16, ref + 0xc + 22, ref + 0x90 + 8 * 16, ref + 0x90 + 28 * 16]
        modo = "mem"
    for a in addrs:
        if modo in ("mem", "memw"):
            d.call("memory.breakpoint.add", address=a, size=2, read=(modo == "mem"), write=(modo == "memw"), change=False, enabled=True, log=False)
        else:
            d.call("cpu.breakpoint.add", address=a, enabled=True, log=False)
    d.call("cpu.resume")
    botones = ["down"] * 6 if modo in ("mem", "memw") else ["cross"]
    if modo == "boot":
        botones = []
        t0 = time.time(); total = 0
        nav = [(8, "cross"), (22, "cross"), (25, "cross"), (28, None)]
        k = 0
        while time.time() - t0 < 45 and total < 60:
            if k < len(nav) and time.time() - t0 > nav[k][0]:
                if nav[k][1]:
                    d.call("input.buttons.send", buttons={nav[k][1]: True}); time.sleep(0.12)
                    d.call("input.buttons.send", buttons={nav[k][1]: False})
                print("-- paso", k, round(time.time() - t0, 1), flush=True); k += 1
            if status():
                registrar(); total += 1
                d.call("cpu.resume")
            else:
                time.sleep(0.02)
    total = 0
    for b in botones:
        d.call("input.buttons.send", buttons={b: True})
        t = time.time(); soltado = False
        while time.time() - t < 6 and total < 40:
            if not soltado and time.time() - t > 0.15:
                d.call("input.buttons.send", buttons={b: False}); soltado = True
            if status():
                registrar(); total += 1
                d.call("cpu.resume")
            else:
                time.sleep(0.02)
        if not soltado:
            d.call("input.buttons.send", buttons={b: False})
    print("paradas:", total, {f"{hex(k[0])}<-{hex(k[1])}": v for k, v in seen.items()})
finally:
    time.sleep(0.5); proc.kill()
