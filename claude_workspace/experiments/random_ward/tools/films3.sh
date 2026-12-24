S=/tmp/claude-1520596519/s/805450292252/scratchpad
run() { n=$1; shift; for try in 1 2; do bash $S/pair.sh "$n fin $*" > $S/res_$n.txt 2>&1; grep -q "NOT STARTED" $S/$n.txt || break; echo "$n not started, try again"; done; }
for x in "$@"; do run $x; done
