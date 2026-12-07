"""걷기·달리기용 길 조각 (12/06 워치 내비 '자동 코스 생성'용). road_tiles.py 와 같은 형식, 사람 다니는 길만.
OSM(data/osm/south-korea-latest.osm.pbf) 을 교차점에서 잘라 0.05도 칸마다 파일 하나로.
출력 <out>/<la칸>_<lo칸>.json : [[종류, 0, la0, lo0, dla, dlo, ...], ...]  (1e-5 도 정수, 앞 점과의 차이)
  종류 0 큰길(trunk·primary) 1 중간길(secondary·tertiary) 2 동네길·서비스 3 보행로(footway·pedestrian)
       4 포장 산책·자전거길(cycleway, 포장된 path) 5 비포장·산길(track, 포장 정보 없는 path) 6 계단
       7 아파트 단지 안 길(12/07: 단지 경계(landuse=residential 아파트) 안이거나 아파트 건물 2채 이상이 30m 안에 붙은
         이름 없는 서비스·보행로. 코스가 남의 단지 사이로 가지 않게 앱이 크게 피한다)
       8 공원길(12/07: 공원(leisure=park·garden, landuse=recreation_ground) 안의 포장·보행로. 봉우리가 있는 공원·숲 속 길·흙길은 뺌)
       9 하천길(강·이름 있는 하천에서 60m 안의 보행로·산책로·자전거길. 탄천처럼 달리기 좋은 길)
         앱은 8·9 를 가장 먼저 고르고, 사용자가 공원·하천·도심 중 고르면 그쪽을 더 고른다
       10 산 속 길(12/07 "계속 산인데": 숲(natural=wood·landuse=forest) 안의 이름 없는 길, 또는 봉우리(150m 이상) 600m 안의
         보행로·오솔길·임도. 산(트레일) 모드에서만 고르고 다른 모드는 크게 피한다)
  고속도로·자동차 전용·사유지·보행 금지는 뺌. OSM 이라 출처 표시 필요.
실행: .venv/bin/python tools/foot_tiles.py <out 폴더>
"""
import json, sys
from pathlib import Path
from collections import defaultdict
import osmium
from shapely.geometry import Polygon, Point, LineString
from shapely.strtree import STRtree
ROOT = Path(__file__).resolve().parent.parent
PBF = str(ROOT / 'data/osm/south-korea-latest.osm.pbf')
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
K = {'trunk': 0, 'primary': 0, 'primary_link': 0, 'secondary': 1, 'secondary_link': 1, 'tertiary': 1, 'tertiary_link': 1,
     'unclassified': 2, 'residential': 2, 'living_street': 2, 'road': 2, 'service': 2,
     'footway': 3, 'pedestrian': 3, 'path': 4, 'cycleway': 4, 'bridleway': 4, 'track': 5, 'steps': 6}
NO = {'no', 'private'}
ways, use = [], defaultdict(int)
apt_area, apt_bld, parks, rivers, woods, peaks, high_peaks = [], [], [], [], [], [], []


class A(osmium.SimpleHandler):
    # 아파트 단지 경계와 아파트 건물, 공원, 강·하천 (위경도 그대로, 거리는 대략 도 단위로 잰다)
    def node(self, n):
        if n.tags.get('natural') == 'peak':
            peaks.append(Point(n.location.lon, n.location.lat))
            try: e = float(n.tags.get('ele', '0').split()[0].replace('m', ''))
            except ValueError: e = 0
            if e >= 150: high_peaks.append(Point(n.location.lon, n.location.lat))

    def way(self, w):
        t = w.tags
        if t.get('waterway') in ('river', 'canal') or (t.get('waterway') == 'stream' and t.get('name')):
            try:
                ln = [(n.location.lon, n.location.lat) for n in w.nodes]
                if len(ln) >= 2: rivers.append(LineString(ln))
            except osmium.InvalidLocationError: return

    def area(self, a):
        t = a.tags; n = t.get('name', '')
        if t.get('natural') == 'wood' or t.get('landuse') == 'forest':
            try:
                for o in a.outer_rings():
                    ring = [(x.lon, x.lat) for x in o]
                    if len(ring) >= 4:
                        g = Polygon(ring)
                        if g.is_valid: woods.append(g)
            except Exception: pass
            return
        if t.get('leisure') in ('park', 'garden') or t.get('landuse') == 'recreation_ground':
            try:
                for o in a.outer_rings():
                    ring = [(x.lon, x.lat) for x in o]
                    if len(ring) >= 4:
                        g = Polygon(ring)
                        if g.is_valid: parks.append(g)
            except Exception: pass
            return
        cplx = t.get('landuse') == 'residential' and (t.get('residential') in ('apartments', 'apartment') or any(w in n for w in ('아파트', '단지', 'APT')))
        bld = t.get('building') == 'apartments'
        if not (cplx or bld): return
        try:
            for o in a.outer_rings():
                ring = [(x.lon, x.lat) for x in o]
                if len(ring) >= 4:
                    g = Polygon(ring)
                    if g.is_valid: (apt_area if cplx else apt_bld).append(g)
        except Exception: return


A().apply_file(PBF, locations=True)
print('단지', len(apt_area), '아파트 건물', len(apt_bld), '공원', len(parks), '강·하천', len(rivers))
# 산이 든 공원(봉우리가 안이나 300m 안에 있는 공원)은 공원길로 치지 않는다 (12/07 "이건 산인데?" 불곡산)
T_PEAK = STRtree(peaks)
parks = [g for g in parks if not any(peaks[i].distance(g) < 0.003 for i in T_PEAK.query(g.buffer(0.003)))]
print('산 아닌 공원', len(parks), '숲', len(woods), '봉우리', len(peaks))
T_AREA, T_BLD, T_PARK, T_RIV, T_WOOD, T_HIGH = STRtree(apt_area), STRtree(apt_bld), STRtree(parks), STRtree(rivers), STRtree(woods), STRtree(high_peaks)


def mountain(t, p):
    # 산 속 길인가: 숲 안의 이름 없는 길이거나, 높은 봉우리 600m 안의 보행로·오솔길·임도 (보도는 뺌)
    h = t.get('highway')
    if t.get('name') or t.get('footway') in ('sidewalk', 'crossing'): return False
    m = p[len(p) // 2]; pt = Point(m[2] / 1e5, m[1] / 1e5)
    if h in ('service', 'track', 'path', 'footway', 'steps', 'bridleway', 'unclassified') and any(woods[i].contains(pt) for i in T_WOOD.query(pt)): return True
    if h in ('track', 'path', 'footway', 'steps', 'bridleway', 'service'):
        return any(high_peaks[i].distance(pt) < 0.006 for i in T_HIGH.query(pt.buffer(0.0065)))
    return False


def green(t, p):
    # 하천 60m 안이면 9, 공원 안이면 8, 아니면 0 (보도·횡단보도는 뺌)
    if t.get('highway') not in ('footway', 'path', 'cycleway', 'pedestrian', 'track', 'bridleway') or t.get('footway') in ('sidewalk', 'crossing'): return 0
    m = p[len(p) // 2]; pt = Point(m[2] / 1e5, m[1] / 1e5)
    if any(rivers[i].distance(pt) < 0.0006 for i in T_RIV.query(pt.buffer(0.0007))): return 9
    if any(woods[i].contains(pt) for i in T_WOOD.query(pt)): return 0  # 숲 속 길은 산길로 둔다
    for i in T_PARK.query(pt):
        if parks[i].contains(pt): return 8
    return 0
INNER = {'service', 'footway', 'path', 'pedestrian', 'living_street', 'residential', 'unclassified', 'steps'}


def in_complex(t, p):
    # 단지 안 길인가: 이름 없는 안쪽 길만 본다 (보도·횡단보도는 공공 보행로라 뺌)
    if t.get('highway') not in INNER or t.get('name') or t.get('footway') in ('sidewalk', 'crossing'): return False
    m = p[len(p) // 2]; pt = Point(m[2] / 1e5, m[1] / 1e5)
    for i in T_AREA.query(pt):
        if apt_area[i].contains(pt): return True
    near = T_BLD.query(pt.buffer(0.00033))
    return sum(1 for i in near if apt_bld[i].distance(pt) < 0.00030) >= 2


class H(osmium.SimpleHandler):
    def way(self, w):
        t = w.tags; k = K.get(t.get('highway'))
        if k is None or t.get('area') == 'yes': return
        if t.get('foot') in NO or t.get('access') in NO and t.get('foot') not in ('yes', 'designated', 'permissive'): return
        if t.get('motorroad') == 'yes': return
        if k == 2 and t.get('highway') == 'service' and t.get('service') in ('parking_aisle', 'driveway', 'drive-through'): return
        try: p = [(n.ref, round(n.location.lat * 1e5), round(n.location.lon * 1e5)) for n in w.nodes]
        except osmium.InvalidLocationError: return
        if len(p) < 2: return
        if t.get('highway') == 'path':  # 포장된 path 만 산책로(4), 나머지는 산길로 보고 5
            paved = t.get('surface') in ('asphalt', 'paved', 'concrete', 'paving_stones', 'concrete:plates', 'compacted') or t.get('bicycle') == 'designated'
            k = 4 if paved else 5
        if t.get('highway') == 'footway' and t.get('surface') in ('dirt', 'ground', 'earth', 'grass', 'mud', 'sand', 'rock'): k = 5
        if k in (2, 3, 4, 6) and in_complex(t, p): k = 7
        elif k in (2, 3, 4, 5, 6) and mountain(t, p): k = 10
        elif k in (3, 4): k = green(t, p) or k
        elif k == 5 and green(t, p) == 9: k = 9  # 하천 옆 오솔길은 포장 정보가 없어도 하천길 (분당천·탄천), 공원 안 흙길은 그대로 5
        ways.append((k, p))
        for i, q in enumerate(p): use[q[0]] += 1 if 0 < i < len(p) - 1 else 2


H().apply_file(PBF, locations=True)
cells, n = defaultdict(list), 0
for k, p in ways:
    s = 0
    for i in range(1, len(p)):
        if i == len(p) - 1 or use[p[i][0]] > 1:
            seg = p[s:i + 1]; s = i; n += 1
            e = [k, 0, seg[0][1], seg[0][2]]
            for a, b in zip(seg, seg[1:]): e += [b[1] - a[1], b[2] - a[2]]
            for c in {(q[1] // 5000, q[2] // 5000) for q in seg}: cells[c].append(e)
from collections import Counter
print('종류별 조각', sorted(Counter(e[0] for L in cells.values() for e in L).items()))
tot, mx = 0, 0
for c, L in cells.items():
    b = json.dumps(L, separators=(',', ':')); (OUT / f'{c[0]}_{c[1]}.json').write_text(b); tot += len(b); mx = max(mx, len(b))
print('조각', n, '칸', len(cells), '전체MB', round(tot / 1e6, 1), '가장 큰 칸KB', mx // 1000)
