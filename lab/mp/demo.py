"""Demostración de la descarga de customs: dos consolas a la vez. demo.py [video.mp4]  (sin vídeo: solo en directo)"""
import sys, os, time, threading, subprocess, shutil, ctypes
from ctypes import wintypes
os.chdir(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp")
VID = sys.argv[1] if len(sys.argv) > 1 else None
s = open('desctest.py', encoding='utf-8').read()
sys.argv = ['x', 'demo_tmp']
exec(s[:s.index('W, R =')])
W = "ZWELCOMETOTHEFAMILY"
if os.path.isdir(M2 + "\\" + W):
    raise SystemExit("La consola 2 ya tiene la canción: la demostración no puede empezar")
u = ctypes.windll.user32
cap = ["Arrancando las dos consolas"]
stop = False
frames = []


def wins(pid):
    r = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def f(h, _):
        p = wintypes.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h): r.append(h)
        return True
    u.EnumWindows(f, 0)
    return r


def place():
    for i, c in enumerate(cs):
        for h in wins(c.p.pid): u.SetWindowPos(wintypes.HWND(h), None, 20 + i * 930, 120, 920, 580, 0x0010 | 0x0004)   # sin activar


def rec():
    os.makedirs("demo_tmp", exist_ok=True)
    n = 0
    while not stop:
        t = time.time(); ok = True
        for c in cs:
            try: wshot(c.p, f"demo_tmp/f{n:05d}_{c.n}.png")
            except Exception: ok = False
        if ok: frames.append((t, n, cap[0])); n += 1
        time.sleep(max(0, 0.1 - (time.time() - t)))


def say(t): cap[0] = t; print("·", t, flush=True)


a = C(1); time.sleep(3); b = C(2); cs = [a, b]
try:
    for c in cs: c.conn()
    place(); time.sleep(8)
    for c in cs: c.press("cross")
    time.sleep(12)
    for c in cs: c.find()
    for k in range(20):
        ts = [c.st()['top'] for c in cs]
        if all(t == "MainMenu" for t in ts): break
        for c, t in zip(cs, ts):
            if t != "MainMenu": c.press("cross")
        time.sleep(3)
    time.sleep(2)
    if VID: threading.Thread(target=rec, daemon=True).start()
    say("Izquierda: anfitrión. Derecha: invitado, que NO tiene «Welcome to the Family»"); time.sleep(5)
    say("Se conectan"); link(); time.sleep(3)
    say("El anfitrión elige la canción")
    a.cmd(12, H(W)); a.press("cross"); until(lambda: a.st()['top'] == "QuickPlaySelect", 20, "lista"); time.sleep(4)
    a.press("cross"); until(lambda: a.st()['top'] == "Difficulty", 15, "dificultad"); time.sleep(1)
    for _ in range(3): a.press("down")
    a.press("cross"); until(lambda: all(c.st()['phase'] == 'SETUP' for c in cs), 10, "reparto")
    say("El juego avisa a los dos: al invitado le falta"); time.sleep(6)
    say("El anfitrión pulsa «Enviar canción» (conexión mala a propósito: se pierde el 10 %)")
    a.cmd(30, 10); a.press("start"); time.sleep(1.5); a.press("cross"); time.sleep(4)
    b.press("right"); time.sleep(2); b.press("right")
    until(lambda: b.st()['phase'] == 'SETUP' and md(M2 + "\\" + W) == md(M1 + "\\" + W), 90, "recibida", 1)
    say("¡Recibida! Ya se puede tocar sin reiniciar"); a.cmd(30, 0); time.sleep(5)
    say("El anfitrión pulsa «¡A tocar!»"); a.press("start"); time.sleep(.5); a.press("cross")
    until(lambda: all(c.st()['phase'] == 'PLAY' for c in cs), 120, "en marcha")
    for c in cs: c.w(0x08b7d808, c.d.u32(0x08b7d808) | 1 | 0x2000)
    say("Los dos tocan la canción (piloto automático)"); time.sleep(35)
    say("Final forzado para no tocarla entera");
    for c in cs: c.w(0x08b7d80c, 1)
    time.sleep(6)
    for _ in range(14):
        if all(c.st()['phase'] == 'PICK' for c in cs): break
        for c in cs:
            if c.st()['phase'] != 'PICK': c.press("cross")
        time.sleep(3)
    say("Salen del multijugador: el invitado decide")
    a.cmd(6); time.sleep(1); b.cmd(6); until(lambda: b.st()['phase'] == 'KEEP', 10, "pregunta"); time.sleep(8)
    say("Esta vez elige borrarla"); b.press("cross"); time.sleep(3); b.press("start"); time.sleep(1.5); b.press("cross"); time.sleep(5)
    gone = not os.path.isdir(M2 + "\\" + W)
    say("Canción borrada: todo como al principio" if gone else "ATENCIÓN: la canción no se ha borrado"); time.sleep(5)
finally:
    stop = True; time.sleep(1); kill()
if VID and frames:
    from PIL import Image, ImageDraw, ImageFont
    f1 = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 30)
    FPS = 10
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1600x580", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", VID], stdin=subprocess.PIPE)
    t0, k, j = frames[0][0], 0, 0
    last = None
    while j < len(frames):
        while j + 1 < len(frames) and frames[j + 1][0] <= t0 + k / FPS: j += 1
        if t0 + k / FPS > frames[-1][0]: break
        if last != j:
            o = Image.new('RGB', (1600, 580), (18, 14, 20)); d = ImageDraw.Draw(o)
            for i in (1, 2): o.paste(Image.open(f"demo_tmp/f{frames[j][1]:05d}_{i}.png").convert('RGB').resize((790, 468)), (5 + (i - 1) * 800, 106))
            d.text((800, 28), frames[j][2], (255, 215, 90), f1, anchor='mm')
            d.text((400, 78), "ANFITRIÓN", (255, 255, 255), f1, anchor='mm'); d.text((1200, 78), "INVITADO", (255, 255, 255), f1, anchor='mm')
            raw = o.tobytes(); last = j
        p.stdin.write(raw); k += 1
    p.stdin.close(); p.wait(); print("vídeo", k / FPS, "s", len(frames), "fotogramas")
    shutil.rmtree("demo_tmp")
