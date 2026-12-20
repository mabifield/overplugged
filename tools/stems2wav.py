"""Pistas separadas (Demucs htdemucs_6s) -> las 5 pistas MONO del .ATM, misma longitud exacta.

Orden del juego: 0 batería, 1 bajo, 2 guitarra, 3 voz, 4 fill (aquí: other + piano).
Salida: drums.wav bass.wav guitar.wav vocals.wav fill.wav (44100 Hz, mono, 16 bits), listas para codificar a ATRAC3.
Se conserva el nivel relativo de cada pista (suman la mezcla original); si alguna satura se baja TODO por igual.

Uso: python stems2wav.py <dir_stems> <dir_salida> [--lead-ms 0]
"""
import sys, os, argparse
import numpy as np
import soundfile as sf

ap = argparse.ArgumentParser()
ap.add_argument("stems"); ap.add_argument("out")
ap.add_argument("--lead-ms", type=float, default=0.0, help="silencio a añadir al principio (ms)")
ap.add_argument("--tail-s", type=float, default=4.0,
                help="silencio al final: el reloj de la canción sale del audio; si el audio se acaba antes del final de la"
                     " partitura (última nota + 1920 ticks) la canción se queda congelada")
a = ap.parse_args()

def mono(name):
    x, sr = sf.read(os.path.join(a.stems, name + ".wav"), always_2d=True)
    assert sr == 44100, f"{name}: {sr} Hz"
    return x.mean(axis=1)

tracks = {
    "drums": mono("drums"),
    "bass": mono("bass"),
    "guitar": mono("guitar"),
    "vocals": mono("vocals"),
    "fill": mono("other") + (mono("piano") if os.path.exists(os.path.join(a.stems, "piano.wav")) else 0),
}
n = max(len(v) for v in tracks.values())
lead = int(round(a.lead_ms * 44.1))
# el juego decodifica en tramas de 1024 muestras: redondear arriba para que todas midan exactamente igual
total = ((n + lead + int(a.tail_s * 44100) + 1023) // 1024) * 1024
peak = max(np.max(np.abs(v)) for v in tracks.values())
gain = 0.98 / peak if peak > 0.98 else 1.0
os.makedirs(a.out, exist_ok=True)
for k, v in tracks.items():
    y = np.zeros(total)
    y[lead:lead + len(v)] = v * gain
    sf.write(os.path.join(a.out, k + ".wav"), y, 44100, subtype="PCM_16")
    print(f"{k}: {total} muestras ({total/44100:.2f} s), pico {np.max(np.abs(y)):.3f}, rms {np.sqrt(np.mean(y**2)):.4f}")
print("ganancia común", round(gain, 3))
