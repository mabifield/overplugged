import sys, time
sys.argv = ["x", "rec_tmp", "0"]
s = open('mptest.py', encoding='utf-8').read(); exec(s[:s.index("a=C(1); time.sleep(3)")])
from grab import *
a = C(1)
try:
    a.conn(); time.sleep(4); print(place(a.p.pid, 0, 0, 1440, 816)); time.sleep(6)
    h = hwnd_of(a.p.pid); r = wt.RECT(); u.GetClientRect(h, ctypes.byref(r)); print("cliente", r.right, r.bottom)
    t = time.time(); k = 0
    G = Grabber(h, 1440, 816)
    while time.time() - t < 3: G.get(); k += 1
    print("capturas/s", k / 3)
    R = Rec(a.p.pid, r"E:\Claude Code\RockBandModded\demo_video\t1", 1440, 816)
    a.press("cross"); time.sleep(10); R.close(); R.mux(r"E:\Claude Code\RockBandModded\demo_video\t1_mux.mp4")
finally:
    a.p.kill()
