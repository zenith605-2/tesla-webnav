
import json,glob,math,sys,urllib.request,os,time
day=sys.argv[1];cap=int(sys.argv[2]);R=[]
for f in glob.glob(f'/Users/zenith/Game_Project/tesla-webnav/data/logs/{day}/*.json'):
    R+=[r for r in json.load(open(f)).get('rows',[]) if r[0]=='f' and r[4]<100]
R.sort(key=lambda r:r[1]);K=open('/Users/zenith/Game_Project/tesla-webnav/.tmap_key').read().strip()
out=[];L=None;n=e=0
for r in R:
    if (r[6] or 0)*3.6<10: continue
    if L and (r[1]-L[0]<10000 or math.hypot((r[2]-L[1])*111320,(r[3]-L[2])*88000)<250): continue
    if n>=cap: break
    L=(r[1],r[2],r[3]);n+=1
    try:
        h=json.load(urllib.request.urlopen(urllib.request.Request(f'https://apis.openapi.sk.com/tmap/road/nearToRoad?version=1&lat={r[2]}&lon={r[3]}',headers={'appKey':K}),timeout=8))['resultData']['header']
        v=int(h.get('speed') or 0);out.append([r[1]+300,r[2],r[3],0 if int(h.get('roadCategory',99))>=11 or v<20 else v])
    except Exception as x: e+=1
json.dump(out,open(f'lim_{day}.json','w'));print(day,'위치',len(R),'조회',n,'실패',e,'마지막',time.strftime('%H:%M',time.localtime(L[0]/1000)) if L else '')
