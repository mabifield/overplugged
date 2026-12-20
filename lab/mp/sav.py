import zlib,struct,sys
def load(p):
    b=open(p,'rb').read(); r={}
    n=0
    for i in range(0x100,len(b)-84,4): pass
    return b
h=struct.pack('<I',zlib.crc32(b'ZWELCOMETOTHEFAMILY'))
for p in sys.argv[1:]:
    b=load(p); i=b.find(h); print(p,len(b),'cabecera',b[:24].hex(),'cuenta@%x'%0x2f8,'| WTTF @',hex(i), b[i:i+84].hex() if i>=0 else '')
    # registros de 84 B a partir del de ZKICKSTART (0x2fc) 
    k=b.find(struct.pack('<I',zlib.crc32(b'ZKICKSTART'))); st=k%84
    a=[]; 
    o=k
    while o>=84 and struct.unpack_from('<I',b,o-84)[0]>0x10000: o-=84
    while o+84<=len(b) and struct.unpack_from('<I',b,o)[0]>0x10000: a.append('%08x'%struct.unpack_from('<I',b,o)[0]); o+=84
    print('  registros',a)
