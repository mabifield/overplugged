"""Prueba de rbu_red: dos agentes eligen servidor solos y luego P1/P2 se enlazan por la pantalla nativa.
redtest.py <salida>"""
import os, re, shutil, subprocess, sys, time
B = r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"
AG = r"E:\Claude Code\SteamDeck-RockBandMP\rbu-multiplayer-unstable\dist\rbmulti\red\rbu_red.py"
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
INI = {n: B + rf"\p{n}\memstick\PSP\SYSTEM\ppsspp.ini" for n in (1, 2)}
EXE = {n: B + rf"\p{n}\PPSSPPWindows64.exe" for n in (1, 2)}
t0 = time.time()
def log(*a): print(f"{time.time()-t0:6.1f}", *a, flush=True)
def red(n):
    t = open(INI[n], encoding="utf-8").read()
    return {k: re.search(rf"^{k} = (.*)$", t, re.M).group(1) for k in ("EnableWlan", "EnableAdhocServer", "proAdhocServer")}
def poner(n, srv, ip):
    t = open(INI[n], encoding="utf-8").read()
    t = re.sub(r"^EnableAdhocServer = .*$", f"EnableAdhocServer = {srv}", t, flags=re.M)
    t = re.sub(r"^proAdhocServer = .*$", f"proAdhocServer = {ip}", t, flags=re.M)
    open(INI[n], "w", encoding="utf-8", newline="").write(t)
for n in (1, 2): shutil.copy(INI[n], INI[n] + ".antes_redtest")
ok = True
ags = []
try:
    poner(1, "False", "10.9.9.9"); poner(2, "True", "1.2.3.4")          # estado basura de partida
    for n in (1, 2):
        f = open(os.path.join(OUT, f"agente{n}.log"), "w", encoding="utf-8")
        ags.append(subprocess.Popen([sys.executable, "-u", AG, "--ini", INI[n], "--exe", EXE[n]], stdout=f, stderr=subprocess.STDOUT))
    time.sleep(10)
    r = {n: red(n) for n in (1, 2)}; log("tras 10 s:", r)
    servs = [n for n in (1, 2) if r[n]["EnableAdhocServer"] == "True"]
    ips = {r[n]["proAdhocServer"] for n in (1, 2)}
    c1 = len(servs) == 1 and len(ips) == 1 and not ips & {"10.9.9.9", "1.2.3.4", "127.0.0.1", "localhost"}
    log(("BIEN  " if c1 else "FALLO ") + f"un solo servidor (P{servs}) y las dos apuntan a la misma IP de la red local {ips}")
    ok &= c1
    # enlace real por la pantalla nativa con esos ajustes (los agentes siguen vivos: no deben tocar nada)
    p = subprocess.run([sys.executable, "-u", B + r"\nativo_enlace.py", OUT], capture_output=True, text=True, encoding="utf-8", errors="replace")
    open(os.path.join(OUT, "enlace.log"), "w", encoding="utf-8").write(p.stdout + p.stderr)
    c2 = "OK enlazados por la pantalla nativa" in p.stdout
    log(("BIEN  " if c2 else "FALLO ") + "P1 crea y P2 se une por la pantalla nativa con el servidor elegido")
    ok &= c2
    r2 = {n: red(n) for n in (1, 2)}
    c3 = r2 == r
    log(("BIEN  " if c3 else "FALLO ") + "ajustes iguales tras la partida (PPSSPP abierto: el agente no los toca)")
    ok &= c3
finally:
    for g in ags: g.kill()
    for n in (1, 2): shutil.copy(INI[n] + ".antes_redtest", INI[n])
log("RESULTADO:", "TODO BIEN" if ok else "HAY FALLOS")
