import sys,subprocess,numpy as np
rd=lambda f:np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",f,"-ac","1","-ar","11025","-f","f32le","-"],capture_output=True).stdout,np.float32).astype(float)
g=rd(sys.argv[1]); p=rd("E:/Claude Code/RockBandModded/Logos/sonidos/previa.wav")[:int(7.4*11025)]
n=1<<int(np.ceil(np.log2(len(g)+len(p)))); c=np.fft.irfft(np.fft.rfft(g,n)*np.conj(np.fft.rfft(p,n)),n)[:len(g)]; i=int(np.argmax(np.abs(c))); s=g[i:i+len(p)]; q=p[:len(s)]
a=(s@q)/(q@q); r=s@q/np.sqrt((s@s)*(q@q)); print("total %.1f s; la intro empieza en %.2f s; ganancia %.2f; parecido %.3f"%(len(g)/11025,i/11025,a,r))
db=lambda x:20*np.log10(np.sqrt((x**2).mean())+1e-9); w=2756
print("intro por tramos de 0,25 s (dB):",' '.join("%.0f"%db(s[k:k+w]) for k in range(0,len(s)-w,w))); re=s-a*q; print("lo que queda sin la intro (dB): %.0f"%db(re))
print("el resto de la grabación, por segundos (dB):",' '.join("%.0f"%db(g[k:k+11025]) for k in range(0,len(g)-11025,11025))); print("pico intro %.2f, pico resto %.2f"%(abs(s).max(),max(abs(g[:i]).max(),abs(g[i+len(s):]).max())))
