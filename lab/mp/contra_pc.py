"""Jugar COOP / VERSUS en este PC contra una segunda copia que toca sola.  contra_pc.py [1|2|3] [deck]
deck = P1 es una consola de verdad en la red de casa (crea ella la partida); aquí solo se abre el rival. Se para con parar.txt o Ctrl+C.
P1 = ventana normal del usuario. P2 = escritorio oculto de Windows, sin sonido y sin leer el mando ni el teclado.
RBU_PRUEBA=1: las dos ocultas y mudas (para probar esto sin molestar). Al cerrar la ventana de P1 se cierra todo."""
import ctypes as C_, ctypes.wintypes as W, os, re, shutil, struct, subprocess, sys, time, random
sys.path.insert(0, r"E:\Claude Code\RockBandModded\work\scripts")
from ppdbg import PPDbg
B = os.path.dirname(os.path.abspath(__file__)); ISO = r"E:\Claude Code\RockBandModded\Rock Band Unplugged EUR.PSP-LoCAL.iso"
PRUEBA = os.environ.get("RBU_PRUEBA") == "1"; DECK = "deck" in sys.argv; PARAR = os.path.join(B, "parar.txt")
PH = ['OFF', 'MENU', 'LINK', 'PICK', 'SETUP', 'LOAD', 'HOLD', 'PLAY', 'PAUSE', 'END', 'KEEP']
u = C_.WinDLL("user32"); k = C_.WinDLL("kernel32", use_last_error=True)
u.CreateDesktopW.restype = W.HANDLE; u.CreateDesktopW.argtypes = [W.LPCWSTR, W.LPCWSTR, C_.c_void_p, W.DWORD, W.DWORD, C_.c_void_p]
class SI(C_.Structure): _fields_ = [('cb', W.DWORD), ('r', W.LPWSTR), ('desk', W.LPWSTR), ('t', W.LPWSTR)] + [(n, W.DWORD) for n in 'x y xs ys xc yc fa fl'.split()] + [('sw', W.WORD), ('r2', W.WORD), ('p', C_.c_void_p), ('i', W.HANDLE), ('o', W.HANDLE), ('e', W.HANDLE)]
class PI(C_.Structure): _fields_ = [('hp', W.HANDLE), ('ht', W.HANDLE), ('pid', W.DWORD), ('tid', W.DWORD)]
k.TerminateProcess.argtypes = [W.HANDLE, W.UINT]; k.GetExitCodeProcess.argtypes = [W.HANDLE, C_.c_void_p]
class Oculto:
    def __init__(s, args):
        s.desk = u.CreateDesktopW("rbu_rival", None, None, 0, 0x10000000, None); assert s.desk, "no se pudo crear el escritorio oculto"
        si = SI(); si.cb = C_.sizeof(SI); si.desk = "WinSta0\\rbu_rival"; pi = PI()
        if not k.CreateProcessW(None, C_.create_unicode_buffer(subprocess.list2cmdline(args)), None, None, False, 0, None, None, C_.byref(si), C_.byref(pi)): raise C_.WinError(C_.get_last_error())
        s.h = W.HANDLE(pi.hp); s.pid = pi.pid
    def poll(s): c = W.DWORD(); k.GetExitCodeProcess(s.h, C_.byref(c)); return None if c.value == 259 else c.value
    def kill(s): k.TerminateProcess(s.h, 1)

t0 = time.time()
def log(*a): print(f"{time.time() - t0:6.1f}", *a, flush=True)
def sysd(n, f): return os.path.join(B, f"p{n}", "memstick", "PSP", "SYSTEM", f)
FICH = [(n, f) for n in (1, 2) for f in ("ppsspp.ini", "controls.ini")]
def restaura():
    for n, f in FICH:
        if os.path.exists(sysd(n, f) + ".juego"): shutil.copy2(sysd(n, f) + ".juego", sysd(n, f)); os.remove(sysd(n, f) + ".juego")
def prepara():
    restaura()                                            # por si la vez anterior se cortó a medias
    for n, f in FICH: shutil.copy2(sysd(n, f), sysd(n, f) + ".juego")
    def ini(n, **kv):
        t = open(sysd(n, "ppsspp.ini"), encoding="utf-8-sig", newline="").read()
        for a, v in kv.items(): t, c = re.subn(rf"(?m)^{a} =[^\r\n]*", f"{a} = {v}", t); assert c == 1, (a, c)
        open(sysd(n, "ppsspp.ini"), "w", encoding="utf-8-sig", newline="").write(t)
    # 127.0.0.1 = direcciones de bucle local; con otro servidor PPSSPP usa la IP real (el plugin enlaza por la LAN, no se conecta a él)
    if DECK: ini(2, proAdhocServer="socom.cc", EnableAdhocServer="False")
    ini(2, NickName="PC", GameVolume=0, PauseOnLostFocus="False"); t = open(sysd(2, "ppsspp.ini"), encoding="utf-8-sig", newline="").read()
    t, c = re.subn(r"(\[Sound\]\r?\nEnable = )True", r"\1False", t); assert c == 1; open(sysd(2, "ppsspp.ini"), "w", encoding="utf-8-sig", newline="").write(t)
    # sin controles: si no, el rival oculto obedecería también al mando del usuario
    t = open(sysd(2, "controls.ini"), encoding="utf-8-sig").read(); open(sysd(2, "controls.ini"), "w", encoding="utf-8-sig").write(re.sub(r"(?m)^(.+?) =.*$", r"\1 =", t))
    if PRUEBA:
        ini(1, GameVolume=0); t = open(sysd(1, "ppsspp.ini"), encoding="utf-8-sig", newline="").read()
        t, c = re.subn(r"(\[Sound\]\r?\nEnable = )True", r"\1False", t); assert c == 1; open(sysd(1, "ppsspp.ini"), "w", encoding="utf-8-sig", newline="").write(t)
    else: ini(1, NickName="TU", WindowX=120, WindowY=80, WindowWidth=1376, WindowHeight=830)

class Copia:
    def __init__(s, n, oculto):
        a = [os.path.join(B, f"p{n}", "PPSSPPWindows64.exe"), ISO]; s.n = n; s.p = Oculto(a) if oculto else subprocess.Popen(a); s.base = None
    def conn(s):
        for _ in range(60):
            if s.p.poll() is not None: raise SystemExit(f"La copia {s.n} se ha cerrado")
            try: s.d = PPDbg(45680 + s.n); return
            except OSError: time.sleep(1)
        raise SystemExit(f"La copia {s.n} no responde")
    def find(s):
        for _ in range(40):
            m = [m for m in s.d.call("hle.module.list")["modules"] if m["name"] == "rbmulti"]
            if m:
                i = s.d.read(m[0]["address"], m[0]["size"]).find(b"DBG!RMBU")
                if i >= 0: s.base = m[0]["address"] + i; return
            time.sleep(1)
        raise SystemExit("No encuentro el plugin multijugador")
    def st(s):
        r = s.d.read(s.base + 36, 104); v = struct.unpack("<18I", r[:72])
        return dict(phase=PH[v[0]] if v[0] < len(PH) else str(v[0]), my=v[2], peers=v[6], top=r[72:104].split(b"\0")[0].decode("latin1"))
    def ticks(s): return s.d.call("cpu.status")["ticks"]
    def vs(s): return dict(zip(("versus", "own", "peer", "failed", "php"), struct.unpack("<5I", s.d.read(s.base + 204, 20))))
    def w(s, a, v): s.d.call("memory.write_u32", address=a, value=v & 0xffffffff)
    def cmd(s, n, *a):
        for i, x in enumerate(list(a) + [0] * (6 - len(a))): s.w(s.base + 12 + 4 * i, x)
        s.w(s.base + 8, n); time.sleep(.3)
    def press(s, b):
        s.d.call("input.buttons.send", buttons={b: True}); time.sleep(.12); s.d.call("input.buttons.send", buttons={b: False}); time.sleep(.25)
    def piloto(s, on): v = s.d.u32(0x08b7d808); (v & 1) != on and s.w(0x08b7d808, v & ~1 | on)

def rival(b, nivel, vivo):
    """Un paso por vuelta: se une, acepta, toca. nivel 1 perfecto, 2 normal (se despista un rato cada tanto), 3 se cae."""
    ant = None; pil = None; vel = None; tend = 0; despiste = 0; ini = 0; caer = False
    while vivo():
        s = b.st(); ph = s["phase"]
        if ph != "PLAY":
            pil = None
            if vel: v = (b.ticks() - vel[1]) / (time.time() - vel[0]) / 333e6 * 100; vel = None; log(f"Velocidad del rival en la canción: {v:.1f} %")
        elif not vel: vel = (time.time(), b.ticks())
        if (ph, s["peers"]) != ant:
            if ph == "PLAY" and (ant or [""])[0] != "PAUSE": ini = time.time(); despiste = ini + random.uniform(15, 25); caer = False; log("El rival está tocando en", "VERSUS" if b.vs()["versus"] else "COOP")
            elif ph == "PICK" and s["peers"]: log("Conectados: elige canción")
            elif ph == "END": log("El rival está en su resumen")
            ant = (ph, s["peers"])
        if ph != "END": tend = 0
        if ph == "OFF" and s["top"] == "MainMenu": b.cmd(4, 2)
        elif ph == "OFF": b.press("cross")
        elif ph == "PLAY":
            g = b.d.u32(0x08b7d828)
            if 0x08800000 <= g < 0x0c000000:
                # leer la memoria FRENA al rival y entonces la Deck se para a esperarlo (medido 2026-12-23: 94 % con muchas lecturas):
                # una sola lectura por vuelta, y el piloto solo se escribe cuando cambia
                t = time.time(); m = b.d.read(g + 0xb8, 0x664 + 4 - 0xb8); q = lambda o: struct.unpack_from("<I", m, o - 0xb8)[0]
                caida = q(0x664) & 0x200 or any(q(0xb8 + i * 0x130) for i in range(4) if s["my"] >> i & 1)
                if nivel == 3 and not caer and t - ini > 30:
                    caer = True; log("El rival deja de tocar: se va a caer")
                    for i in range(4):
                        if s["my"] >> i & 1: b.w(g + 0xd0 + i * 0x130, struct.unpack("<I", struct.pack("<f", .03))[0])
                toca = not caida and not caer
                if nivel == 2 and t > despiste:
                    toca = False
                    if t > despiste + 2: despiste = t + random.uniform(15, 25)
                if toca != pil: b.piloto(int(bool(toca))); pil = toca   # con el piloto puesto al caer, el juego se clava: se suelta
        elif ph == "END":
            if not tend: tend = time.time()
            elif time.time() - tend > 8: b.press("cross"); tend = time.time() - 5
        elif ph == "KEEP": b.press("start"); b.press("cross")   # canciones recibidas: lo que venga marcado (Start = seguir)
        time.sleep(1)

def main(vivo=None):
    nivel = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] in "123" else 2
    prepara(); cs = []
    try:
        log("Abriendo el rival (oculto y sin sonido)…")
        if DECK:
            if os.path.exists(PARAR): os.remove(PARAR)
            a = None
        else: a = Copia(1, PRUEBA); cs.append(a); time.sleep(3)
        b = Copia(2, True); cs.append(b); b.conn(); time.sleep(8); b.press("cross"); time.sleep(8); b.find()
        for _ in range(40):
            if b.st()["top"] == "MainMenu": break
            b.press("cross"); time.sleep(2.5)
        log("El rival está listo. " + ("En la Deck" if DECK else "En tu ventana") + ": MULTIJUGADOR > CREAR PARTIDA; él se une solo.")
        if DECK: return rival(b, nivel, lambda: b.p.poll() is None and not os.path.exists(PARAR))
        rival(b, nivel, (lambda: a.p.poll() is None and b.p.poll() is None) if vivo is None else (lambda: vivo(a, b)))
    except (ConnectionError, OSError) as e: log("Se ha cortado la conexión con el rival:", e)
    finally:
        for c in cs:
            if c.p.poll() is None: c.p.kill()
        time.sleep(1.5); restaura(); log("Cerrado y todo como estaba.")
if __name__ == "__main__": main()
