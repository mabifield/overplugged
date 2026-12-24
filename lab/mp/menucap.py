import sys; OUTD=sys.argv[1]
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
cs=arranca((1,)); a=cs[0]
try:
    for _ in range(5): a.press("down")
    for i in range(12): a.shot(f"m{i:02d}"); time.sleep(.3)
finally: cierra(cs)
