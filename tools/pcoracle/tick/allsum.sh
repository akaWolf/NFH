#!/bin/sh
# allsum.sh <level>:<tag> ... — one line a run: the bubble pairs' drift steps, the fires off, Woody's passes off
T="$(dirname "$(readlink -f "$0")")"; B=${NFH_BENCH:-$HOME/nfh-bench}
for p in "$@"; do
N=${p%%:*}; TAG=${p##*:}; R=$B/runs/replay${N}_$TAG
D=$(python3 $T/drift.py $R/pairs.txt 2>/dev/null)
HEAD=$(echo "$D" | head -1 | sed 's/^== //')
STEPS=$(echo "$D" | grep -c " ticks  ")
F=$(python3 $T/fires.py $N $TAG 2>/dev/null | grep "| fire" | awk -F'[|] fire' '{print $2}' | awk '{ if ($1+0 != 0) n++ } END {print n+0}')
FT=$(python3 $T/fires.py $N $TAG 2>/dev/null | grep -c "| fire")
W=$(python3 $T/woodydrift.py $N $TAG 2>/dev/null | tail -1 | sed 's/^ *//')
UNP=$(awk '/== bubble/{f=1} f' $R/pairs.txt | awk '/-> [0-9]+ pairs/{exit} NR>1 {print}' | grep -c "none)")
printf "%-16s %-52s steps %-2s unpaired %-2s fires off %s/%s | woody %s\n" "$N $TAG" "$HEAD" "$STEPS" "$UNP" "$F" "$FT" "$W"
done
