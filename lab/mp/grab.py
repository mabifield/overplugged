"""Grabador de ventanas para vídeos: PrintWindow (sin robar el foco) a fotogramas constantes + sonido del proceso."""
import ctypes, ctypes.wintypes as wt, threading, time, subprocess, json, os
u = ctypes.windll.user32; g = ctypes.windll.gdi32
try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception: pass
class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long), ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD), ("a", ctypes.c_long), ("b", ctypes.c_long), ("c", wt.DWORD), ("d", wt.DWORD)]
def hwnd_of(pid):
    res = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h) and u.GetWindowTextLengthW(h) > 0: res.append(h)
        return True
    u.EnumWindows(cb, 0); return res[0] if res else None
def place(pid, x, y, cw, ch):
    """Coloca la ventana sin activarla, con el área de juego de cw x ch exactos."""
    h = wt.HWND(hwnd_of(pid))
    for _ in range(3):
        w = wt.RECT(); c = wt.RECT(); u.GetWindowRect(h, ctypes.byref(w)); u.GetClientRect(h, ctypes.byref(c))
        dw, dh = (w.right - w.left) - c.right, (w.bottom - w.top) - c.bottom
        u.SetWindowPos(h, None, x, y, cw + dw, ch + dh, 0x0010 | 0x0004); time.sleep(.3)
    c = wt.RECT(); u.GetClientRect(h, ctypes.byref(c)); return c.right, c.bottom
class Grabber:
    def __init__(s, h, W, H):
        s.h, s.W, s.H = h, W, H
        s.hdc = u.GetDC(h); s.mdc = g.CreateCompatibleDC(s.hdc); s.bmp = g.CreateCompatibleBitmap(s.hdc, W, H); g.SelectObject(s.mdc, s.bmp)
        s.bi = BIH(ctypes.sizeof(BIH), W, -H, 1, 32, 0, 0, 0, 0, 0, 0); s.buf = ctypes.create_string_buffer(W * H * 4)
    def get(s):
        if not u.PrintWindow(s.h, s.mdc, 3): return None
        g.GetDIBits(s.mdc, s.bmp, 0, s.H, s.buf, ctypes.byref(s.bi), 0); return s.buf.raw
def grab(h, W, H):
    r = wt.RECT(); u.GetClientRect(h, ctypes.byref(r)); w, hh = r.right, r.bottom
    hdc = u.GetDC(h); mdc = g.CreateCompatibleDC(hdc); bmp = g.CreateCompatibleBitmap(hdc, w, hh); g.SelectObject(mdc, bmp)
    ok = u.PrintWindow(h, mdc, 3)
    bi = BIH(ctypes.sizeof(BIH), w, -hh, 1, 32, 0, 0, 0, 0, 0, 0); buf = ctypes.create_string_buffer(w * hh * 4)
    g.GetDIBits(mdc, bmp, 0, hh, buf, ctypes.byref(bi), 0); g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(h, hdc)
    if not ok: return None
    from PIL import Image
    im = Image.frombuffer("RGBA", (w, hh), buf, "raw", "BGRA", 0, 1).convert("RGB")
    return im if im.size == (W, H) else im.resize((W, H), Image.BILINEAR)
class Rec:
    """Graba la ventana del proceso a FPS constantes (repite el último fotograma si va lento) y su sonido."""
    def __init__(s, pid, base, W, H, fps=30, audio=True):
        s.pid, s.base, s.W, s.H, s.fps = pid, base, W, H, fps; s.stop = False; s.h = hwnd_of(pid); s.n = 0; s.real = 0
        s.ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", base + ".mp4"], stdin=subprocess.PIPE)
        s.au = None
        if audio:
            ps = os.path.expandvars(r"%LOCALAPPDATA%\universal-modder\tools\ProcLoopback.ps1")
            s.au = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps, "-TargetPid", str(pid), "-Out", base + ".audio.raw"],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            s.hdr = json.loads(s.au.stdout.readline() or "{}"); s.t_audio = time.time()
        s.t0 = time.time(); s.marks = []
        s.th = threading.Thread(target=s.run, daemon=True); s.th.start()
    def run(s):
        last = None; G = Grabber(s.h, s.W, s.H)
        while not s.stop:
            due = s.t0 + s.n / s.fps
            if time.time() < due: time.sleep(due - time.time()); continue
            im = G.get()
            if im is not None: last = im; s.real += 1
            if last is None: last = bytes(s.W * s.H * 4)
            # si nos hemos retrasado, repetimos el fotograma para que el vídeo siga al reloj
            while s.t0 + s.n / s.fps <= time.time():
                s.ff.stdin.write(last); s.n += 1
    def mark(s, txt): s.marks.append((round(time.time() - s.t0, 2), txt)); print(f"[{time.time()-s.t0:6.1f}] {txt}", flush=True)
    def close(s):
        s.stop = True; s.th.join(); s.ff.stdin.close(); s.ff.wait()
        if s.au:
            s.au.stdin.write("\n"); s.au.stdin.flush(); s.au.wait(20)
        json.dump(dict(t0_wall=s.t0, audio_offset_s=round((s.t_audio - s.t0) if s.au else 0, 3), marks=s.marks, frames=s.n, real=s.real,
                       **(s.hdr if s.au else {})), open(s.base + ".json", "w"), indent=1)
        print("grabado", s.base, s.n / s.fps, "s,", s.real, "capturas reales", flush=True)
    def mux(s, out, vol=1.0):
        j = json.load(open(s.base + ".json")); off = j["audio_offset_s"]
        a = ["-f", "f32le", "-ar", "48000", "-ac", "2", "-itsoffset", str(off), "-i", s.base + ".audio.raw"] if s.au else []
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", s.base + ".mp4", *a, "-c:v", "copy", *(["-c:a", "aac", "-b:a", "192k", "-shortest"] if s.au else []), out], check=True)
