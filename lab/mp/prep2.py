import os,subprocess,shutil
S=r"E:\Claude Code\RockBandModded\CUSTOMS\lab\ppsspp\memstick\PSP\GAME\ULES01243"
G=r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\p2\memstick\PSP\GAME"
os.rmdir(G)   # solo quita la union, no el contenido
D=G+r"\ULES01243"; os.makedirs(D+r"\MUSIC")
def j(a,b): subprocess.check_call(["cmd","/c","mklink","/J",b,a],stdout=subprocess.DEVNULL)
for f in os.listdir(S):
    if f=="MUSIC": continue
    (j if os.path.isdir(S+"\\"+f) else shutil.copy2)(S+"\\"+f,D+"\\"+f)
for f in os.listdir(S+r"\MUSIC"):
    s=S+r"\MUSIC\\"+f; d=D+r"\MUSIC\\"+f
    if f=="ZWELCOMETOTHEFAMILY": continue              # falta
    if f=="ZROSE": shutil.copytree(s,d); continue      # se cambiara la partitura
    (j if os.path.isdir(s) else shutil.copy2)(s,d)
shutil.copy2(S+r"\MUSIC\ZNANA2\ZNANA2.rbu",D+r"\MUSIC\ZROSE\ZROSE.rbu")
