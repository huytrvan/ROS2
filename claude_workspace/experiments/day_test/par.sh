#!/bin/bash
# Several runs at once, each in its own ROS domain. par.sh BASE_DIR "NAME DOMAIN PRE WORDS" ...      PRE=1: writes down that the tests in the air have passed, 2: also `lift`
HERE=$(cd "$(dirname "$0")" && pwd); BASE=$1; shift; mkdir -p "$BASE"
for r in "$@"; do set -- $r; o=$BASE/$1; mkdir -p "$o/results"
  if [[ $3 != 0 ]]; then echo 'time,test,run,verdict,numbers,answers,note,folder,commit,ros_log' > "$o/results/results.csv"; for t in order directions link $([[ $3 == 2 ]] && echo lift); do echo "$(date '+%F %T'),$t,,PASS,written by par.sh,,,,," >> "$o/results/results.csv"; done; fi
  bash "$HERE/run.sh" "$o" "$2" "${@:4}" > "$o/out.txt" 2>&1 &
done; wait
