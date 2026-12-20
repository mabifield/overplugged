f=r'E:\Claude Code\SteamDeck-RockBandMP\rbu-multiplayer-unstable\plugin\src\mp.c'
t=open(f,encoding='utf-8',newline='').read()
for a,b in [('ui_textc(240, 50, C_GOLD, "¿Cu','ui_textc(240, 56, C_GOLD, "¿Cu'),('int y = 70 + r * 34;','int y = 77 + r * 33;'),
 ('ui_text(62, y + 13, C_DIM, b);','ui_text(62, y + 13, first + r == keep_sel ? 0xFFF0F0F0 : C_DIM, b);'),
 ('ui_text(428 - ui_text_w(b), 50, C_DIM, b); }','ui_text(428 - ui_text_w(b), 56, C_DIM, b); }'),
 ('ui_rect(168, 208, 144, 20,','ui_rect(168, 211, 144, 20,'),('ui_grad(170, 210, 140, 16,','ui_grad(170, 213, 140, 16,'),('rb_textc(240, 210, 0xFFFFFFFF, "ACEPTAR")','rb_textc(240, 213, 0xFFFFFFFF, "ACEPTAR")'),
 ('rb_textc(240, 92, 0xFFFFFFFF, t ?','rb_textc(240, 97, 0xFFFFFFFF, t ?'),
 ('ui_textc(240, 108, C_WARN, b);\n        ui_textc(240, 126,','ui_textc(240, 114, C_WARN, b);\n        ui_textc(240, 132,')]:
    assert t.count(a)==1,a; t=t.replace(a,b)
open(f,'w',encoding='utf-8',newline='').write(t)
import struct
r=b''.join(struct.pack('<48s48s48sII4B',b'ZROSE',n,b'Artista',1,17<<20,o,k,0,0) for n,o,k in [(b'Cancion uno',0,1),(b'Cancion dos',1,0),(b'Cancion tres',0,0),(b'Cancion cuatro',0,1),(b'Cancion cinco',0,1)])
open(r'p2\memstick\PSP\PLUGINS\rbmulti\recibidas.bin','wb').write(struct.pack('<II',0x31564352,5)+r)
