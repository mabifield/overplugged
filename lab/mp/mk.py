import os,shutil,subprocess,re
L=r"E:\Claude Code\RockBandModded\CUSTOMS\lab"; S=L+r"\ppsspp"
MP=r"E:\Claude Code\SteamDeck-RockBandMP\rbu-multiplayer-unstable\dist\rbmulti"
for n,port,off,mac in((1,45681,10000,"3c:89:e3:55:ed:11"),(2,45682,10000,"3c:89:e3:55:ed:22")):
    D=L+rf"\mp\p{n}"
    if os.path.exists(D): raise SystemExit("ya existe "+D)
    os.makedirs(D)
    for f in os.listdir(S):
        if f=="memstick":continue
        (shutil.copytree if os.path.isdir(S+"\\"+f) else shutil.copy2)(S+"\\"+f,D+"\\"+f)
    P=D+r"\memstick\PSP"; SP=S+r"\memstick\PSP"; os.makedirs(P+r"\PLUGINS")
    for d in("SAVEDATA","SYSTEM"): shutil.copytree(SP+"\\"+d,P+"\\"+d,ignore=shutil.ignore_patterns("DUMP","log.txt"))
    # canciones: enlace a las del laboratorio (solo lectura para el juego)
    subprocess.check_call(["cmd","/c","mklink","/J",P+r"\GAME",SP+r"\GAME"])
    shutil.copytree(SP+r"\PLUGINS\rbcustoms",P+r"\PLUGINS\rbcustoms",ignore=shutil.ignore_patterns("log.txt"))
    shutil.copytree(MP,P+r"\PLUGINS\rbmulti")
    ini=P+r"\SYSTEM\ppsspp.ini"; t=open(ini,encoding="utf-8-sig").read()
    print(re.findall(r"(?m)^(?:RemoteISOPort|EnablePlugins|FirstRun|FileLogging).*",t))
    for k,v in dict(NickName=f"P{n}",MacAddress=mac,EnableWlan="True",EnableAdhocServer=str(n==1),proAdhocServer="127.0.0.1",RemoteISOPort=port,PortOffset=off).items():
        t,c=re.subn(rf"(?m)^{k} =.*",f"{k} = {v}",t); assert c,k
    open(ini,"w",encoding="utf-8-sig").write(t)
