"""navrec 앱(네이버지도 옆에서 도는 기록 앱)이 보낸 묶음 내려받아 풀기.
  python3 tools/get_rec.py [YYYY-MM-DD]  → data/rec/<sid>/  gps.csv · txt.jsonl(화면 글자) · img/<시각>.jpg
네이버 화면에서 읽은 건 의심 지점 찾기용. 공개 카메라 데이터엔 사장님이 직접 확인한 곳만, 우리 GPS 위치로 반영.
필요: .admin_token (커밋 금지)"""
import base64, datetime, json, sys, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
U = 'https://tsnavi-relay.zenithworks.workers.dev/admin/logs'
TOK = (ROOT / '.admin_token').read_text().strip()
day = sys.argv[1] if len(sys.argv) > 1 else (datetime.datetime.utcnow() + datetime.timedelta(hours=9)).strftime('%Y-%m-%d')
def get(q):
    return urllib.request.urlopen(urllib.request.Request(U + q, headers={'x-admin': TOK, 'User-Agent': 'tsnavi-tools'}), timeout=120).read()
keys = sorted(x['name'] for x in json.loads(get('?d=' + urllib.parse.quote(f'rec/{day}/'))))
done = set()
for k in keys:
    _, _, sid, n = k.split('/')
    out = ROOT / 'data/rec' / sid; (out / 'img').mkdir(parents=True, exist_ok=True)
    mark = out / f'.got_{n}'
    if mark.exists(): continue
    d = json.loads(get('?f=' + urllib.parse.quote(k)))
    with open(out / 'gps.csv', 'a') as f:
        for g in d.get('gps', []): f.write(','.join(str(x) for x in g) + '\n')
    with open(out / 'txt.jsonl', 'a') as f:
        for t in d.get('txt', []): f.write(json.dumps(t, ensure_ascii=False) + '\n')
    for t, b in d.get('img', []): (out / 'img' / f'{t}.jpg').write_bytes(base64.b64decode(b))
    mark.touch(); done.add(sid)
print(len(keys), '묶음,', '새로 받은 기록:', sorted(done) or '없음')
