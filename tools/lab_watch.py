"""Laboratorio: navega con pasos de labnav y luego registra qué instrucciones escriben en unas direcciones.

Uso: python lab_watch.py "<pasos antes>" "<pasos después>" <addr_hex> [addr_hex ...] [--hits 12]
  Pone los puntos de ruptura de escritura al acabar los "pasos antes", ejecuta los "pasos después" (botones, esperas)
  y, en cada parada, apunta pc, ra, a0..a3, v0 y el valor de cada dirección. Sale en JSON por la consola.
"""
import os, sys, time, json, threading
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import labnav as L
from ppdbg import PPDbg
from emushot import launch


def main():
    antes, despues = sys.argv[1], sys.argv[2]
    hits_max = int(sys.argv[sys.argv.index("--hits") + 1]) if "--hits" in sys.argv else 12
    addrs = [int(a, 16) for a in sys.argv[3:] if a.startswith("0x") or a.startswith("08") or a.startswith("09")]
    proc = launch([L.LAB + r"\PPSSPPWindows64.exe", L.ISO])
    try:
        d = None
        for _ in range(60):
            try: d = PPDbg(L.PORT); break
            except OSError: time.sleep(1)
        d2 = PPDbg(L.PORT)                       # segunda conexión solo para los botones
        def pasos(s, d=d):
            for st in s.replace("TO_SONGLIST", L.TO_SONGLIST).split(";"):
                st = st.strip()
                if not st: continue
                if st[0] == "w": time.sleep(float(st[1:])); continue
                b, _, n = st.partition("*")
                for _ in range(int(n or 1)): L.press(d, b)
        pasos(antes)
        d.pause()
        for a in addrs:
            d.call("memory.breakpoint.add", address=a, size=4, read=False, write=True, change=False, enabled=True, log=False)
        d.resume()
        # los botones de "después" se pulsan en otro hilo; aquí se esperan las paradas
        hits = []
        th = threading.Thread(target=pasos, args=(despues, d2), daemon=True)
        th.start()
        t0 = time.time()
        d.s.settimeout(1.0)
        while len(hits) < hits_max and time.time() - t0 < 120:
            try: m = d._recv()
            except Exception: continue
            if m.get("event") != "cpu.stepping": continue
            d.s.settimeout(30)
            regs = d.call("cpu.getAllRegs")
            cat = regs["categories"][0]
            R = dict(zip(cat["registerNames"], cat["uintValues"]))
            h = {"pc": hex(m["pc"]), "ra": hex(R["ra"]), "v0": hex(R["v0"]),
                 **{k: hex(R[k]) for k in ("a0", "a1", "a2", "a3", "s0", "s1")},
                 "val": {hex(a): d.u32(a) for a in addrs}}
            try: h["bt"] = [hex(f.get("pc", 0)) + "<-" + hex(f.get("entry", 0)) for f in d.call("hle.backtrace").get("frames", [])][:8]
            except Exception: pass
            hits.append(h); print(json.dumps(h), flush=True)
            d.resume(); d.s.settimeout(1.0)
        d.s.settimeout(30)
        for a in addrs:
            d.call("memory.breakpoint.remove", address=a, size=4)
    finally:
        proc.kill()


if __name__ == "__main__":
    main()
