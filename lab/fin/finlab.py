"""Mide el final de ZFINCORTA en el laboratorio: reloj (game+0x658) y FORCE_END (0x08b7d80c) cada ~10 ms.
Uso: finlab.py <salida>"""
import os, sys, time, struct, json
sys.path.insert(0, r"E:\Claude Code\RockBandModded\customs\tools")
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
import labnav as L
from ppdbg import PPDbg
from emushot import launch, wshot

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
PASO = 0.25; CERCA = float(os.environ.get("CERCA", "22000"))
proc = launch([L.LAB + r"\PPSSPPWindows64.exe", L.ISO])
try:
    d = None
    for _ in range(60):
        try: d = PPDbg(L.PORT); break
        except OSError: time.sleep(1)
    for st in (L.TO_SONGLIST + ";w2;down;down;down;w1;cross;w3;cross").split(";"):
        if st[0] == "w": time.sleep(float(st[1:]))
        else: L.press(d, st)
    f = lambda u: struct.unpack("<f", struct.pack("<I", u))[0]
    t0 = time.time()
    while True:
        g = d.u32(0x08b7d828)
        c = f(d.u32(g + 0x658)) if 0x08800000 <= g < 0x0A000000 else -1
        if 100 < c < 3000: break
        if time.time() - t0 > 40: raise SystemExit("no arranca")
        time.sleep(0.2)
    d.call("memory.write_u32", address=0x08b7d808, value=d.u32(0x08b7d808) | 0x2000)   # sin fallos
    rows = []; tf = None; t0 = time.perf_counter(); k = 0
    while True:
        g = d.u32(0x08b7d828)
        clk = f(d.u32(g + 0x658)) if 0x08800000 <= g < 0x0A000000 else -1
        fe = d.u32(0x08b7d80c)
        t = time.perf_counter() - t0
        rows.append((round(t, 3), clk, fe))
        if fe and tf is None:
            tf = t
            for j in range(6): wshot(proc, os.path.join(out, f"fin{j}.png")); time.sleep(0.4)
        if tf is not None and t - tf > 4: break
        if t > 90: break
        time.sleep(PASO if clk < CERCA else 0.03)
    json.dump(rows, open(os.path.join(out, "reloj.json"), "w"))
    # resumen: cuándo se paró el reloj por última vez antes del fin
    paro = None
    for i in range(1, len(rows)):
        if rows[i][1] != rows[i - 1][1]: paro = rows[i][0]
        if rows[i][2]: break
    ult = [r for r in rows if not r[2]][-1]
    print(f"reloj final {ult[1]:.0f} ticks; último cambio del reloj t={paro}; FORCE_END t={tf}; parón = "
          f"{(tf - paro) if (tf and paro) else '?'} s")
    # huecos máximos entre cambios de reloj mientras avanza (antes del final)
    cambios = [rows[i][0] for i in range(1, len(rows)) if rows[i][1] != rows[i - 1][1] and not rows[i][2]]
    huecos = sorted((b - a for a, b in zip(cambios, cambios[1:])), reverse=True)[:8]
    print("huecos máximos entre cambios del reloj (s):", [round(h, 3) for h in huecos])
finally:
    try: proc.kill()
    except Exception: pass
    log = r"E:\Claude Code\RockBandModded\customs\lab\ppsspp\memstick\PSP\PLUGINS\rbcustoms\log.txt"
    print("".join(open(log, encoding="latin-1").readlines()[-4:]))
