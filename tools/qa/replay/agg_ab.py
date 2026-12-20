"""run_ab.sh 결과 집계: python3 agg_ab.py <작업 폴더> <A|B> <warn|spoke>
pass = 20m 안을 방향 맞게 지난 카메라, miss = 그중 경고 없던 것, false = 경고했는데 40m 안을 안 지난 것, oppwarn = 반대 방향 카메라 경고 (12/21)"""
import json, math, re, collections, sys
S, OD, FLD = sys.argv[1], sys.argv[2], sys.argv[3]
C = json.load(open('/Users/zenith/Game_Project/tesla-webnav/docs/cams.json'))
def dist(a, b, c, e): return math.hypot((a - c) * 111320, (b - e) * 111320 * math.cos(math.radians(a)))
def ad(a, b): return abs((a - b + 180) % 360 - 180)
grid = collections.defaultdict(list)
for i, c in enumerate(C): grid[(int(c[0] * 500), int(c[1] * 500))].append(i)
T = collections.Counter(); ex = collections.defaultdict(list); bad = []
for key in open(S + '/list.txt').read().split():
    try:
        txt = open(f'{S}/{OD}/out_{key}.txt').read(); m = re.search(r'REP:\s*(".*")\s*$', txt, re.S); res = json.loads(json.loads(m.group(1)))
    except Exception:
        bad.append(key); continue
    rows = json.load(open(f'/Users/zenith/Game_Project/zenithworks/tesnavi/_rep_{key}.json'))
    T['km'] += sum(min(200, math.hypot((a[1] - b[1]) * 111320, (a[2] - b[2]) * 88000)) for a, b in zip(rows, rows[1:])) / 1000; T['n'] += 1
    best = {}
    for r in rows:
        if (r[5] or 0) <= 3 or r[3] >= 100: continue
        la, lo, h = r[1], r[2], r[4]
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for i in grid.get((int(la * 500) + a, int(lo * 500) + b), []):
                    d = dist(la, lo, C[i][0], C[i][1])
                    if i not in best or d < best[i][0]: best[i] = (d, h)
    al = {}
    for k, v in res['al'].items():
        i = int(k)
        if i >= len(C) or abs(C[i][0] - v['la']) > 1e-5 or abs(C[i][1] - v['lo']) > 1e-5:
            T['al_extra'] += 1; continue
        al[i] = v
    warned = {i for i, v in al.items() if v.get(FLD)}
    truth = [i for i, (d, h) in best.items() if d <= 20 and (C[i][7] < 0 or h is None or ad(h, C[i][7]) < 50)]
    opp = [i for i, (d, h) in best.items() if d <= 30 and C[i][7] >= 0 and h is not None and ad(h, C[i][7]) >= 130]
    T['pass'] += len(truth)
    for i in truth:
        if i not in warned and not any(C[j][2] == C[i][2] and dist(C[j][0], C[j][1], C[i][0], C[i][1]) < 30 for j in warned): T['miss_nodup'] += 1
        if i not in warned: T['miss'] += 1; ex['miss'].append((key, C[i][:8], round(best[i][0]), best[i][1]))
    for i in warned:
        T['warn'] += 1
        if i not in best or best[i][0] > 40: T['false'] += 1; ex['false'].append((key, C[i][:8], round(best[i][0]) if i in best else None))
    for i in opp:
        if i in warned: T['oppwarn'] += 1; ex['opp'].append((key, C[i][:8], best[i]))
    T['shown'] += len(al); T['shown_far'] += sum(1 for v in al.values() if v['first'] > 600)
print(dict(T)); print('parse fail', bad)
json.dump(ex, open(f'{S}/{OD}/examples_{FLD}.json', 'w'), ensure_ascii=False)
