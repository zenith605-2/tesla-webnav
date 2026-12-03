"""도로망 조각 파일 (12/03 사용자 "옆 차선 카메라가 울린다": 안내 없을 때 차를 도로에 맞추고 이어진 도로의 카메라만 울리게).
OSM(data/osm/south-korea-latest.osm.pbf) 차 다니는 길을 교차점에서 잘라 0.05도 칸마다 파일 하나로.
출력 <out>/<la칸>_<lo칸>.json : [[종류, 일방, la0, lo0, dla, dlo, ...], ...]  (좌표는 1e-5 도 정수, 앞 점과의 차이)
  종류 0 고속 1 고속램프 2 간선(trunk) 3 간선램프 4 주요(primary) 5 2차 6 3차 7 램프(4~6 의) 8 그 밖(동네길). 일방 1 = 점 순서로만.
  칸에 점이 하나라도 있는 조각은 그 칸 파일에 모두 들어감(겹침은 화면에서 거름). OSM 이라 출처 표시 필요(지도에 이미 있음).
실행: .venv/bin/python tools/road_tiles.py <out 폴더>
"""
import json, sys, math
from pathlib import Path
from collections import defaultdict
import osmium
ROOT = Path(__file__).resolve().parent.parent
PBF = str(ROOT / 'data/osm/south-korea-latest.osm.pbf')
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
K = {'motorway': 0, 'motorway_link': 1, 'trunk': 2, 'trunk_link': 3, 'primary': 4, 'secondary': 5, 'tertiary': 6,
     'primary_link': 7, 'secondary_link': 7, 'tertiary_link': 7, 'unclassified': 8, 'residential': 8, 'living_street': 8, 'road': 8}
ways, use = [], defaultdict(int)


class H(osmium.SimpleHandler):
    def way(self, w):
        t = w.tags; k = K.get(t.get('highway'))
        if k is None or t.get('area') == 'yes': return
        if t.get('access') in ('no',) or t.get('motor_vehicle') == 'no': return
        try: p = [(n.ref, round(n.location.lat * 1e5), round(n.location.lon * 1e5)) for n in w.nodes]
        except osmium.InvalidLocationError: return
        if len(p) < 2: return
        o = t.get('oneway'); ow = 1 if o in ('yes', '1', 'true') or (o is None and (k in (0, 1) or t.get('junction') == 'roundabout')) else 0
        if o == '-1': p.reverse(); ow = 1
        ways.append((k, ow, p))
        for i, q in enumerate(p): use[q[0]] += 1 if 0 < i < len(p) - 1 else 2


H().apply_file(PBF, locations=True)
cells, n = defaultdict(list), 0
for k, ow, p in ways:
    s = 0
    for i in range(1, len(p)):
        if i == len(p) - 1 or use[p[i][0]] > 1:
            seg = p[s:i + 1]; s = i; n += 1
            e = [k, ow, seg[0][1], seg[0][2]]
            for a, b in zip(seg, seg[1:]): e += [b[1] - a[1], b[2] - a[2]]
            for c in {(q[1] // 5000, q[2] // 5000) for q in seg}: cells[c].append(e)
tot, mx = 0, 0
for c, L in cells.items():
    b = json.dumps(L, separators=(',', ':')); (OUT / f'{c[0]}_{c[1]}.json').write_text(b); tot += len(b); mx = max(mx, len(b))
print('조각', n, '칸', len(cells), '전체MB', round(tot / 1e6, 1), '가장 큰 칸KB', mx // 1000)
