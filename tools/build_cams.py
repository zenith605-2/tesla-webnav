"""경찰청 무인단속카메라 표준데이터 -> 웹 네비용 가벼운 JSON.

입력: data/raw/cameras_all.json (data.go.kr 15028200)
출력: 지정한 경로에 [위도, 경도, 제한속도, 종류, 구간, 보호구역, 도로이름, 단속방향] 배열
  단속방향: 찍는 차의 진행 방위각(0~359), 모르면 -1. tools/build_cam_dir.py 가 오픈스트리트맵으로 계산한 tools/cam_dir.json (11/21)
  도로이름: 그 카메라가 단속하는 도로(ROAD_ROUTE_NM). 교차로에서 옆길을 찍는 카메라를 거르는 데 씀 (11/21)
  종류: 'S' 과속, 'X' 신호+과속, 'R' 신호만(제한속도 없음)
  단속구분 4 이면서 제한속도 없음 = 주정차 등 기타 단속으로 보고 뺀다
  (공식 코드표 미확인. 2026-11-20 분당 데이터 대조: 4·0 은 시장앞·은행앞, 2 는 교차로 '신호과속')
  구간: 0 없음, 1 구간단속 시작, 2 구간단속 끝
  보호구역: 0 없음, 1 노인 등, 2 어린이
"""
import hashlib
import json, math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(out_path):
    from cam_sources import load_raw  # 경찰청 + 경기도 추가분 (11/22)
    raw = load_raw()
    dp = ROOT / 'tools/cam_dir.json'
    DIR = json.load(open(dp)) if dp.exists() else {}
    # 경찰청 정보공개 답변(12/15): 표시 1=양방향 단속, 2=후면 단속 (tools/police_flags.py). 있으면 9번째 칸
    pp = ROOT / 'tools/cam_police.json'
    POL = json.load(open(pp, encoding='utf-8')) if pp.exists() else {}
    out, seen = [], set()
    for x in raw:
        try:
            la, lo = float(x['LATITUDE']), float(x['LONGITUDE'])
        except ValueError:
            continue
        if not (33 < la < 39 and 124 < lo < 132):
            continue
        lim_s = x['LMTT_VE'].strip()
        lim = int(lim_s) if lim_s.isdigit() else 0
        se = x['REGLT_SE'].strip().lstrip('0')
        if lim == 0 and se in ('4', '99', ''):
            continue
        if lim == 0:
            kind = 'R'
        elif se in ('2', '1+2', '1+02', '3'):
            kind = 'X'
        else:
            kind = 'S'
        sec = {'1': 1, '01': 1, '2': 2, '02': 2}.get(x['REGLT_SCTN_LC_SE'].strip(), 0)
        if not sec:  # 구간 칸이 비어도 설치장소 글에 '시점'·'종점'이면 구간단속 (11/22 세종포천)
            t0 = x.get('ITLPC') or ''
            sec = 1 if re.search(r'시점|구간\s*시작', t0) else 2 if re.search(r'종점|구간\s*끝', t0) else 0
        zone = {'2': 2, '02': 2, '1': 1, '01': 1}.get(x['PRTCAREA_TYPE'].strip(), 0)
        key = (round(la, 5), round(lo, 5), lim, sec)
        if key in seen:
            continue
        seen.add(key)
        road = (x.get('ROAD_ROUTE_NM') or '').strip().replace(' ', '')
        out.append([round(la, 5), round(lo, 5), lim, kind, sec, zone, road, DIR.get(f'{round(la, 5)},{round(lo, 5)}', x.get('DIRX', -1))])
        pf = [q[2] for q in POL.get((x.get('MNLSS_REGLT_CAMERA_MANAGE_NO') or '').strip(), []) if abs(q[0] - la) < 0.0005 and abs(q[1] - lo) < 0.0006]
        if pf:
            out[-1].append(pf[0])
    # 주행 기록으로 배운 방향(tools/learn_dir.py → cam_learned.json): 방향 모르는(-1) 카메라에만 (11/22)
    lp = ROOT / 'tools/cam_learned.json'
    LEARN = json.load(open(lp)) if lp.exists() else {}
    for c in out:
        if c[7] == -1 and f'{c[0]},{c[1]}' in LEARN:
            c[7] = LEARN[f'{c[0]},{c[1]}']
    # 사람이 로드뷰로 확인한 결과(tools/get_camdir.py → cam_checked.json): 방향은 무엇보다 우선, 'none' 은 뺌 (11/22)
    kp = ROOT / 'tools/cam_checked.json'
    CHK = json.load(open(kp)) if kp.exists() else {}
    if CHK:
        keep = []
        for c in out:
            v = CHK.get(f'{c[0]},{c[1]}')
            if isinstance(v, dict):  # 지도에서 고친 실제 위치 (11/22)
                if v.get('fix'):
                    c[0], c[1] = round(v['fix'][0], 5), round(v['fix'][1], 5)
                v = v.get('v')
            if v == 'none':
                continue
            if isinstance(v, (int, float)):
                c[7] = int(v)
            keep.append(c)
        out = keep
    # 같은 자리 겹친 줄 중 실제와 다른 속도 줄 빼기(tools/cam_drop.json [[위도,경도,제한],...], 실차 확인분만, 12/17)
    dp = ROOT / 'tools/cam_drop.json'
    DROP = {(round(a, 5), round(b, 5), l) for a, b, l in (json.load(open(dp)) if dp.exists() else [])}
    out = [c for c in out if (c[0], c[1], c[2]) not in DROP]
    # 직접 확인한 카메라(tools/cam_extra.json): 경찰청 자료에 아직 없는 새 카메라. 같은 자리(30m)·같은 속도가 자료에 들어오면 자동으로 빠짐 (11/22)
    ep = ROOT / 'tools/cam_extra.json'
    for e in (json.load(open(ep, encoding='utf-8')) if ep.exists() else []):
        same = [c for c in out if abs(c[0] - e['la']) < 0.0003 and abs(c[1] - e['lo']) < 0.0004 and c[2] == e['lim']
                and (e.get('override') or c[7] < 0 or abs((c[7] - e.get('dir', -1) + 180) % 360 - 180) < 60)]
        # 같은 자리라도 방향이 다른 카메라(맞은편 짝)는 따로 넣음. override 면 그 자리 카메라 방향을 덮어씀 (11/22)
        if same and not e.get('override') and any(c[7] < 0 for c in same) and e.get('dir', -1) >= 0 and all(c[7] < 0 for c in same) and e.get('pair'):
            same = []
        if same:
            for c in same:  # 직접 확인한 방향이 있으면 그걸로 (예: 로드뷰로 본 옥정로2길 서쪽 전용)
                if e.get('dir', -1) >= 0:
                    c[7] = e['dir']
                if e.get('override'):  # 직접 확인으로 덮은 카메라도 표시 4 (12/15)
                    if len(c) > 8: c[8] |= 4
                    else: c.append(4)
            continue
        out.append([e['la'], e['lo'], e['lim'], e.get('kind', 'S'), 0, e.get('zone', 0), e.get('road', ''), e.get('dir', -1), 4])  # 4 = 직접 확인(주인 차 아이나비 대조에서도 남김, 12/15)
    # 도로공사 구간단속(tools/cam_ex_sec.json, tools/ex_section.py 가 만듦): 경찰청 자료에 같은 방향 구간 시작/끝이 1.5km 안에 생기면 자동으로 빠짐 (11/22)
    xp = ROOT / 'tools/cam_ex_sec.json'
    def _d(a, b, c, d):
        return math.hypot((d - b) * math.cos(math.radians((a + c) / 2)) * 111320, (c - a) * 111320)
    nx = 0
    for e in (json.load(open(xp, encoding='utf-8')) if xp.exists() else []):
        if any(c[4] == e['sec'] and abs(c[0] - e['la']) < 0.02 and _d(c[0], c[1], e['la'], e['lo']) < 1500 and (c[7] < 0 or abs((c[7] - e['dir'] + 180) % 360 - 180) < 60) for c in out):
            continue
        out.append([e['la'], e['lo'], e['lim'], 'S', e['sec'], 0, e['road'], e['dir']]); nx += 1
    print('도로공사 구간단속 추가', nx)
    n0 = len(out); out = dedupe(out); print('겹친 줄 합침', n0 - len(out))
    body = json.dumps(out, separators=(',', ':'))
    Path(out_path).write_text(body, encoding='utf-8')
    ref = max((x.get('REFERENCE_DATE') or '') for x in raw)
    ver = {'ver': hashlib.sha1(body.encode()).hexdigest()[:10], 'ref': ref, 'count': len(out)}
    Path(out_path).with_name('cams-ver.json').write_text(json.dumps(ver), encoding='utf-8')
    print(len(raw), '->', len(out), 'cameras,', Path(out_path).stat().st_size // 1024, 'KB', ver)


def dedupe(out):
    """같은 자리(15m)·같은 속도·같은 종류·같은 구간 종류·방향 같거나 모름인 줄은 하나만 (12/21 실차 '카메라 아이콘 2개': 공공 자료에 차로별·도로 이름만 다른 줄이 겹쳐 1,245쌍).
    방향을 아는 줄을 남기고, 8번 칸 표시(양방향·후면·직접 확인)는 합친다."""
    G = {}
    for i, c in enumerate(out):
        G.setdefault((int(c[0] * 500), int(c[1] * 500)), []).append(i)
    drop = set()
    for i, c in enumerate(out):
        if i in drop:
            continue
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for j in G.get((int(c[0] * 500) + a, int(c[1] * 500) + b), []):
                    if j <= i or j in drop:
                        continue
                    o = out[j]
                    if o[2] != c[2] or o[3] != c[3] or o[4] != c[4]:
                        continue
                    if math.hypot((c[0] - o[0]) * 111320, (c[1] - o[1]) * 111320 * math.cos(math.radians(c[0]))) >= 15:
                        continue
                    if c[7] >= 0 and o[7] >= 0 and abs((c[7] - o[7] + 180) % 360 - 180) >= 30:
                        continue
                    if c[7] < 0 <= o[7]:
                        c[7] = o[7]
                    fl = (c[8] if len(c) > 8 else 0) | (o[8] if len(o) > 8 else 0)
                    if fl:
                        if len(c) > 8: c[8] = fl
                        else: c.append(fl)
                    drop.add(j)
    return [c for i, c in enumerate(out) if i not in drop]


if __name__ == '__main__':
    main(sys.argv[1])
