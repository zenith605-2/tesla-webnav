import subprocess,os
for off in ['0,0']:
    S=[0]*4;lost=[];ms=''
    for d in sorted(os.listdir('/Users/zenith/Game_Project/tesla-webnav/data/logs')):
        R=[]
        for a in ([],['rn.js']):
            o=subprocess.run(['node','sim3.js' if a else 'sim2.js',d,'../new2.html' if a else '../live.html']+a,capture_output=True,text=True,env={**os.environ,'OFF':off})
            if o.returncode: print(o.stderr[-400:])
            R.append({l.split()[2]:l.strip() for l in o.stdout.split('\n') if l[:2] in('o ','X ')})
        ms+=' '.join(o.stdout.strip().split('\n')[-2].split()[3:])+' / '
        n=[sum(v[0]==x for v in y.values()) for y in R for x in'oX'];S=[i+j for i,j in zip(S,n)]
        lost+=[d[5:]+':'+k for k in R[0] if R[0][k][0]=='o' and k not in R[1]]
    print(off,'지나감',S[0],'→',S[2],'안지나감',S[1],'→',S[3],lost)
    if off=='0,0':print(ms)
