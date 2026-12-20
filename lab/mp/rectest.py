import sys, os, time, subprocess
sys.argv = ["x", "rec_tmp", "0"]
s = open('mptest.py', encoding='utf-8').read(); exec(s[:s.index("a=C(1); time.sleep(3)")])
import ctypes
from ctypes import wintypes
u = ctypes.windll.user32
def wins(pid):
    r = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def f(h, _):
        p = wintypes.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h): r.append(h)
        return True
    u.EnumWindows(f, 0)
    return r
a = C(1)
try:
    a.conn(); time.sleep(10)
    out = r"E:\Claude Code\RockBandModded\demo_video\rectest"
    r = subprocess.run([r"C:/Program Files/Git/bin/bash.exe", "-lc", f'um win record --pid {a.p.pid} --hwnd {wins(a.p.pid)[0]} --out "{out}" --seconds 8 --fps 30'], capture_output=True, text=True)
    print(r.stdout[-1500:], r.stderr[-1500:])
finally:
    a.p.kill()
