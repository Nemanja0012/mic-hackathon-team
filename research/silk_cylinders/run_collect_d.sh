#!/bin/bash
cd "$(dirname "$0")"
export EDMORE=/home/tanacko/Documents/Doktorat/Hakaton/edmore
PY=/home/tanacko/Documents/Doktorat/Hakaton/.venv/bin/python
L=/home/tanacko/Documents/Doktorat/Hakaton/data/dense/logs
$PY collect.py S2-d 5 8300 > $L/S2-d_s5.log 2>&1 &
$PY collect.py S2-d 17 8301 > $L/S2-d_s17.log 2>&1 &
$PY collect.py S2-d 42 8302 > $L/S2-d_s42.log 2>&1 &
wait
