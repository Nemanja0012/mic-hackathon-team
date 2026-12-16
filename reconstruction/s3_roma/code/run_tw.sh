#!/bin/bash
# real twin: 14-view capture (tilt 0-60, rotations 0/180, cheap order), RoMa, fuse, score (+ plane fill for S3-b/S3-d)
T=$1; S=$2; R=$3; TAU=$4; FILL=$5; N=${T}_seed${S}_tw; cd ~/s3_work_teo
export EDMORE=~/EDMORE PYTHONPATH=$HOME/MLM3_Challenges:$HOME/EDMORE:$HOME/EDMORE/vendor/sem-twin
M=~/mic3-venv/bin/python; RM=/tmp/claude-1000/s/288239764217/scratchpad/romaenv/bin/python
ORDER=rot SCANRATE=9 TAG=_tw $M acquire.py $T $S edmore 0,10,20,30,40,50,60 0,180 > log_${N}_acq.txt 2>&1 || { echo "$N acquire failed"; exit 1; }
$RM roma_all.py $N 1 > log_${N}_roma.txt 2>&1 || { echo "$N roma failed"; exit 1; }
ZLO=$(python3 -c "print(-0.15*$R)"); ZHI=$(python3 -c "print(1.3*$R)"); CELL=$(python3 -c "print($TAU/3)")
MAXDT=10 AVG=0 CELL=$CELL ZLO=$ZLO ZHI=$ZHI $M fuse_roma.py $N tw_$N.ply 1.0 0.1 2 $TAU > log_${N}_fuse.txt 2>&1 || { echo "$N fuse failed"; exit 1; }
CL=$(grep -o '"total_clock_s": [0-9.]*' data/$N/meta.json | grep -o '[0-9.]*$')
OUT=$($M score_ply.py tw_$N.ply $T $S 2>&1 | grep f_score)
python3 - "$N" "$CL" "$OUT" "plain" <<'PY'
import sys,ast
n,t,o,k=sys.argv[1],float(sys.argv[2]),sys.argv[3],sys.argv[4]; d=ast.literal_eval(o[:o.index('}')+1])
print("%-16s %-10s F %.3f P %.3f R %.3f | twin clock %.0fs | final %.3f"%(n,k,d['f_score'],d['precision'],d['recall'],t,d['f_score']/(1+t/1800)),flush=True)
PY
if [ "$FILL" = "fill" ]; then
  L=$($M sub10.py $T $S tw_$N.ply $TAU 0.0 2>&1 | grep "^plane"); echo "$N fill: $L | clock ${CL}s" ; fi
