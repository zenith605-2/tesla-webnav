const fs=require('fs'),T='/Users/zenith/Game_Project/tesla-webnav/';
const src=fs.readFileSync(process.argv[3]||'../cur.html','utf8').split('\n');
function fn(name){const i=src.findIndex(l=>l.startsWith('function '+name+'('));if(i<0)throw name;let o='',d=0,st=false;
  let s=src.slice(i).join('\n');for(let k=0;k<s.length;k++){const c=s[k];if(c==='/'&&s[k+1]==='*'){k=s.indexOf('*/',k)+1;continue}if(c==='\''){o+=c;k++;while(s[k]!=='\''){o+=s[k];if(s[k]==='\\'){k++;o+=s[k]}k++}o+=c;continue}o+=c;if(c==='{'){d++;st=true}if(c==='}'){d--;if(st&&d===0)break}}return o}
var D2R=Math.PI/180,NAV=null,passed={},v=0,GRID={},COMM={add:[],hide:{}},CAMS=[],INV;
const NEW=src.some(l=>l.startsWith('function hwNow('));for(const n of [...(NEW?['hwNow']:[]),'dist','brg','adiff','dsOk','inaviApply','commCams','findAhead','alertFor'])(0,eval)(fn(n));
globalThis.D2R=D2R;globalThis.NAV=null;globalThis.passed=passed;globalThis.GRID=GRID;
globalThis.CFG={a80:800,a50:400,a0:300};
const cm=JSON.parse(fs.readFileSync('comm.json'));globalThis.COMM={add:cm.add,hide:Object.fromEntries((cm.hide||[]).map(k=>[k,1]))};
globalThis.INV=JSON.parse(fs.readFileSync(T+'data/private/inavi.json')).c;
globalThis.roadNowName=()=>'';globalThis.roadNowHw=()=>0;globalThis.camRoadOk=()=>true;
globalThis.CAMS=commCams(inaviApply(JSON.parse(fs.readFileSync(T+'docs/cams.json'))));
globalThis.CAMS.forEach((c,i)=>{const k=c[0].toFixed(5)+'_'+c[1].toFixed(5);if(globalThis.COMM.hide[c._k||k])return;const g=Math.floor(c[0]*100)+'_'+Math.floor(c[1]*100);(GRID[g]=GRID[g]||[]).push(i)});
const C=globalThis.CAMS;const RNF=process.argv[4];if(RNF){{const q=src.join('\n'),x=q.indexOf('var RN='),y=q.indexOf('\nfunction findAhead(');(0,eval)(q.slice(x,y))};globalThis.lg=()=>{};const fa=globalThis.findAhead;}
if(RNF)globalThis.rnGet=(k)=>{const f=T+'data/osm/roads/'+k+'.json';if(fs.existsSync(f))rnAdd(JSON.parse(fs.readFileSync(f)));RN.T[k]=2};const OFF=(process.env.OFF||'0,0').split(',').map(Number);let mxT=0;
let rows=[];for(const f of fs.readdirSync(T+'data/logs/'+process.argv[2])){const d=JSON.parse(fs.readFileSync(T+'data/logs/'+process.argv[2]+'/'+f));for(const r of d.rows||[])if(r[0]==='f'&&r[4]<100)rows.push(r)}
rows.sort((a,b)=>a[1]-b[1]);let lt=0;rows=rows.filter(r=>r[1]-lt>=250?(lt=r[1],1):0);
// 실제로 지나간 거리: 전체 궤적과의 최소 거리(같은 방향일 때)
let tg=null,head=null,al={};
const LF='lim_'+process.argv[2]+'.json',LM=fs.existsSync(LF)?JSON.parse(fs.readFileSync(LF)):[];globalThis.LIMN={v:0,t:0,la:0,lo:0};let li=0;const rd=Date.now;let simNow=0;Date.now=()=>simNow;
function rel(t){}
rows.forEach((r,ri)=>{simNow=r[1];while(li<LM.length&&LM[li][0]<=r[1]){const q=LM[li++];globalThis.LIMN={v:q[3],t:q[0],la:q[1],lo:q[2]}}const now=r[1],la=r[2]+OFF[0]/110540,lo=r[3]+OFF[1]/88000;v=globalThis.v=r[6]||0;if(v>1.5&&r[5]!=null)head=r[5];for(const k in passed)if(now-passed[k]>120000)delete passed[k];
 if(head==null||v<=1.5)return;if(RNF){const p0=performance.now();rnLoad(la,lo);const p1=performance.now();globalThis.mxL=Math.max(globalThis.mxL||0,p1-p0);rnLoad(la,lo);rnStep(la,lo,head,now,r[4]);rnPath();mxT=Math.max(mxT,performance.now()-p1);if(RN.H.length)globalThis.mt=(globalThis.mt||0)+1;globalThis.mn=(globalThis.mn||0)+1}const t=findAhead(la,lo,head);if(RNF&&tg&&dist(la,lo,C[tg.id][0],C[tg.id][1])>40&&Math.abs(adiff(head,brg(la,lo,C[tg.id][0],C[tg.id][1])))<90&&!rnCam(tg.id,C[tg.id],la,lo)){tg=null}
 if(tg&&(!t||t.id!==tg.id)){const c=C[tg.id],d=dist(la,lo,c[0],c[1]),df=Math.abs(adiff(head,brg(la,lo,c[0],c[1]))),beh=df>90,hold=c[4]?0:(c._i||c._im)?20:80;
  if(!beh&&d>40&&df>40)tg=null;else if((beh&&d>hold)||d>Math.max(tg.d+40,hold)){passed[tg.id]=now;tg=null}}
 if(t&&(!tg||t.d<tg.d+40))tg=t;
 if(tg){const c=C[tg.id],d=dist(la,lo,c[0],c[1]),aD=alertFor(c[2]);tg.d=Math.min(tg.d,d);if(tg.d<aD+30){const a=al[tg.id]=al[tg.id]||{t0:now,d0:Math.round(d),n:0,ri};a.n++;a.t1=now}}});
const P={};for(const id in al){const c=C[id];let m=1e9,mt=0,mh=0;for(let k=Math.max(0,al[id].ri-20);k<rows.length&&rows[k][1]<al[id].t1+180000;k++){const r=rows[k],d=dist(r[2],r[3],c[0],c[1]);if(d<m){m=d;mt=r[1];mh=r[5]}}P[id]={m,mh}}
let f=0,ok=0;for(const id of Object.keys(al).sort((a,b)=>al[a].t0-al[b].t0)){const a=al[id],c=C[id],p=P[id],h=c[7]==null||c[7]<0?-1:c[7];const bad=p.m>35||(h>=0&&Math.abs(adiff(p.mh,h))>60);bad?f++:ok++;
 console.log((bad?'X':'o'),new Date(a.t0).toTimeString().slice(0,8),id,'lim',c[2],'첫',a.d0+'m','표시',((a.t1-a.t0)/1000).toFixed(0)+'s','최소',Math.round(p.m)+'m','캠방향',h,'내방향',p.mh,c._i?'아이나비'+(c._mb?'이동':''):c._im?'위치만':c._ip?'ip':c._q?'신고':'공공',c._ds||'',c[6]||'',c[0].toFixed(5)+','+c[1].toFixed(5))}
console.log('지나감',ok,'최대 칸로드ms',Math.round(globalThis.mxL||0),'계산ms',Math.round(mxT));console.log('지나감',ok,'안 지나감',f,RNF?'맞춤 '+(100*(globalThis.mt||0)/(globalThis.mn||1)).toFixed(0)+'%':'');
