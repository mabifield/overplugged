"""Monta la versión PORTÁTIL (importador + editor) en una carpeta para copiar a un USB u otro PC con Windows.
No necesita instalar nada ni internet: lleva su propio Python con torch/Demucs, los modelos y los pesos de Demucs.
NO lleva nada del juego: la plantilla de partitura se toma del DLC Constant Motion del propio usuario la primera vez
(importar.buscar_plantilla).

Uso:  venv-ai\\Scripts\\python.exe crear_portatil.py ["<carpeta destino>"]
      (por defecto: RockBandModded\\RBU Custom Songs Portable v0.7.9)
"""
import os, sys, shutil, glob, json, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
NOMBRE_PAQUETE = "RBU Custom Songs Portable"           # el usuario la dejó sin versión (la versión va en VERSION.txt)
CUSTOMS = os.path.dirname(HERE)
DEST = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(CUSTOMS), NOMBRE_PAQUETE)
VENV_SP = os.path.join(HERE, "venv-ai", "Lib", "site-packages")
PY_BASE = None
for l in open(os.path.join(HERE, "venv-ai", "pyvenv.cfg"), encoding="utf-8"):
    if l.startswith("home"): PY_BASE = l.split("=", 1)[1].strip()
HF_DEMUCS = os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub", "models--adefossez--HTDemucs-6s")

# herramientas de desarrollo que no hacen falta para importar/editar
NO_TOOLS = {"crear_portatil.py", "comparar_separadores.py", "cdp.py", "labnav.py", "lab_watch.py", "rbdis.py", "refs_all.py", "build_song.py",
            "comparar_metodos.py", "evaluar_rejilla.py", "medir_alternar.py", "solos.py", "solos_oficiales.py",
            "repeticion.py", "entrenar_bateria.py", "medir_contorno.py",
            "entrenar_separado.py", "botones.py"}
PY_FUERA = {"Doc", "tcl", "include", "Scripts", "libs"}
LIB_FUERA = {"site-packages", "test", "idlelib", "tkinter", "turtledemo", "ensurepip", "__pycache__", "lib2to3"}

# Los .bat de importar leen la ruta arrastrada de %cmdcmdline% (RBU_CMDLINE) y no de %1: el Explorador no pone comillas
# a una ruta sin espacios y entonces cmd la corta en «&» y se come «^» («Rock&Roll.mp3» llegaba como «Rock»; lo que
# va detrás de «&» lo intentaría ejecutar cmd como otra orden: por eso se termina con «exit», que cierra cmd antes).
def _bat_importar(cabecera, aviso_vacio, extra=""):
    return r"""@echo off
setlocal EnableDelayedExpansion
set "RBU_CMDLINE=!cmdcmdline!"
set "RBU_CERRAR="
set "T=!RBU_CMDLINE:/c =!"
if not "!T!"=="!RBU_CMDLINE!" set "RBU_CERRAR=1"
set "T="
setlocal DisableDelayedExpansion
set "RBU_BAT=%~f0"
chcp 65001 >nul
""" + cabecera + r"""if "%~1"=="" (
  echo """ + aviso_vacio + r"""
  pause
  if defined RBU_CERRAR exit
  exit /b 1
)
set EXIGENCIA=1
echo.
echo EXIGENCIA: cuantas notas crea el modelo. Pulsa Intro para 1 = lo normal, equilibrado.
echo   1,2 = metal o canciones con mucha distorsion: pilla MENOS notas de lo normal,
echo         pero quita la mayoria de las que sobran (de cada 100 notas, sobran ~8 en vez de ~12)
echo   0,8 = canciones mas pop o "raras", cuando se le escapan notas: pilla MAS notas de lo normal
echo         (a cambio entra alguna dudosa mas)
echo   Vale cualquier valor entre 0,5 y 1,5, con decimales; lo util suele estar entre 0,8 y 1,2.
set /p EXIGENCIA=Exigencia [1]: 
set "EXIGENCIA=%EXIGENCIA:,=.%"
set "HF_HOME=%~dp0tools\hf"
set HF_HUB_OFFLINE=1
"%~dp0tools\python\python.exe" "%~dp0tools\importar.py" --arrastrado "%~1" --exigencia %EXIGENCIA%""" + extra + r"""
echo.
pause
if defined RBU_CERRAR exit
"""


BAT_IMPORTAR = _bat_importar(
    "rem Arrastra encima de este archivo un audio (mp3, ogg, flac, wav) o la carpeta de una canción de Clone Hero / Rock Band.\n",
    "Arrastra encima de este archivo un mp3 o la carpeta de una cancion.")
BAT_RAPIDO = _bat_importar(
    "rem VERSIÓN RÁPIDA: separa los instrumentos con Demucs (~2 min) en vez de RoFormer.\n"
    "rem Sale menos precisa (sobre todo la guitarra). Úsala solo si no tienes tiempo y no hay GPU.\n",
    "Arrastra el audio de la cancion encima de este archivo.", " --separador demucs")
BAT_COMPARTIR = r"""@echo off
chcp 65001 >nul
rem Crea, junto a esta carpeta, un .zip limpio para pasárselo a otra persona: sin tus canciones, sin la plantilla del
rem DLC y sin lo de tu tarjeta gráfica. Si encuentra algo que no se puede compartir, no lo crea y te dice qué es.
"%~dp0tools\python\python.exe" "%~dp0tools\compartir.py"
echo.
pause
"""
BAT_EDITAR = r"""@echo off
chcp 65001 >nul
rem EMPIEZA AQUÍ. Abre el programa en el navegador: comprobar el PC, importar canciones, retocarlas y pasarlas a PPSSPP.
rem Deja esta ventana negra abierta mientras lo usas; ciérrala para salir.
set "HF_HOME=%~dp0tools\hf"
set HF_HUB_OFFLINE=1
echo Abriendo Overplugged en el navegador...
echo Deja esta ventana abierta mientras lo usas. Para salir, cierrala.
echo.
"%~dp0tools\python\python.exe" "%~dp0tools\editor.py"
pause
"""
BAT_PRINCIPAL = "Abrir Overplugged.bat"
# ACTUALIZAR (usuario, 2026-11-30): actualiza la carpeta DONDE ESTÁ con el paquete que se le arrastra (zip o carpeta).
# El actualizador se saca del propio paquete (una carpeta antigua, p. ej. la «v1.0», no lo tiene): la primera orden es
# un Python de una línea que lo copia a %TEMP% (si no está en el paquete, usa el de esta carpeta). Sin bloques ( ):
# se rompen si la ruta lleva «)». El .bat nuevo llega a tools\_pendiente y se pone en la ÚLTIMA línea, que cmd lee
# entera antes de ejecutarla (cmd va leyendo el .bat mientras lo ejecuta: no se puede pisar antes).
BAT_ACTUALIZAR = r"""@echo off
setlocal EnableDelayedExpansion
set "RBU_CMDLINE=!cmdcmdline!"
setlocal DisableDelayedExpansion
set "RBU_BAT=%~f0"
chcp 65001 >nul
rem ACTUALIZAR SIN PERDER LO TUYO. Arrastra encima el ZIP nuevo (o la carpeta nueva ya descomprimida): cambia el
rem programa de ESTA carpeta y no toca tus canciones, tus proyectos ni tus zips para la Deck.
rem ¿Tienes una carpeta antigua que no trae este archivo? Copia este .bat DENTRO de ella y arrastra encima el paquete nuevo.
set "R=%~dp0."
set "PY=%~dp0tools\python\python.exe"
set "UPD=%TEMP%\rbu_actualizar_%RANDOM%.py"
if not exist "%PY%" echo Este archivo tiene que estar dentro de la carpeta de Overplugged (junto a la carpeta tools).
if not exist "%PY%" goto fin
"%PY%" -I -c "import os,sys,shutil,zipfile;p,d,r=sys.argv[1:4];z=os.path.isfile(p) and zipfile.is_zipfile(p);n=[x for x in zipfile.ZipFile(p).namelist() if x.endswith('tools/actualizar.py')] if z else [];c=[x for x in ([os.path.join(p,'tools','actualizar.py')] if p and os.path.isdir(p) else [])+[os.path.join(r,'tools','actualizar.py')] if os.path.isfile(x)];open(d,'wb').write(zipfile.ZipFile(p).read(n[0])) if n else shutil.copyfile(c[0],d)" "%~1" "%UPD%" "%R%" 2>nul
if errorlevel 1 echo No encuentro el actualizador en lo que has arrastrado. Arrastra encima el ZIP nuevo o la carpeta nueva.
if errorlevel 1 goto fin
"%PY%" -I "%UPD%" --carpeta "%R%" "%~1"
if not errorlevel 3 goto fin
if errorlevel 4 goto fin
echo Poniendo los ficheros nuevos de Python...
robocopy "%~dp0tools\_pendiente\python" "%~dp0tools\python" /E /MOVE /NFL /NDL /NJH /NJS /NP >nul
"%PY%" -I "%UPD%" --carpeta "%R%" --comprobar
:fin
del "%UPD%" >nul 2>&1
echo.
pause
if not exist "%~dp0tools\_pendiente\Actualizar.bat" rd /s /q "%~dp0tools\_pendiente" >nul 2>&1
if exist "%~dp0tools\_pendiente\Actualizar.bat" move /y "%~dp0tools\_pendiente\Actualizar.bat" "%~f0" >nul & rd /s /q "%~dp0tools\_pendiente" >nul 2>&1 & exit /b
"""
BATS_VIEJOS = ["Abrir Rock Band Customs.bat", "Editar canciones.bat",         # nombres de versiones anteriores: se borran al actualizar
               "MAIN PLUGIN/rbcustoms plugin (instalar una vez).zip", "MAIN PLUGIN/Multijugador (las dos Deck).zip"]
LEEME = """OVERPLUGGED — canciones y multijugador para Rock Band Unplugged (PSP, EUR ULES01243)
===========================================================================

EN TRES PASOS
  1. Doble clic en «Abrir Overplugged.bat». Se abre en el navegador y comprueba tu PC.
  2. Arrastra a la página una canción: un mp3 (o ogg, flac, wav), la carpeta de una canción de Clone Hero /
     Rock Band, o un paquete de Rock Band 3. Espera a que termine (unos minutos).
  3. «Pasar a PPSSPP»: copia el plugin y las canciones a PPSSPP de este PC. Si juegas en la Steam Deck o en
     Android, copia a mano los zips de RELEASES (lo explica «MAIN PLUGIN\\LÉEME»).

Hace falta: Windows 10 u 11 de 64 bits, el juego (EUR, ULES01243) y su DLC «Constant Motion» (Dream Theater),
y la primera vez, internet. No hay que instalar nada: todo va en esta carpeta.

ANTES DE EMPEZAR (si te lo han pasado en un .zip)
  - Clic derecho en el .zip > Propiedades > marca «Desbloquear» > Aceptar. Así Windows no pone pegas luego.
  - Descomprímelo en una carpeta CORTA, por ejemplo  C:\\RBU  o la raíz del USB (D:\\). Dentro hay ficheros con
    nombres muy largos y, si la carpeta está muy dentro (Descargas\\…\\…), Windows da error de «ruta demasiado
    larga» al descomprimir o al usarla. Si aun así falla al descomprimir, usa 7-Zip.
  - Si al abrir un .bat sale «Windows protegió su PC», pulsa «Más información» > «Ejecutar de todas formas».
    Sale con cualquier programa que no se instala. El programa no toca nada fuera de esta carpeta (solo lee la
    plantilla del DLC de tu memstick de PPSSPP y, si se lo pides, copia canciones a PPSSPP).

ACTUALIZAR A UNA VERSIÓN NUEVA (sin perder tus canciones)
  - Cierra el programa (la ventana negra).
  - Arrastra el .zip nuevo (o la carpeta nueva ya descomprimida) encima de «Actualizar.bat» de ESTA carpeta y
    pulsa S. Solo cambia el programa: tus canciones, proyectos, zips de RELEASES, la plantilla del DLC y lo
    descargado (RoFormer, tarjeta gráfica) se quedan. Guarda copia de lo que cambia en tools\\_respaldo y, si
    algo no arranca, lo deja como estaba.
  - ¿Tu carpeta es antigua y no tiene «Actualizar.bat»? Copia el de la versión nueva DENTRO de tu carpeta y
    arrastra encima el .zip nuevo.
  - La versión que tienes sale en la página principal, debajo del título.

DETALLES
  La primera vez:
   - Hace falta el DLC «Constant Motion»: su partitura sirve de plantilla. El programa la busca solo en la
     memstick de PPSSPP de este PC (también si Documentos está en OneDrive). Si no la encuentra (p. ej. juegas
     en la Steam Deck), te dice qué fichero copiar y adónde (tools\\plantilla).
   - Se descarga el separador de instrumentos RoFormer (~700 MB) y, si tu tarjeta gráfica sirve, lo necesario
     para usarla (1-2,5 GB, en tools\\gpu). Luego ya no hace falta internet.

  Cuánto tarda cada canción (audio suelto):
   - «Preciso» (RoFormer, por defecto): ~1-2 min con una tarjeta gráfica compatible (NVIDIA GTX 16xx / RTX,
     AMD Radeon RX 5000 en adelante, Intel Arc) y ~20-30 min con el procesador.
   - «Rápido» (Demucs): ~2 min en cualquier PC, pero la guitarra sale bastante peor.
   La tarjeta no hay que configurarla: el programa la detecta y comprueba que separa EXACTAMENTE igual que el
   procesador; si no, usa el procesador y lo avisa.

  Exigencia (en «Opciones»): cuántas notas crea el modelo. 1 = lo normal. 1,2 para metal o mucha distorsión
  (pilla MENOS notas, pero sobran muchas menos); 0,8 para canciones más pop o «raras» (pilla MÁS notas).

  Retocar: en la página, clic en una canción de «Tus canciones» abre el editor de partituras. Al guardar, el
  zip de RELEASES se actualiza solo (luego vuelve a «Pasar a PPSSPP»).

  Atajos sin navegador: arrastra el audio encima de «Importar canción.bat» (o de la versión «rápido»). Se pueden
  arrastrar canciones con «&», «!» o acentos en el nombre. Lo mejor sigue siendo llamar al audio
  «Artista - Título.mp3», porque de ahí salen el artista y el título en el juego.

PASÁRSELO A OTRA PERSONA
  Doble clic en «Preparar para compartir.bat»: crea, junto a esta carpeta, «Overplugged v1.1.1.zip» con solo
  el programa. NO lleva tus canciones, ni la plantilla de tu DLC, ni lo descargado para tu tarjeta gráfica (cada
  PC descarga lo suyo). No pases la carpeta tal cual: llevaría todo eso.
  Las canciones terminadas (los zips de RELEASES) se pueden pasar aparte a quien tenga el juego.

CARPETAS
  MAIN PLUGIN    «Plugins (instalar una vez).zip», las instrucciones para copiar a mano y dos instaladores que lo
                 hacen solos y activan en PPSSPP «Plugins» y la red: «Instalar en Steam Deck o Linux.sh» y
                 «Instalar en Windows.bat» (en este PC también lo hace «Pasar a PPSSPP»). Trae los dos plugins:
                 rbcustoms (las customs) y el multijugador (2 consolas; si el otro no tiene la canción, se le
                 pasa sola y al final elige quedársela o borrarla). Para jugar a dos, va en las DOS consolas.
                 Se entra desde la fila «MULTIJUGADOR» del menú principal (donde estaba la tienda): abre una
                 pantalla del propio juego con CREAR PARTIDA / UNIRSE A UNA PARTIDA / SALIR. Las dos consolas se
                 encuentran solas en la red de casa (la misma Wi-Fi): no hace falta poner ninguna IP en PPSSPP.
                 También trae el MODO PRÁCTICA: al fallar una canción, «PRÁCTICA» repite el tramo que elijas.
                 Si tenías el plugin viejo «rbpractice», borra la carpeta PSP\\PLUGINS\\rbpractice.
  RELEASES       las canciones terminadas, un .zip por canción: es lo que va a PPSSPP
  Canciones      lo que arrastras a la página se guarda aquí (también puedes dejar aquí canciones a mano)
  tools          el programa (Python, modelos, Demucs) y, en tools\\proyectos, el trabajo de cada canción para
                 el editor (~150 MB por canción; si lo borras, esa canción ya no se puede retocar).
                 En tools\\gpu queda lo descargado para tu tarjeta (1-4 GB) y en tools\\modelos_sep el separador.
"""


def _copia(s, d):
    """Como copy2, pero sin tocar lo que ya está igual (más rápido, y no falla si la portátil está abierta y usa ese
    fichero: pasó con el editor portátil abierto y las DLL de su Python, 2026-11-27)."""
    try:
        if os.path.getsize(s) == os.path.getsize(d) and int(os.path.getmtime(s)) == int(os.path.getmtime(d)):
            return d
    except OSError:
        pass
    return shutil.copy2(s, d)


def copiar_arbol(src, dst, ignorar=None):
    shutil.copytree(src, dst, symlinks=False, dirs_exist_ok=True, copy_function=_copia,
                    ignore=ignorar or shutil.ignore_patterns("__pycache__", "*.pyc"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not PY_BASE or not os.path.isdir(PY_BASE): raise SystemExit(f"no encuentro el Python base: {PY_BASE}")
    os.makedirs(DEST, exist_ok=True)
    T = os.path.join(DEST, "tools")
    # 1. Python: el base (sin sus paquetes) + los paquetes del venv
    py = os.path.join(T, "python")
    print("Python…", flush=True)
    for f in os.listdir(PY_BASE):
        s = os.path.join(PY_BASE, f)
        if f in PY_FUERA: continue
        if f == "Lib":
            os.makedirs(os.path.join(py, "Lib"), exist_ok=True)
            for g in os.listdir(s):
                if g in LIB_FUERA: continue
                (copiar_arbol if os.path.isdir(os.path.join(s, g)) else (lambda a, b: _copia(a, os.path.join(b, os.path.basename(a)) if os.path.isdir(b) else b)))(
                    os.path.join(s, g), os.path.join(py, "Lib", g))
        elif os.path.isdir(s): copiar_arbol(s, os.path.join(py, f))
        else: os.makedirs(py, exist_ok=True); _copia(s, os.path.join(py, f))
    print("paquetes (torch, demucs…)…", flush=True)
    copiar_arbol(VENV_SP, os.path.join(py, "Lib", "site-packages"),
                 shutil.ignore_patterns("__pycache__", "*.pyc", "direct_url.json"))   # pip SÍ: descarga el paquete de la tarjeta
    # 2. el programa
    print("programa y modelos…", flush=True)
    for f in glob.glob(os.path.join(HERE, "*.py")) + [os.path.join(HERE, x) for x in
                                                     ("editor.html", "ref_header.at3", "ref_preview_header.at3")]:
        if os.path.basename(f) not in NO_TOOLS: shutil.copy2(f, T)
    copiar_arbol(os.path.join(HERE, "atracdenc"), os.path.join(T, "atracdenc"))
    el = json.load(open(os.path.join(HERE, "modelos", "elegidos.json"), encoding="utf-8"))
    os.makedirs(os.path.join(T, "modelos"), exist_ok=True)
    for f in os.listdir(os.path.join(HERE, "modelos")):
        shutil.copy2(os.path.join(HERE, "modelos", f), os.path.join(T, "modelos", f))
    os.makedirs(os.path.join(T, "plantilla"), exist_ok=True)        # vacía: se rellena con el DLC del usuario
    # 3. pesos de Demucs (sin enlaces simbólicos: refs + snapshots con los ficheros de verdad)
    dst = os.path.join(T, "hf", "hub", os.path.basename(HF_DEMUCS))
    for sub in ("refs", "snapshots"):
        copiar_arbol(os.path.join(HF_DEMUCS, sub), os.path.join(dst, sub))
    # 4. carpetas, .bat e instrucciones
    for d in ("RELEASES", "MAIN PLUGIN", "Canciones", os.path.join("tools", "proyectos")):
        os.makedirs(os.path.join(DEST, d), exist_ok=True)
    open(os.path.join(DEST, "Importar canción.bat"), "w", encoding="utf-8", newline="\r\n").write(BAT_IMPORTAR)
    open(os.path.join(DEST, BAT_PRINCIPAL), "w", encoding="utf-8", newline="\r\n").write(BAT_EDITAR)
    for v in BATS_VIEJOS:
        if os.path.exists(os.path.join(DEST, v)): os.remove(os.path.join(DEST, v))
    open(os.path.join(DEST, "Importar canción (rápido, Demucs).bat"), "w", encoding="utf-8", newline="\r\n").write(BAT_RAPIDO)
    open(os.path.join(DEST, "Preparar para compartir.bat"), "w", encoding="utf-8", newline="\r\n").write(BAT_COMPARTIR)
    open(os.path.join(DEST, "Actualizar.bat"), "w", encoding="utf-8", newline="\r\n").write(BAT_ACTUALIZAR)
    shutil.copy2(os.path.join(HERE, "VERSION.txt"), os.path.join(T, "VERSION.txt"))
    # restos de versiones anteriores que ya no se usan (gpu-libs: librerías del Python de ComfyUI del PC de desarrollo)
    for viejo in ("gpu-libs",):
        if os.path.isdir(os.path.join(T, viejo)):
            print(f"quitando tools\\{viejo} (ya no se usa)…", flush=True)
            shutil.rmtree(os.path.join(T, viejo), ignore_errors=True)
    # RoFormer (el separador por defecto): sus pesos (~700 MB) SOLO con ROFORMER=1, porque su licencia no está clara: la
    # copia que se comparte va sin ellos y se descargan la primera vez (hace falta internet). La tarjeta gráfica no va
    # en la copia: cada PC descarga su paquete la primera vez (gpu_pack.py, tools\gpu)
    if os.environ.get("ROFORMER") == "1" and os.path.isdir(os.path.join(HERE, "modelos_sep")):
        print("pesos de RoFormer (copia personal)…", flush=True)
        copiar_arbol(os.path.join(HERE, "modelos_sep"), os.path.join(T, "modelos_sep"))
    open(os.path.join(DEST, "LÉEME.txt"), "w", encoding="utf-8-sig", newline="\r\n").write(LEEME)
    for f in ("LICENSE", "THIRD_PARTY.md"):                          # licencia y créditos, siempre con el programa
        shutil.copy2(os.path.join(os.path.dirname(HERE), f), os.path.join(DEST, f))
    sys.path.insert(0, HERE)
    import importar as I
    I.PORTATIL = True; I.PARA_DECK = os.path.join(DEST, "RELEASES"); I.PLUGIN_DIR = os.path.join(DEST, "MAIN PLUGIN")
    I.PLUGIN_NOMBRE = "Plugins (instalar una vez).zip"; I.preparar_para_deck()
    # UN solo zip de plugins: rbcustoms + rbmulti (usuario 2026-12-10: no repetir rbcustoms en dos zips). Sale del zip
    # del multijugador de PARA LA DECK, solo lo de PSP/ («Pasar a PPSSPP» rechaza cualquier otra cosa en el zip)
    multi = os.path.join(CUSTOMS, "PARA LA DECK", "MULTIJUGADOR + CUSTOMS (v11 + customs 0.7, las dos Deck).zip")
    dst = os.path.join(DEST, "MAIN PLUGIN", I.PLUGIN_NOMBRE)
    with zipfile.ZipFile(multi) as zi, zipfile.ZipFile(dst + ".tmp", "w", zipfile.ZIP_DEFLATED) as zo:
        nombres = [n for n in zi.namelist() if n.startswith("PSP/") and not n.endswith("/")]
        for falta in ("PSP/PLUGINS/rbcustoms/rbcustoms.prx", "PSP/PLUGINS/rbmulti/rbmulti.prx", "PSP/PLUGINS/rbmulti/intro.snd"):
            if falta not in nombres: raise SystemExit(f"el zip del multijugador no trae {falta}")
        for n in nombres: zo.writestr(n, zi.read(n))
    if os.path.exists(I.PLUGIN_ZIP) and zipfile.ZipFile(I.PLUGIN_ZIP).read("PSP/PLUGINS/rbcustoms/rbcustoms.prx") \
            != zipfile.ZipFile(dst + ".tmp").read("PSP/PLUGINS/rbcustoms/rbcustoms.prx"):
        print("AVISO: el rbcustoms del zip del multijugador no es el último (dist/rbcustoms_plugin.zip): rehaz ese zip")
    os.replace(dst + ".tmp", dst)
    # instaladores del zip de plugins (copian a la memstick y activan Plugins y red): Windows (CRLF) y Linux/Deck (LF)
    for f, nl in (("Instalar en Windows.bat", "\r\n"), ("Instalar en Steam Deck o Linux.sh", "\n")):
        t = open(os.path.join(HERE, "instaladores", f), encoding="utf-8").read().replace("\r\n", "\n")
        open(os.path.join(DEST, "MAIN PLUGIN", f), "w", encoding="utf-8", newline=nl).write(t)
    for v in BATS_VIEJOS:
        if os.path.exists(os.path.join(DEST, v)): os.remove(os.path.join(DEST, v))
    tam = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(DEST) for f in fs)
    print(f"listo: {DEST}  ({tam / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
