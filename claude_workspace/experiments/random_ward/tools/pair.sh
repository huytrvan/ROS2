# PAIR of drives, then the numbers.  Each argument: "NAME YAML LEVEL SEED ENV..."
S=/tmp/claude-1520596519/s/805450292252/scratchpad; names=()
for a in "$@"; do set -- $a; names+=($1); n=$1 y=$2; shift 2; bash $S/drive.sh $n $S/$y.yaml $@ & sleep 8; done; wait
export MAMBA_ROOT_PREFIX=$HOME/ros2_env; eval "$($MAMBA_ROOT_PREFIX/bin/micromamba shell hook -s bash)"; micromamba activate $MAMBA_ROOT_PREFIX/envs/jazzy
for k in ${names[@]}; do echo "== $k"; grep "goal [123]\|clos\|PASS\|FAIL\|touch\|steps\|back at\|parked\|gave way\|wrong about\|WENT\|Error" $S/$k.txt | cut -c1-420; python3 $S/speed.py $S/$k/rec.pkl; done
for k in ${names[@]}; do python3 $S/jerk.py $S/$k/rec.pkl; done
