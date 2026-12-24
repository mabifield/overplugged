import subprocess, time, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
def abiertos():
    o = subprocess.run(["powershell","-NoProfile","-Command","Get-CimInstance Win32_Process -Filter \"Name='PPSSPPWindows64.exe'\" | % { \"$($_.ProcessId)|$($_.CommandLine)\" }"],capture_output=True,text=True).stdout
    return [(int(l.split("|")[0]), n) for l in o.splitlines() for n in ("p1","p2") if "lab\\mp\\"+n+"\\" in l]
def muda(n):
    t = open(f"{n}/memstick/PSP/SYSTEM/ppsspp.ini", encoding="utf-8-sig").read(); return "[Sound]\nEnable = False" in t
while not os.path.exists("r16_vsfull.log"): time.sleep(1)
vistas = set(); fin = time.time() + 90
while time.time() < fin and len(vistas) < 2:
    for pid, n in abiertos():
        if muda(n): vistas.add(n)
        else: print("SUENA", n, "-> cerradas"); [subprocess.run(["taskkill","/F","/PID",str(p)]) for p, _ in abiertos()]; sys.exit(1)
    time.sleep(.5)
print("mudas:", sorted(vistas))
