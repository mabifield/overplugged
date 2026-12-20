"""Laboratorio: cambia en RAM el texto de los iconos de DLC (ш щ ъ) por otro carácter y captura la lista.
Uso: poke_icon.py <salida.png> <hex utf-8 del sustituto, p. ej. c2a9>"""
import sys, time, base64
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
sys.path.insert(0, r"E:\Claude Code\RockBandModded\CUSTOMS\tools")
from ppdbg import PPDbg
from emushot import launch, wshot
import labnav

out, sub = sys.argv[1], bytes.fromhex(sys.argv[2])
PORT = 45679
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
    for st in "w8;cross;w14;cross;w3".split(";"):
        if st[0] == "w": time.sleep(float(st[1:]))
        else: labnav.press(d, st)
    d.pause()
    for a in (0x09d10874, 0x09d10877, 0x09d1087a):
        old = d.read(a, 3)
        print(hex(a), old.hex())
        if old[:2] in (b"\xd1\x88", b"\xd1\x89", b"\xd1\x8a"):
            d.call("memory.write", address=a, base64=base64.b64encode(sub + b"\0").decode())
    d.resume()
    labnav.press(d, "cross"); time.sleep(4)
    for _ in range(3): labnav.press(d, "down")
    time.sleep(1.5)
    wshot(proc, out)
    print("ok")
finally:
    time.sleep(0.5); proc.kill()
