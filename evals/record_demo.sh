#!/usr/bin/env sh
# Terminal script for a 15-second recording. Run from the repository root:
#   sh evals/record_demo.sh
# Suggested terminal: 100 columns x 32 rows, background #080808, foreground #F2F2F0.
set -u
export FORCE_COLOR=1
PY="${PYTHON:-python}"

type_line() { printf '\033[2m$\033[0m %s\n' "$1"; sleep 0.8; }

clear
type_line "python evals/replay_demo.py --case 1"
"$PY" -B evals/replay_demo.py --case 1
sleep 3
echo
type_line "python evals/replay_demo.py --case 2 && echo 'next step'"
"$PY" -B evals/replay_demo.py --case 2 && echo 'next step'
sleep 3
echo
type_line "python evals/replay_demo.py --case 3"
"$PY" -B evals/replay_demo.py --case 3
sleep 4
