#!/bin/bash
# fresh capture: tilts 0-60 step 10 at rotations 0 and 180 (cheap order), RoMa, fuse for 14-view and 10-view subsets, official score
T=$1; S=$2; R=$3; TAU=$4; N=${T}_seed${S}_f14; cd ~/s3_work_teo
export EDMORE=~/EDMORE PYTHONPATH=$HOME/MLM3_Challenges:$HOME/EDMORE
M=~/mic3-venv/bin/python; RM=/tmp/claude-1000/s/288239764217/scratchpad/romaenv/bin/python
ORDER=rot SCANRATE=9 TAG=_f14 $M acquire.py $T $S harness 0,10,20,30,40,50,60 0,180 > log_${N}_acq.txt 2>&1 || { echo "$N acquire failed"; exit 1; }
$RM roma_all.py $N 1 > log_${N}_roma.txt 2>&1 || { echo "$N roma failed"; exit 1; }
ZLO=$(python3 -c "print(-0.15*$R)"); ZHI=$(python3 -c "print(1.3*$R)"); CELL=$(python3 -c "print($TAU/3)")
CL=$(grep -o '"total_clock_s": [0-9.]*' data/$N/meta.json | grep -o '[0-9.]*$')
for TM in 60 40; do
  rm -f fz_$N.ply 2>/dev/null; mv -f fz_$N.ply fz_$N.old 2>/dev/null
  TMAX=$TM MAXDT=10 AVG=0 CELL=$CELL ZLO=$ZLO ZHI=$ZHI $M fuse_roma.py $N fz_${N}_$TM.ply 1.0 0.1 2 $TAU > log_${N}_fuse$TM.txt 2>&1 || { echo "$N fuse failed"; exit 1; }
  OUT=$($M score_ply.py fz_${N}_$TM.ply $T $S 2>&1 | grep f_score)
  python3 - "$N" "$TM" "$CL" "$OUT" <<'PY'
import sys,ast
n,tm,t,o=sys.argv[1],int(sys.argv[2]),float(sys.argv[3]),sys.argv[4]; d=ast.literal_eval(o[:o.index('}')+1])
if tm==40: t=t-0.0   # time of the 14-view capture; the 10-view subset needs 2 fewer views per rotation
print("%-16s tilt<=%d  F %.3f P %.3f R %.3f | capture clock %.0fs (14 views)"%(n,tm,d['f_score'],d['precision'],d['recall'],t),flush=True)
PY
done
