#!/bin/bash
# usage: bash sweep.sh TASK SEED RELIEF TAU  -> one line per config:  label  nviews  time_s  F  P  R  final
T=$1; S=$2; R=$3; TAU=$4; N=${T}_seed${S}_rr; cd ~/s3_work_teo
export EDMORE=~/EDMORE PYTHONPATH=$HOME/MLM3_Challenges:$HOME/EDMORE; M=~/mic3-venv/bin/python
ZLO=$(python3 -c "print(-0.15*$R)"); ZHI=$(python3 -c "print(1.3*$R)")
run() { # label rots tmax rp mc mv cellfactor
  local nv=$(python3 -c "
r='$2'; nr=len([x for x in r.split(',') if x]) if r else 4; tm=int('$3'); print(nr*(tm//10+1))")
  local cell=$(python3 -c "print($TAU*$7)")
  mv -f sw_$N.ply sw_$N.old.ply 2>/dev/null; ROTS=$2 TMAX=$3 MAXDT=10 AVG=0 CELL=$cell ZLO=$ZLO ZHI=$ZHI $M fuse_roma.py $N sw_$N.ply $4 $5 $6 $TAU > /dev/null 2>&1
  local out=$($M score_ply.py sw_$N.ply $T $S 2>&1 | grep f_score)
  python3 - "$1" "$nv" "$out" <<'PY'
import sys,re,ast
l,nv,o=sys.argv[1],int(sys.argv[2]),sys.argv[3]
try: d=ast.literal_eval(o[:o.index('}')+1])
except Exception: print(l,"FAILED",o[:80]); sys.exit()
t=nv*21+0; print("%-34s views %2d  time %4ds  F %.3f  P %.3f  R %.3f  final %.3f"%(l,nv,t,d['f_score'],d['precision'],d['recall'],d['f_score']/(1+t/1800)),flush=True)
PY
}
echo "== $T seed $S"
run "all 28 views (reference)" "" 60 1.0 0.1 2 0.333
run "all views, min votes 3"   "" 60 1.0 0.1 3 0.333
run "all views, min votes 4"   "" 60 1.0 0.1 4 0.333
run "all views, reproj 0.7"    "" 60 0.7 0.1 2 0.333
run "all views, cell tau/2"    "" 60 1.0 0.1 2 0.5
run "tilt<=40, 4 rot (20 v)"   "" 40 1.0 0.1 2 0.333
run "tilt<=30, 4 rot (16 v)"   "" 30 1.0 0.1 2 0.333
run "tilt<=20, 4 rot (12 v)"   "" 20 1.0 0.1 2 0.333
run "tilt<=60, rot 0,180 (14)" "0,180" 60 1.0 0.1 2 0.333
run "tilt<=60, rot 0,90 (14)"  "0,90" 60 1.0 0.1 2 0.333
run "tilt<=40, rot 0,180 (10)" "0,180" 40 1.0 0.1 2 0.333
run "tilt<=30, rot 0,180 (8)"  "0,180" 30 1.0 0.1 2 0.333
run "tilt<=60, rot 0 only (7)" "0" 60 1.0 0.1 2 0.333
run "tilt<=30, rot 0 only (4)" "0" 30 1.0 0.1 2 0.333
