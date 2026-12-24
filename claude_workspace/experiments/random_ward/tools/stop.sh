# NAME: stop one of my drives: only the groups of its run.sh, and leftovers in its ROS domain
S=/tmp/claude-1520596519/s/805450292252/scratchpad; gs() { ps -eo pgid,args | awk -v a="$S/$1/" -v b="$S/$1" '/run.sh hospital|gz sim/ && (index($0,a) || $NF==b) && !/awk|queue.sh|drive.sh|ph.sh/ {print $1}' | sort -u; }
q=$(ps -o pgid= -p $(pgrep -f "queue.sh$" | head -1) 2>/dev/null | tr -d ' '); me=$(ps -o pgid= -p $$ | tr -d ' ')
for sig in TERM KILL; do for g in $(gs $1); do [[ $g == "$q" || $g == "$me" ]] || { echo "$sig group $g"; kill -$sig -- -$g; }; done; sleep 5; done
D=$(cat $S/$1.dom); for p in $(pgrep -u $(id -u) python3); do tr '\0' '\n' < /proc/$p/environ 2>/dev/null | grep -qx "ROS_DOMAIN_ID=$D" && kill -9 $p; done; pgrep -af "gz sim -s" | grep -c "$S/$1/"
