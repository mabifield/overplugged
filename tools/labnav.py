"""Laboratorio de customs: arranca el PPSSPP de laboratorio (memstick propio, puerto 45679), navega y captura.

Uso: labnav.py <carpeta_salida> "<pasos>"
pasos separados por ';':
  w<seg>        esperar
  @<nombre>     captura de la ventana (sin robar el foco)
  $<nombre>     volcado de RAM (0x08800000, 24 MB) a <nombre>.bin
  <boton>[*n]   pulsar (cross, circle, triangle, square, up, down, left, right, start, select, ltrigger, rtrigger)
Variables: KEEP=1 deja el emulador abierto al final.
Plugins: el laboratorio carga lo que haya en customs/lab/ppsspp/memstick/PSP/PLUGINS.
"""
import os, sys, time
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
from ppdbg import PPDbg
from emushot import launch, wshot

LAB = r"E:\Claude Code\RockBandModded\customs\lab\ppsspp"
ISO = r"E:\Claude Code\RockBandModded\Rock Band Unplugged EUR.PSP-LoCAL.iso"
PORT = 45679

# Navegación conocida: título -> menú principal -> Partida rápida -> lista de canciones
TO_SONGLIST = "w8;cross;w14;cross;w3;cross;w4"


def press(d, b):
    d.call("input.buttons.send", buttons={b: True}); time.sleep(0.12)
    d.call("input.buttons.send", buttons={b: False}); time.sleep(0.25)


def run(out, steps):
    os.makedirs(out, exist_ok=True)
    proc = launch([LAB + r"\PPSSPPWindows64.exe", ISO])
    try:
        d = None
        for _ in range(60):
            try:
                d = PPDbg(PORT); break
            except OSError:
                time.sleep(1)
        if d is None:
            raise SystemExit("no conecta con el depurador del laboratorio")
        t0 = time.time()
        for step in steps.replace("TO_SONGLIST", TO_SONGLIST).split(";"):
            step = step.strip()
            if not step:
                continue
            if step[0] == "w":
                time.sleep(float(step[1:]))
            elif step[0] == "@":
                wshot(proc, os.path.join(out, step[1:] + ".png"))
                print(f"{time.time()-t0:5.1f}s captura {step[1:]}")
            elif step[0] == "|":                      # |ADDR:MASK  -> *(u32*)ADDR |= MASK
                a, m = step[1:].split(":")
                a = int(a, 16); m = int(m, 16)
                v = d.u32(a) | m
                d.call("memory.write_u32", address=a, value=v)
                print(f"{time.time()-t0:5.1f}s {hex(a)} |= {hex(m)} -> {hex(d.u32(a))}")
            elif step[0] == "#":                      # #  -> una línea de estado en estado.log
                import struct as _st
                g = d.u32(0x08b7d828); p = d.u32(0x08b7e034); s = d.u32(0x08b7d824)
                ok = lambda a: 0x08800000 <= a < 0x0C000000
                clk = _st.unpack("<f", _st.pack("<I", d.u32(g + 0x658)))[0] if ok(g) else -1
                vals = dict(t=round(time.time() - t0, 1), d820=d.u32(0x08b7d820), dbd0=d.u32(0x08b7dbd0),
                            d808=hex(d.u32(0x08b7d808)), d80c=d.u32(0x08b7d80c), de28=d.u32(0x08b7de28),
                            flags=hex(d.u32(g + 0x664)) if ok(g) else None, reloj=round(clk),
                            audio=round(d.u32(p + 0x32c) / 44100, 2) if ok(p) else None,
                            energia=[round(_st.unpack("<f", _st.pack("<I", d.u32(g + 0xd0 + i * 0x130)))[0], 2) for i in range(4)] if ok(g) else None,
                            muertas=d.u32(g + 0x690) if ok(g) else None, song=hex(s))
                open(os.path.join(out, "estado.log"), "a").write(str(vals) + "\n")
            elif step[0] == "^":                      # ^  -> energía llena en los 4 instrumentos (como el modo práctica)
                g = d.u32(0x08b7d828)
                if 0x08800000 <= g < 0x0C000000:
                    for i in range(4):
                        d.call("memory.write_u32", address=g + 0xd0 + i * 0x130, value=0x3F800000)
            elif step[0] == "?":                      # ?nombre -> hilos del juego (PC, estado) a nombre.json
                import json
                d.pause()
                try:
                    th = d.call("hle.thread.list")
                    st = d.call("cpu.status")
                finally:
                    d.resume()
                json.dump({"threads": th, "cpu": st}, open(os.path.join(out, step[1:] + ".json"), "w"), indent=1)
                print(f"{time.time()-t0:5.1f}s hilos -> {step[1:]}.json")
            elif step[0] == "$":
                d.pause()
                try:
                    d.dump_ram(os.path.join(out, step[1:] + ".bin"))
                finally:
                    d.resume()
                print(f"{time.time()-t0:5.1f}s volcado {step[1:]}")
            else:
                b, _, n = step.partition("*")
                for _ in range(int(n or 1)):
                    press(d, b)
        if os.environ.get("KEEP"):
            input("ENTER para cerrar")
    finally:
        proc.kill()


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2])
