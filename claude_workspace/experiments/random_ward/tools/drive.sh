# NAME YAML LEVEL SEED [ENV..]: full drive
S=/tmp/claude-1520596519/s/805450292252/scratchpad; n=$1 y=$2 l=$3 s=$4; shift 4; ONLY= LV=$l bash $S/ph.sh $n $y $s "$@"; echo "$n $(grep '^PASS\|^FAIL' $S/$n.txt)"
