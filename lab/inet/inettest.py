"""Prueba de viabilidad de sockets inet: instala rbinet en P1/P2, los abre, espera y enseña sus registros."""
import os, shutil, sys, time
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
from emushot import launch
L = r"E:\Claude Code\RockBandModded\CUSTOMS\lab"
ISO = r"E:\Claude Code\RockBandModded\Rock Band Unplugged EUR.PSP-LoCAL.iso"
ESPERA = int(sys.argv[1]) if len(sys.argv) > 1 else 45
dst = {n: L + rf"\mp\p{n}\memstick\PSP\PLUGINS\rbinet" for n in (1, 2)}
for n in (1, 2):
    os.makedirs(dst[n], exist_ok=True)
    for f in ("rbinet.prx", "plugin.ini"): shutil.copy(L + "\\inet\\" + f, dst[n])
ps = []
try:
    ps.append(launch([L + r"\mp\p1\PPSSPPWindows64.exe", ISO])); time.sleep(3)
    ps.append(launch([L + r"\mp\p2\PPSSPPWindows64.exe", ISO]))
    time.sleep(ESPERA)
finally:
    for p in ps:
        try: p.kill()
        except Exception: pass
    time.sleep(2)
    for n in (1, 2):
        print(f"===== P{n}")
        try: print(open(dst[n] + r"\log.txt", encoding="latin1").read())
        except OSError as e: print("sin log", e)
        shutil.rmtree(dst[n], ignore_errors=True)
