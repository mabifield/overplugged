"""Intro de la pantalla de inicio, congelada en instantes concretos y comparada con la maqueta. introtest.py <salida> [ms...]"""
import sys; OUTD=sys.argv[1]; TS=[int(x) for x in sys.argv[2:]] or [1310,1760,2000,2900,3100,3230,3290,3430,3900]
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
from PIL import Image; import subprocess
for f in ("rbmulti.prx","intro.snd"): shutil.copy2(rf"E:\Claude Code\SteamDeck-RockBandMP\rbu-multiplayer-unstable\dist\rbmulti\{f}",B+rf"\p1\memstick\PSP\PLUGINS\rbmulti\{f}")
if os.environ.get("AUDIO"):                                          # graba el sonido del juego a fichero, con el volumen a 0 (no suena nada)
    import re; ip=B+r"\p1\memstick\PSP\SYSTEM\ppsspp.ini"; x=open(ip,encoding="utf-8-sig",newline="").read(); assert "GameVolume = 0" in x
    x=re.sub(r"(\[Sound\]\r?\nEnable = )False",r"\1True",x); x=re.sub(r"(?m)^DumpAudio = \w+","DumpAudio = True",x); x=re.sub(r"(?m)^(UIVolume|AchievementVolume|GamePreviewVolume) = \d+",r"\1 = 0",x); open(ip,"w",encoding="utf-8-sig",newline="").write(x)
a=C(1)
try:
    a.conn(); e=time.time()+50; pul=0; ok=0
    while time.time()<e:
        try: s=[n for _,n in stack(a)]
        except Exception: s=None
        if s and s[-1]=="ConfirmationPopup" and time.time()-pul>4: pul=time.time(); time.sleep(1); a.press("cross")
        elif s and "_Logo" in s[-1]: a.press("cross"); time.sleep(.4)
        elif s and s[-1]=="StartScreen": ok=1; break
        time.sleep(.1)
    check(ok,"en la pantalla de inicio"); t0=time.time(); k=0
    while time.time()-t0<6.5: a.shot(f"vivo{k:02d}"); k+=1
    a.find(); a.cmd(40,TS[0],1)
    for t in TS:
        a.cmd(40,t,0); time.sleep(1.7 if t==TS[0] else .25+(t-ant)/1000); a.shot(f"t{t}"); ant=t
    a.cmd(40,0,0); time.sleep(1); check(top(a)=="StartScreen","sigue en la pantalla"); a.press("start"); time.sleep(4); check(top(a)=="MainMenu","START lleva al menú: "+top(a)); a.shot("menu")
    print(logs(1,("inicio","rror","ui:","GE")))
finally: cierra([a])
V=r"E:\Claude Code\RockBandModded\Logos\Inicio animado.mp4"; F=[]
for t in TS:
    x=subprocess.run(["ffmpeg","-v","error","-ss",f"{t/1000:.3f}","-i",V,"-frames:v","1","-s","640x332","-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True).stdout
    F.append((Image.open(OUTD+rf"\t{t}_p1.png").convert("RGB").resize((640,332)),Image.frombytes("RGB",(640,332),x)))
n=(len(F)+1)//2; S=Image.new("RGB",(2570,n*334))
for i,(j,m) in enumerate(F): S.paste(j,((i%2)*1290,(i//2)*334)); S.paste(m,((i%2)*1290+640,(i//2)*334))
S.save(OUTD+r"\hoja.png")
