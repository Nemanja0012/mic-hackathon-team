#!/bin/bash
# queue: one worker per twin port
cd "$(dirname "$0")"
export EDMORE=/home/tanacko/Documents/Doktorat/Hakaton/edmore
PY=/home/tanacko/Documents/Doktorat/Hakaton/.venv/bin/python
L=/home/tanacko/Documents/Doktorat/Hakaton/data/dense/logs; mkdir -p $L
w() { port=$1; shift; for job in "$@"; do set -- $job; $PY collect.py $1 $2 $port > $L/$1_s$2.log 2>&1; done; }
w 8300 "S2-c 5" "S2-d 5" &
w 8301 "S2-c 17" "S2-d 17" &
w 8302 "S2-c 42" "S2-d 42" &
w 8303 "S2-c 101" "S2-d 101" &
w 8304 "S2-c 250" "S2-d 250" &
wait
