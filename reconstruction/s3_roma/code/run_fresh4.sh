#!/bin/bash
# fresh capture: tilts 0-60 step 10 at rotations 0 and 180 (cheap order), RoMa, fuse for 14-view and 10-view subsets, official score
T=$1; S=$2; R=$3; TAU=$4; N=${T}_seed${S}_f28; cd ~/s3_work_teo
export EDMORE=~/EDMORE PYTHONPATH=$HOME/MLM3_Challenges:$HOME/EDMORE
M=~/mic3-venv/bin/python; RM=/tmp/claude-1000/s/288239764217/scratchpad/romaenv/bin/python
ORDER=rot SCANRATE=9 TAG=_f28 $M acquire.py $T $S harness 0,10,20,30,40,50,60 0,90,180,270 > log_${N}_acq.txt 2>&1 || { echo "$N acquire failed"; exit 1; }
$RM roma_all.py $N 1 > log_${N}_roma.txt 2>&1 || { echo "$N roma failed"; exit 1; }
ZLO=$(python3 -c "print(-0.15*$R)"); ZHI=$(python3 -c "print(1.3*$R)"); CELL=$(python3 -c "print($TAU/3)")
CL=$(grep -o '"total_clock_s": [0-9.]*' data/$N/meta.json | grep -o '[0-9.]*$')
for CFG in "60 ''" "60 0,90" "60 0,180"; do
  set -- $CFG; TM=$1; RT=${2:-all}; RR=$2; [ "$RR" = "''" ] && RR=""
  ROTS=$RR TMAX=$TM MAXDT=10 AVG=0 CELL=$CELL ZLO=$ZLO ZHI=$ZHI $M fuse_roma.py $N fz4_${N}_${RT}.ply 1.0 0.1 2 $TAU > log_${N}_fuse_${RT}.txt 2>&1 || { echo "$N fuse failed"; exit 1; }
  OUT=$($M score_ply.py fz4_${N}_${RT}.ply $T $S 2>&1 | grep f_score)
  python3 - "$N" "$RT" "$CL" "$OUT" <<'PY'
import sys,ast
n,rt,t,o=sys.argv[1],sys.argv[2],float(sys.argv[3]),sys.argv[4]; d=ast.literal_eval(o[:o.index('}')+1])
print("%-16s rotations %-6s F %.3f P %.3f R %.3f | 28-view capture clock %.0fs"%(n,rt,d['f_score'],d['precision'],d['recall'],t),flush=True)
PY
done
