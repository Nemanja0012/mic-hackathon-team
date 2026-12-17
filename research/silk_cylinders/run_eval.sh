#!/bin/bash
# usage: run_eval.sh jobs.txt   (lines: label solution task seed); one worker per twin port, memory-capped
cd "$(dirname "$0")"
export EDMORE=/home/tanacko/Documents/Doktorat/Hakaton/edmore
PY=/home/tanacko/Documents/Doktorat/Hakaton/.venv/bin/python
mapfile -t JOBS < "$1"
PORTS=(8300 8301 8302)
worker() { local w=$1; local i=0; for line in "${JOBS[@]}"; do
  if (( i % ${#PORTS[@]} == w )); then set -- $line
    systemd-run --user --scope -q -p MemoryMax=7G $PY eval_twin.py $2 $3 $4 ${PORTS[$w]} $1 >> eval/log_$1.txt 2>&1
  fi; i=$((i+1)); done; }
for w in 0 1 2; do worker $w & done
wait
