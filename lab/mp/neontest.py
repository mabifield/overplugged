"""Neón del menú principal: capturas seguidas. neontest.py <salida> [segundos]"""
import sys; OUTD=sys.argv[1]; SEG=float(sys.argv[2]) if len(sys.argv)>2 else 9
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
from PIL import Image
shutil.copy2(r"E:\Claude Code\SteamDeck-RockBandMP\rbu-multiplayer-unstable\dist\rbmulti\rbmulti.prx",B+r"\p1\memstick\PSP\PLUGINS\rbmulti\rbmulti.prx")
cs=arranca((1,)); a=cs[0]
try:
    check(top(a)=="MainMenu","en el menú"); e=time.time()+SEG; i=0; T=[]
    while time.time()<e: a.shot(f"n{i:03d}"); T.append(time.time()); i+=1
    log(i,"capturas",round(i/SEG,1),"por segundo")
    if "nav" in sys.argv:
        def esp(m,q,t=20):
            f=time.time()+t
            while time.time()<f and top(a)!=m: time.sleep(.2)
            return check(top(a)==m,q+": "+top(a))
        for _ in range(3): a.press("down")
        a.press("cross"); [(time.sleep(.12),a.shot(f"t{j}")) for j in range(5)]; esp("Options","entra en Opciones"); time.sleep(1); a.shot("opciones")
        a.press("circle"); [(time.sleep(.12),a.shot(f"v{j}")) for j in range(5)]; esp("MainMenu","vuelve al menú"); time.sleep(2); a.shot("vuelta")
        for _ in range(3): a.press("up")
        a.press("cross"); esp("QuickPlaySelect","lista de canciones"); time.sleep(3); a.shot("lista"); a.press("down"); a.press("down"); a.press("cross"); time.sleep(2)
        if top(a)=="QuickPlaySelect": a.press("cross"); time.sleep(2)
        esp("Difficulty","dificultad"); a.press("cross"); esp("HUD","carga una canción",60); time.sleep(6); a.shot("cancion")
        a.press("start"); esp("PauseMenu","pausa"); time.sleep(.6); a.press("up"); time.sleep(.4); a.shot("pausa"); a.press("cross"); time.sleep(6); log("tras salir",top(a)); a.shot("salida")
        for _ in range(12):
            if top(a)=="MainMenu": break
            if top(a)=="ConfirmationPopup": a.press("up"); a.press("cross")
            else: a.press("circle")
            time.sleep(2.5)
        check(top(a)=="MainMenu","de vuelta en el menú tras la canción: "+top(a)); time.sleep(3); a.shot("final")
    print(logs(1,("rror","ui:","GE","menu"))[-700:]); log(f"{sum(RES)}/{len(RES)}")
finally: cierra(cs)
im=[Image.open(OUTD+rf"\n{k:03d}_p1.png").convert("RGB") for k in range(i)]; W,H=im[0].size; k=H/272; x0=(W-480*k)/2
bx=[int(v) for v in (x0+215*k,0,x0+470*k,110*k)]; c=[x.crop(bx) for x in im]
def luzz(x): p=x.resize((60,26)).tobytes(); return sum(p)
mx=sorted(range(i),key=lambda q:-luzz(c[q]))[:3]; idx=sorted({min(q+d,i-1) for q in mx for d in range(4)})[:12]
w,h=c[0].size; f=640/w; S=Image.new("RGB",(3*640,4*int(h*f))); [S.paste(c[q].resize((640,int(h*f)),Image.LANCZOS),((j%3)*640,(j//3)*int(h*f))) for j,q in enumerate(idx)]; S.save(OUTD+r"\hoja.png"); print("hoja",idx)
