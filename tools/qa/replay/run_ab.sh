#!/bin/bash
# 고치기 전(A: tesnavi/_base.html)·후(B: tesnavi/index.html) 재생 시험을 주행 기록 여러 개로 6개씩 동시에 돌린다 (12/21).
# 준비: tesnavi/_rep_<키>.json (주행 기록 위치 행, gitignore) 과 list.txt(키 목록, 한 줄에 하나)
# 사용: bash run_ab.sh <작업 폴더> [B]  (B 를 주면 고친 뒤만 다시)   → <폴더>/A·B/out_<키>.txt, 끝나면 python3 agg_ab.py <폴더> A spoke
S=${1:?작업 폴더}
TW=/Users/zenith/Game_Project/tesla-webnav; ZW=/Users/zenith/Game_Project/zenithworks
cd $ZW && python3 -m http.server 8813 >/dev/null 2>&1 & SRV=$!; sleep 1
mkdir -p $S/A $S/B; rm -f $S/progress.txt
run1(){ key=$1; pg=$2; od=$3
  port=$((9400 + RANDOM % 500)); while lsof -i :$port >/dev/null 2>&1; do port=$((9400 + RANDOM % 500)); done
  python3 -c "
import json
s=open('$TW/tools/qa/replay/replay.js').read().replace('__F__','6').replace('__VS__','1').replace('__SID__','$key').replace('__NAV__','0')
print(json.dumps([{'wait':9000,'name':'REP','full':True,'js':s}]))" > $S/$od/steps_$key.json
  PORT=$port PROF=$S/$od/prof_$port timeout 3000 node $TW/tools/qa/replay/cdp_par.mjs "http://localhost:8813/tesnavi/$pg?nocache=$RANDOM" $S/$od $S/$od/steps_$key.json > $S/$od/out_$key.txt 2>&1
  rm -rf $S/$od/prof_$port
  echo "$od $key done" >> $S/progress.txt
}
export -f run1; export S TW
( [ "$2" = B ] || awk '{print $1" _base.html A"}' $S/list.txt; awk '{print $1" index.html B"}' $S/list.txt ) | xargs -P 6 -n 3 bash -c 'run1 "$0" "$1" "$2"'
kill $SRV
echo ALLDONE >> $S/progress.txt
