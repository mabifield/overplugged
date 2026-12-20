from PIL import Image,ImageDraw,ImageFont,ImageFilter
W,H=960,544
F=lambda s,b=1,i=0: ImageFont.truetype(r"C:\Windows\Fonts\%s"%("segoeuiz.ttf" if i else "segoeuib.ttf" if b else "segoeui.ttf"),s)
GOLD=(255,205,60);RED=(190,22,22);OK=(90,230,90);DIM=(185,175,180);WARN=(255,90,70);BL=(110,185,255)
def base(n,dark=0):
    im=Image.open(n).convert('RGB')
    im=im.resize((W,H),Image.LANCZOS)
    if dark: im=Image.blend(im.filter(ImageFilter.GaussianBlur(3)),Image.new('RGB',(W,H)),dark)
    return im
def T(d,x,y,s,t,c=(255,255,255),a='la',b=1,i=0): d.text((x,y),t,c,F(s,b,i),anchor=a,stroke_width=1 if b else 0,stroke_fill=(0,0,0))
def head(d,x,y,w,t):
    d.polygon([(x+10,y),(x+w,y),(x+w-22,y+44),(x-4,y+44)],fill=RED,outline=GOLD,width=3); T(d,x+24,y+22,26,t,a='lm',i=1)
def panel(d,x,y,w,h,t):
    d.rectangle([x,y,x+w,y+h],fill=(24,8,16),outline=(235,225,230),width=2); head(d,x-12,y-20,min(w,F(26,1,1).getlength(t)+70),t)
def bar(d,x,y,w,h,f):
    d.rectangle([x,y,x+w,y+h],fill=(45,35,42),outline=(230,220,225),width=2); d.rectangle([x+3,y+3,x+3+(w-6)*f,y+h-3],fill=(225,165,35)); 
def btn(d,x,y,w,t,c=RED,o=GOLD):
    d.rectangle([x,y,x+w,y+42],fill=c,outline=o,width=3); T(d,x+w/2,y+21,23,t,a='mm',i=1)
B1,B2='fp/fp_falta_p1.png','fp/fp_falta_p2.png'
def foot(d):   # tapa el aviso y el botón de la captura
    d.rectangle([10,446,W-10,H-2],fill=(20,7,13))
def s_aviso(p):
    im=base(B1 if p==1 else B2); d=ImageDraw.Draw(im); foot(d)
    if p==1:
        T(d,480,462,19,"Tu compañero no tiene esta canción (12 MB)",GOLD,'mm'); btn(d,300,486,360,"ENVIAR Y TOCAR"); T(d,60,508,19,"○ Atrás",DIM,'lm')
    else:
        T(d,480,462,19,"No tienes esta canción: te la puede enviar el anfitrión",GOLD,'mm'); btn(d,300,486,360,"ESPERANDO AL ANFITRIÓN",(60,60,60),(120,120,120))
    return im
def s_A(p):
    im=base(B1 if p==1 else B2,.72); d=ImageDraw.Draw(im); panel(d,170,130,620,290,"ENVIANDO CANCIÓN" if p==1 else "RECIBIENDO CANCIÓN")
    T(d,480,190,28,"Welcome to the Family",a='mm'); T(d,480,226,20,"Avenged Sevenfold",GOLD,'mm'); bar(d,220,262,520,36,.62)
    T(d,220,318,21,"62 %",OK); T(d,740,318,20,"7,4 de 12 MB",DIM,'ra'); T(d,480,352,18,"Quedan unos segundos",DIM,'ma',0); T(d,480,394,19,"○ Cancelar",DIM,'mm'); return im
def s_B(p):
    im=base(B1 if p==1 else B2); d=ImageDraw.Draw(im); foot(d)
    T(d,200,456,18,"Enviando la canción…" if p==1 else "Recibiendo la canción…",GOLD,'lm'); T(d,760,456,18,"7,4 de 12 MB",DIM,'rm'); bar(d,200,474,560,32,.62); T(d,480,490,18,"62 %",a='mm'); T(d,200,524,17,"Mientras, podéis elegir instrumentos",DIM,'lm',0); T(d,60,490,19,"○ Cancelar",DIM,'lm'); return im
def s_dist():
    im=base('fp/fp_distinta_p2.png',.72); d=ImageDraw.Draw(im); panel(d,150,130,660,280,"VERSIÓN DISTINTA")
    T(d,480,190,28,"Rose",a='mm'); T(d,480,236,20,"Tu versión no es la misma que la del anfitrión.",DIM,'mm',0); T(d,480,270,20,"Usarás la suya solo en esta sesión.",a='mm'); T(d,480,304,20,"La tuya se queda como está.",OK,'mm'); btn(d,330,340,300,"× VALE"); return im
L=[("Welcome to the Family","Avenged Sevenfold",12,1),("Holding Out for a Hero","Versión custom",15,0),("Rose","Ya tenías otra versión",11,0)]
def s_finA():
    im=base(B2,.8); d=ImageDraw.Draw(im); panel(d,90,70,780,410,"CANCIONES RECIBIDAS")
    T(d,480,122,20,"¿Cuáles quieres quedarte?",GOLD,'mm')
    for k,(t,a,m,q) in enumerate(L):
        y=152+k*72
        if k==0: d.rectangle([110,y-4,850,y+58],fill=(200,95,25))
        T(d,130,y+2,23,t); T(d,130,y+31,17,f"{a} · {m} MB",(245,235,225) if k==0 else DIM,b=0)
        T(d,735,y+27,20,"◄",DIM,'mm') if 0 else None
        d.rectangle([640,y+8,832,y+46],fill=(28,105,28) if q else (90,30,30)); T(d,736,y+27,20,"QUEDÁRMELA" if q else "BORRAR",a='mm')
    btn(d,330,380,300,"ACEPTAR"); T(d,480,452,18,"▲▼ Canción   ◄► / × Cambiar   START Aceptar",DIM,'mm'); return im
def s_finB():
    im=base(B2,.8); d=ImageDraw.Draw(im); panel(d,150,110,660,320,"¿TE LA QUEDAS?")
    T(d,790,132,18,"1 de 3",DIM,'ra'); T(d,480,188,30,"Welcome to the Family",a='mm'); T(d,480,228,20,"Avenged Sevenfold · 12 MB",GOLD,'mm')
    btn(d,200,290,260,"QUEDÁRMELA",(30,110,30)); btn(d,500,290,260,"BORRAR",(60,40,45),(150,120,125)); T(d,480,374,18,"◄► Elegir   × Aceptar",DIM,'mm'); return im
def hoja(fn,tit,its,cols=2):
    r=(len(its)+cols-1)//cols; o=Image.new('RGB',(cols*(W+20)+20,r*(H+70)+80),(32,32,38)); d=ImageDraw.Draw(o); d.text((24,16),tit,(255,255,255),F(34))
    for i,(c,im) in enumerate(its):
        x=20+(i%cols)*(W+20); y=80+(i//cols)*(H+70); d.text((x+4,y+2),c,GOLD,F(26)); o.paste(im,(x,y+42))
    o.save('maquetas/'+fn)
hoja('1_descarga.png','1. Descarga',[('Antes: anfitrión',s_aviso(1)),('Antes: invitado',s_aviso(2)),('A: ventana (anfitrión)',s_A(1)),('A: ventana (invitado)',s_A(2)),('B: barra abajo (anfitrión)',s_B(1)),('B: barra abajo (invitado)',s_B(2))])
hoja('2_final.png','2. Al salir del multijugador',[('C: todas en una lista',s_finA()),('D: una por una',s_finB()),('Si tenías otra versión',s_dist())])
