"""RBU Song Builder (primera versión): carpeta Clone Hero (notes.chart + song.ogg) -> carpeta Z<NOMBRE> lista para MUSIC.

Pasos:
  1. Separar instrumentos con Demucs (htdemucs_6s)                       [venv-ai]
  2. Batería y voz automáticas desde las pistas separadas (autochart)   [venv-ai]   (si el .chart no las trae)
  3. Partitura .rbu (chart2rbu: Experto del .chart + reducciones, ninguna pista vacía)
  4. 5 pistas mono de igual longitud (stems2wav)                          [venv-ai]
  5. ATRAC3 mono 66 kbps con atracdenc                                    [requiere permiso del usuario]
  6. .ATM cifrado y verificado (atm.py build)
  7. Carpeta final: BEATMATCH.STR.EDAT (plantilla) + Z<NOMBRE>.ATM + Z<NOMBRE>.rbu

Uso: python build_song.py "<carpeta_custom>" ZNOMBRE [--template <carpeta DLC con BEATMATCH.STR.EDAT>] [--skip-encode]
"""
import os, sys, subprocess, shutil, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VPY = os.path.join(HERE, "venv-ai", "Scripts", "python.exe")
ATRACDENC = os.path.join(HERE, "atracdenc", "bin", "x86", "atracdenc.exe")


def run(args, **kw):
    print(">>", " ".join(f'"{a}"' if " " in a else a for a in args), flush=True)
    subprocess.run(args, check=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("name")
    ap.add_argument("--template", default=os.path.join(ROOT, "..", "ULES01243", "MUSIC", "CONSTANTMOTION"))
    ap.add_argument("--skip-encode", action="store_true")
    a = ap.parse_args()
    name = a.name.upper()
    assert name.startswith("Z") and name.isalnum(), "el nombre debe empezar por Z y ser alfanumérico"
    work = os.path.join(ROOT, "build", name)
    stems = os.path.join(work, "stems")
    os.makedirs(work, exist_ok=True)
    song_ogg = os.path.join(a.src, "song.ogg")

    # 1. separación
    sep = os.path.join(stems, "htdemucs_6s", "song")
    if not os.path.exists(os.path.join(sep, "drums.wav")):
        wav = os.path.join(stems, "song.wav")
        os.makedirs(stems, exist_ok=True)
        run(["ffmpeg", "-v", "error", "-y", "-i", song_ogg, "-ar", "44100", wav])
        run([VPY, "-m", "demucs", "-n", "htdemucs_6s", "-o", stems, wav])
    # 2. batería y voz automáticas
    auto = os.path.join(work, "auto")
    run([VPY, os.path.join(HERE, "autochart.py"), a.src, sep, auto])
    # 3. pistas mono (con silencio al final)
    wavs = os.path.join(work, "wav")
    run([VPY, os.path.join(HERE, "stems2wav.py"), sep, wavs])
    import wave
    with wave.open(os.path.join(wavs, "drums.wav")) as wf:
        audio_s = wf.getnframes() / wf.getframerate()
    # 4. partitura (comprueba que el audio dura más que el final)
    rbu = os.path.join(work, name + ".rbu")
    run([sys.executable, "-I", os.path.join(HERE, "chart2rbu.py"), a.src, rbu,
         "--drums", os.path.join(auto, "drums.json"), "--vocals", os.path.join(auto, "vocals.json"),
         "--audio-seconds", f"{audio_s:.3f}"])
    if a.skip_encode:
        print("(sin codificar ATRAC3: --skip-encode)"); return
    # 5. ATRAC3
    at3 = os.path.join(work, "at3")
    os.makedirs(at3, exist_ok=True)
    order = ["drums", "bass", "guitar", "vocals", "fill"]
    ref = os.path.join(HERE, "ref_header.at3")            # cabecera de una pista oficial (sacada con atm.py decode)
    for k in order:
        lp2 = os.path.join(at3, k + "_lp2.at3")
        run([ATRACDENC, "-e", "atrac3", "-i", os.path.join(wavs, k + ".wav"), "-o", lp2])
        run([sys.executable, "-I", os.path.join(HERE, "atm.py"), "at3mono", lp2, ref, os.path.join(at3, k + ".at3")])
    # 6. ATM
    atm = os.path.join(work, name + ".ATM")
    run([sys.executable, "-I", os.path.join(HERE, "atm.py"), "build"] + [os.path.join(at3, k + ".at3") for k in order] + [atm])
    # 7. carpeta final
    final = os.path.join(work, "final", name)
    os.makedirs(final, exist_ok=True)
    shutil.copy(os.path.join(a.template, "BEATMATCH.STR.EDAT"), final)
    shutil.copy(atm, final); shutil.copy(rbu, final)
    print("LISTO:", final)


if __name__ == "__main__":
    main()
