"""Maqueta: cambia en RAM el texto de TIENDA DE MÚSICA antes de entrar al menú principal y captura."""
import sys, time, base64
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
sys.path.insert(0, r"E:\Claude Code\RockBandModded\customs\tools")
from ppdbg import PPDbg
from emushot import launch, wshot
import labnav
out = sys.argv[1]; txt = sys.argv[2].encode("utf-8")
proc = launch([labnav.LAB + r"\PPSSPPWindows64.exe", labnav.ISO])
try:
    d = None
    for _ in range(60):
        try: d = PPDbg(labnav.PORT); break
        except OSError: time.sleep(1)
    time.sleep(8); labnav.press(d, "cross"); time.sleep(14)
    a = 0x09d1e5cc
    print("antes:", d.read(a, 18))
    d.call("memory.write", address=a, base64=base64.b64encode(txt + b"\0").decode())
    labnav.press(d, "cross"); time.sleep(5)
    labnav.press(d, "up"); time.sleep(1)
    wshot(proc, out); print("ok")
finally:
    time.sleep(0.5); proc.kill()
