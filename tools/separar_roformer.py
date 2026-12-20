"""Separa una mezcla con BS-Roformer-SW (audio-separator) en CPU o GPU. Se ejecuta APARTE (subproceso) para poder usar
otro Python: el de ComfyUI-ROCm (M:\\Zluda) tiene torch con la GPU AMD; sus librerías extra van en tools\\gpu-libs
(no se toca ComfyUI).

Uso:  python separar_roformer.py <mezcla.wav> <carpeta salida> <cpu|gpu> <carpeta pesos> <modelo.ckpt>
Deja <salida>/drums.wav bass.wav guitar.wav vocals.wav (+ other/piano) y escribe en la última línea un JSON
{"ok": true, "dispositivo": "...", "s": segundos}. Con «gpu» falla (código 3) si torch no ve la GPU: nunca cae a la CPU
por su cuenta, para que quien llama lo sepa y avise.
"""
import os, sys, re, json, time, shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    mezcla, out, disp, pesos, modelo = sys.argv[1:6]
    xpu = False
    if disp == "gpu":
        pack = os.environ.get("RBU_GPU_PACK")           # tools/gpu/<paquete> (gpu_pack.py): delante del torch de CPU
        if pack:
            sys.path.insert(0, pack)
            if os.path.isdir(os.path.join(pack, "torch", "lib")):
                os.add_dll_directory(os.path.join(pack, "torch", "lib"))
        else:                                           # Python con su propio torch de GPU (ComfyUI-ROCm, M:\Zluda)
            sys.path.insert(0, os.path.join(HERE, "gpu-libs"))
    import torch
    if disp == "gpu":
        torch.backends.cudnn.enabled = False            # MIOpen da errores en algunas Radeon; el separador no lo necesita
        if torch.cuda.is_available():
            nombre = torch.cuda.get_device_name(0)
        elif hasattr(torch, "xpu") and torch.xpu.is_available():
            xpu = True; nombre = torch.xpu.get_device_name(0)
        else:
            print(json.dumps({"ok": False, "error": "torch no ve ninguna GPU"})); return 3
    else:
        torch.cuda.is_available = lambda: False          # audio-separator elige solo: forzar CPU
        if hasattr(torch.backends, "mps"):
            torch.backends.mps.is_available = lambda: False
        nombre = "CPU"
    from audio_separator.separator import Separator
    tmp = os.path.join(out, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    # SIN FFMPEG (2026-11-28: a un amigo le salía «FFmpeg is not installed»): audio-separator lo exige al arrancar y lo
    # usa (pydub) para escribir las pistas. La mezcla es un .wav que lee soundfile, y con use_soundfile=True también
    # escribe con soundfile: ffmpeg no hace falta, así que se salta su comprobación si no está.
    if not shutil.which("ffmpeg"):
        Separator.check_ffmpeg_installed = lambda self: None
    s = Separator(model_file_dir=pesos, output_dir=tmp, log_level=30, use_soundfile=True)
    if xpu:                                             # audio-separator solo conoce CUDA/MPS/DirectML
        s.torch_device = torch.device("xpu")
    s.load_model(model_filename=modelo)
    t0 = time.time()
    hechos = s.separate(mezcla)
    seg = time.time() - t0
    for f in hechos:
        f = f if os.path.isabs(f) else os.path.join(tmp, f)
        m = re.search(r"_\(([A-Za-z]+)\)_", os.path.basename(f))
        if m:
            os.replace(f, os.path.join(out, m.group(1).lower() + ".wav"))
    shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({"ok": True, "dispositivo": nombre, "torch": torch.__version__, "s": round(seg, 1)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
