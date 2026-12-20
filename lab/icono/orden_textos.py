"""Laboratorio: registra cada llamada a FUN_089fd5bc (poner texto en etiqueta) al bajar por la lista:
texto (a0), etiqueta destino (a1), y quién llama. Para saber en qué orden se rellenan título e icono de una fila."""
import sys, time
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
sys.path.insert(0, r"E:\Claude Code\RockBandModded\CUSTOMS\tools")
from ppdbg import PPDbg
from emushot import launch
import labnav

PORT = 45679
FN = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0x089fd5bc
proc = launch([labnav.LAB + r"\PPSSPPWindows64.exe", labnav.ISO])
try:
    d = None
    for _ in range(60):
        try:
            d = PPDbg(PORT); break
        except OSError:
            time.sleep(1)
    while not d.call("game.status").get("game"):
        time.sleep(0.5)
    for st in "w8;cross;w14;cross;w3;cross;w4".split(";"):
        if st[0] == "w": time.sleep(float(st[1:]))
        else: labnav.press(d, st)
    d.pause()
    d.call("cpu.breakpoint.add", address=FN, enabled=True, log=False)
    d.call("cpu.resume")
    g = lambda r: d.call("cpu.getReg", category=0, register=r)["uintValue"]
    n = 0
    for b in ["down"] * 3:
        d.call("input.buttons.send", buttons={b: True})
        t = time.time(); soltado = False
        while time.time() - t < 4 and n < 120:
            if not soltado and time.time() - t > 0.15:
                d.call("input.buttons.send", buttons={b: False}); soltado = True
            if d.call("cpu.status").get("stepping"):
                a0, a1, a2, ra = g(4), g(5), g(6), g(31)
                try:
                    s = d.read(a0, 40).split(b"\0")[0] if 0x08800000 <= a0 < 0x0c000000 else b"?"
                except Exception:
                    s = b"?"
                print(f"{n:3d} ra={ra:08x} a0={a0:08x} a1={a1:08x} a2={a2:08x} {s!r}", flush=True)
                n += 1
                d.call("cpu.resume")
            else:
                time.sleep(0.01)
        print("---- (siguiente pulsación)", flush=True)
finally:
    time.sleep(0.5); proc.kill()
