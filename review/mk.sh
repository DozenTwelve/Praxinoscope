#!/bin/bash
# usage: mk.sh PROJECT OUT.png [h] [first ids...]  -- the first ids, a row break, then every other drawn id
cd /Users/a1212/Projects/Praxinoscope/test
p=$1; out=$2; h=${3:-260}; shift 3
first="$*"
rest=$(cd $p/out && ls *.png | sed 's/\.png$//' | grep -v -x -F -f <(printf '%s\n' $first ""))
uv run -q --with pillow ../skill/praxinoscope/scripts/prax.py sheet $p ../review/$out $first ${first:+/} $rest --h $h
