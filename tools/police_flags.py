"""경찰청 정보공개 답변(12/15, 접수 18173211) 엑셀 → tools/cam_police.json

엑셀(data/private/police_dir_*.xlsx, 커밋 안 함)에 각도는 없고 '카메라방향(전면/후면)'·'양방향단속유무(단방향/양방향)'만 있다.
여기서 표시가 필요한 것(양방향·후면)만 뽑아 {관리번호: [[위도, 경도, 표시], ...]} 로 저장. 표시 1=양방향, 2=후면.
build_cams.py 가 관리번호+좌표(50m 안)로 맞춰 9번째 칸으로 붙인다.
실행: .venv/bin/python tools/police_flags.py data/private/police_dir_20261215.xlsx
"""
import json
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent


def main(path):
    ws = openpyxl.load_workbook(path, read_only=True).worksheets[0]
    out, n = {}, {1: 0, 2: 0}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        cid, face, both, la, lo = r[0], r[1], r[2], r[5], r[6]
        if not cid or not isinstance(la, (int, float)) or not isinstance(lo, (int, float)):
            continue
        f = (1 if both == '양방향' else 0) | (2 if face == '후면' else 0)
        if not f:
            continue
        for b in (1, 2):
            if f & b:
                n[b] += 1
        out.setdefault(str(cid).strip(), []).append([round(la, 5), round(lo, 5), f])
    (ROOT / 'tools/cam_police.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('양방향', n[1], '후면', n[2], '관리번호', len(out))


if __name__ == '__main__':
    main(sys.argv[1])
