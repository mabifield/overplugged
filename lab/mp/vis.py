import sys
s=open('desctest.py',encoding='utf-8').read(); sys.argv=['x','vis']
exec(s[:s.index('W, R =')])
try:
    boot(); until(lambda:b.st()['phase']=='KEEP',10,'keep'); time.sleep(1); b.shot('lista'); b.press('up'); time.sleep(.5); b.shot('lista2')
finally: kill()
