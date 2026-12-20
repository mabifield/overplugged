"""GPU en CUALQUIER PC (usuario, 2026-11-26: «que simplemente compruebe su gráfica y ya, por si más gente se anima»).

1. detectar(): las tarjetas de Windows (Win32_VideoController: fabricante por VEN_ del PNPDeviceID, nombre, DEV_).
2. paquete(gpu): qué torch hace falta, de la MISMA versión que el torch de CPU que ya lleva la herramienta:
     NVIDIA            -> «cuda»      (download.pytorch.org, CUDA 13.2; tarjetas de 2018 en adelante, RTX/GTX 16xx)
     AMD Radeon        -> «gfxNNNN»   (repositorio oficial de AMD: torch[device-gfxNNNN], ROCm para Windows)
     Intel Arc / Core Ultra -> «xpu»  (download.pytorch.org/whl/xpu)
     Intel UHD/Iris u otra -> nada: va por la CPU (no compensa)
3. instalar(): pip --target tools/gpu/<paquete> (una vez; hace falta internet esa vez). Lo usa separar_roformer.py
   poniendo esa carpeta delante del torch de CPU.
Después importar.gpu_lista hace la comprobación de siempre (separa igual que la CPU y más rápido) antes de usarla.
"""
import os, sys, re, json, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
GPU_DIR = os.path.join(HERE, "gpu")
VENDOR = {"10de": "nvidia", "1002": "amd", "8086": "intel"}

# AMD: PCI DEV_ -> arquitectura (gfx). Ids públicos (pci.ids) de las Radeon con ROCm para Windows.
AMD_DEV = {
    # RDNA4
    "7550": "gfx1201", "7551": "gfx1201", "7580": "gfx1201", "7581": "gfx1201", "75a1": "gfx1201", "75b0": "gfx1201",
    "7590": "gfx1200", "7591": "gfx1200",
    # RDNA3.5 (portátiles Ryzen AI)
    "150e": "gfx1150", "1590": "gfx1150", "1591": "gfx1150", "1586": "gfx1151", "1114": "gfx1152", "15d0": "gfx1152",
    # RDNA3
    "744c": "gfx1100", "7448": "gfx1100", "745e": "gfx1100", "747e": "gfx1101", "7470": "gfx1101",
    "7480": "gfx1102", "7483": "gfx1102", "7489": "gfx1102", "7499": "gfx1102", "749f": "gfx1102",
    "15bf": "gfx1103", "15c8": "gfx1103",
    # RDNA2
    "73a5": "gfx1030", "73af": "gfx1030", "73bf": "gfx1030", "73a3": "gfx1030",
    "73df": "gfx1031", "73c3": "gfx1031",
    "73ff": "gfx1032", "73ef": "gfx1032", "73e3": "gfx1032", "73e0": "gfx1032",
    "743f": "gfx1034", "7422": "gfx1034", "7424": "gfx1034",
    "1681": "gfx1035", "164e": "gfx1036", "1506": "gfx1036",
    # RDNA1
    "731f": "gfx1010", "7310": "gfx1010", "7312": "gfx1010", "7340": "gfx1012", "7341": "gfx1012",
}
# por si el DEV_ no está en la tabla: por el nombre comercial
AMD_NOMBRE = [(r"RX\s*90[67]0", "gfx1201"), (r"RX\s*9060", "gfx1200"), (r"RX\s*79\d\d", "gfx1100"),
              (r"RX\s*7[78]\d\d", "gfx1101"), (r"RX\s*7[4-6]\d\d", "gfx1102"), (r"RX\s*6[89]\d\d", "gfx1030"),
              (r"RX\s*67\d\d", "gfx1031"), (r"RX\s*66\d\d", "gfx1032"), (r"RX\s*6[45]\d\d", "gfx1034"),
              (r"RX\s*5[67]\d\d", "gfx1010"), (r"RX\s*55\d\d", "gfx1012"), (r"\b780M|\b760M|\b740M", "gfx1103"),
              (r"\b680M|\b660M", "gfx1035"), (r"\b8[89]0M", "gfx1150"), (r"\b80[56]0S", "gfx1151")]

INDICE = {"cuda": "https://download.pytorch.org/whl/cu132", "xpu": "https://download.pytorch.org/whl/xpu",
          "amd": "https://stable.repo.amd.com/rocm/whl-next/"}
TAMANO = {"cuda": "~2,5 GB", "xpu": "~1,5 GB", "amd": "~1,2 GB"}


def detectar():
    """[{fabricante, nombre, dev}] de las tarjetas que ve Windows."""
    ps = ("Get-CimInstance Win32_VideoController | Select-Object Name,PNPDeviceID | ConvertTo-Json -Compress")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60,
                           encoding="utf-8", errors="replace")
        d = json.loads(r.stdout or "[]")
    except Exception:
        return []
    out = []
    for x in d if isinstance(d, list) else [d]:
        pnp = (x.get("PNPDeviceID") or "").lower()
        v = re.search(r"ven_([0-9a-f]{4})", pnp); dv = re.search(r"dev_([0-9a-f]{4})", pnp)
        out.append({"fabricante": VENDOR.get(v.group(1) if v else "", "otro"), "nombre": (x.get("Name") or "").strip(),
                    "dev": dv.group(1) if dv else ""})
    return out


# NVIDIA demasiado antiguas para el torch de CUDA 13 de la herramienta (necesita Turing, sm_75, o más nueva: GTX 16xx,
# RTX 20xx…). Sin esto se descargaban 2,1 GB para que luego fallara la comprobación (amigo con una GTX 970, 2026-11-28).
NVIDIA_ANTIGUA = re.compile(r"GTX\s*(9\d\d|10[5-8]0|[4-7]\d\d)\b|\bGT\s*\d{3,4}\b|TITAN\s*(X|V|Black|Z)|"
                            r"Quadro\s*(K|M|P|GV)\d|\bMX\s*[1-3]\d\d\b|Tesla\s*(K|M|P|V)\d", re.I)


def paquete(g):
    """-> (nombre del paquete o None, explicación)."""
    if g["fabricante"] == "nvidia":
        if NVIDIA_ANTIGUA.search(g["nombre"]):
            return None, (f"{g['nombre']}: demasiado antigua para la aceleración (hace falta una GTX 16xx, RTX 20xx "
                          f"o más nueva); se separa con el procesador. Consejo: «Importar canción (rápido, Demucs)» tarda "
                          f"mucho menos en el procesador")
        return "cuda", f"NVIDIA ({g['nombre']})"
    if g["fabricante"] == "amd":
        gfx = AMD_DEV.get(g["dev"]) or next((a for p, a in AMD_NOMBRE if re.search(p, g["nombre"], re.I)), None)
        if gfx:
            return gfx, f"AMD ({g['nombre']}, {gfx})"
        return None, f"AMD ({g['nombre']}): modelo sin soporte conocido para ROCm en Windows"
    if g["fabricante"] == "intel":
        if re.search(r"\bArc\b", g["nombre"], re.I):
            return "xpu", f"Intel Arc ({g['nombre']})"
        return None, f"Intel integrada ({g['nombre']}): sin aceleración útil"
    return None, f"{g['nombre'] or 'tarjeta desconocida'}: sin aceleración"


def elegir():
    """La mejor tarjeta con paquete: NVIDIA > AMD > Intel Arc. -> (paquete, explicación) o (None, motivo)."""
    gs = detectar()
    if not gs:
        return None, "no se pudo leer qué tarjeta gráfica tiene el PC"
    cands = [(paquete(g), g) for g in gs]
    orden = {"nvidia": 0, "amd": 1, "intel": 2}
    con = sorted([c for c in cands if c[0][0]], key=lambda c: orden.get(c[1]["fabricante"], 9))
    if con:
        return con[0][0]
    return None, "; ".join(c[0][1] for c in cands)


def ruta(pk):
    return os.path.join(GPU_DIR, pk)


def instalado(pk):
    return os.path.exists(os.path.join(ruta(pk), "LISTO.json"))


def version_torch_cpu(py):
    r = subprocess.run([py, "-c", "import torch;print(torch.__version__)"], capture_output=True, text=True, timeout=300)
    return r.stdout.strip().split("+")[0]


def instalar(pk, py, informe=print):
    """pip --target. Devuelve True si queda listo. py = el Python de la herramienta (mismo que luego separa)."""
    import shutil
    dst = ruta(pk)
    # sin rutas largas en Windows, pip falla a mitad con ficheros de torch de ~160 letras: avisar antes de bajar GB
    try:
        import importar as I
        larga = I.aviso_ruta_larga(os.path.dirname(HERE))
    except Exception:
        larga = None
    if larga:
        return False, ["ruta demasiado larga: mueve la carpeta a C:\\RBU o a la raíz del USB y vuelve a probar"]
    ver = version_torch_cpu(py)
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst, exist_ok=True)
    if pk in ("cuda", "xpu"):
        args = [f"torch=={ver}", "--index-url", INDICE[pk]]
        tam = TAMANO[pk]
    else:
        args = [f"torch[device-{pk}]=={ver}", "--pre", "--index-url", INDICE["amd"]]
        tam = TAMANO["amd"]
    informe(f"descargando una sola vez lo necesario para la tarjeta ({tam}; luego no hace falta internet)…")
    r = subprocess.run([py, "-m", "pip", "install", "--target", dst, "--no-warn-script-location", "--disable-pip-version-check",
                        "--no-cache-dir"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        shutil.rmtree(dst, ignore_errors=True)
        return False, (r.stderr or r.stdout).strip().splitlines()[-1:] or ["error desconocido"]
    # lo que ya lleva la herramienta no se duplica (numpy y demás se quedan los de siempre)
    for n in os.listdir(dst):
        if re.match(r"(numpy|scipy)[-_.]", n) or n in ("numpy", "scipy", "bin"):
            shutil.rmtree(os.path.join(dst, n), ignore_errors=True)
    json.dump({"paquete": pk, "torch": ver}, open(os.path.join(dst, "LISTO.json"), "w"))
    return True, None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for g in detectar():
        print(g, "->", paquete(g))
    print("elegida:", elegir())
