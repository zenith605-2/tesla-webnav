import json,math,sys,re
S='/private/tmp/claude-501/-Users-zenith-Game-Project/927670cb-06ba-4eed-ac28-d97237911df6/scratchpad/rep'
sid,nav=sys.argv[1],sys.argv[2]
rows=json.load(open(f'/Users/zenith/Game_Project/zenithworks/tesnavi/_rep_{sid}.json'))
C=json.load(open('/Users/zenith/Game_Project/tesla-webnav/docs/cams.json'))
txt=open(f'{S}/out_{sid}_{nav}.txt').read()
m=re.search(r'REP_[^:]+:\s*(".*")\s*$',txt,re.S)
res=json.loads(json.loads(m.group(1)))
al={int(k):v for k,v in res['al'].items() if v['min']<3000}
def dist(a,b,c,e):return math.hypot((a-c)*111320,(b-e)*111320*math.cos(math.radians(a)))
def adiff(a,b):return abs((a-b+180)%360-180)
grid={}
for i,c in enumerate(C):grid.setdefault((int(c[0]*500),int(c[1]*500)),[]).append(i)
best={}
mv=[r for r in rows if (r[5] or 0)>3 and r[3]<100]
for r in mv:
    la,lo,h=r[1],r[2],r[4]
    for a in(-1,0,1):
        for b in(-1,0,1):
            for i in grid.get((int(la*500)+a,int(lo*500)+b),[]):
                d=dist(la,lo,C[i][0],C[i][1])
                if i not in best or d<best[i][0]:best[i]=(d,h,r[0])
truth=[i for i,(d,h,t) in best.items() if d<=20 and (C[i][7]<0 or h is None or adiff(h,C[i][7])<50)]
opp=[i for i,(d,h,t) in best.items() if d<=30 and C[i][7]>=0 and h is not None and adiff(h,C[i][7])>=130]
warned={i for i,v in al.items() if v['warn']}
miss=[i for i in truth if i not in warned]
false=[i for i in warned if i not in best or best[i][0]>40]
oppw=[i for i in opp if i in warned]
print(f'{sid} nav={nav} reroute={res["reroute"]} err={res["errN"]} {res["lastErr"]}')
print(f' 지나간 카메라(20m, 방향 맞음/모름) {len(truth)}  경고함 {len(truth)-len(miss)}  놓침 {len(miss)}')
print(f' 경고했는데 40m 안으로 안 지나감 {len(false)}  반대방향 카메라 옆 지나감 {len(opp)} 중 경고 {len(oppw)}')
for i in miss:print('  놓침',i,C[i][:3],C[i][6],'dir',C[i][7],'최근접',round(best[i][0]),'m 차방향',best[i][1], '추적됨' if i in al else '대상 안됨', al.get(i))
for i in false:print('  헛경고',i,C[i][:3],C[i][6],'dir',C[i][7],'최근접',round(best[i][0]) if i in best else None,al[i])
for i in oppw:print('  반대방향경고',i,C[i][:3],C[i][6],'dir',C[i][7],best[i])
