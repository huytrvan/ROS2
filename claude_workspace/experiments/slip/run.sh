#!/bin/bash
# How far does the robot slide when it brakes from 0.5 m/s on a wet floor? One friction value per run, about 40 s.   bash run.sh FRICTION     (dry floor 1, wet vinyl about 0.3, soap about 0.1)
if [[ $$ != $(ps -o pgid= -p $$ | tr -d ' ') ]]; then exec setsid -w bash "$0" "$@"; fi
cleanup() { trap '' TERM; kill -- -$$ 2>/dev/null; sleep 3; kill -9 $(pgrep -g $$ | grep -vx $$) 2>/dev/null; }
trap cleanup EXIT; trap 'exit 130' INT TERM
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd); MU=${1:?friction}; OUT=$(mktemp -d)
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
if [[ -x $MAMBA_ROOT_PREFIX/bin/micromamba ]]; then eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
else source /opt/ros/jazzy/setup.bash; fi
WS=${LESSON5_WS:-$REPO/lesson5_ws}; source "$WS/install/setup.bash"
export PYTHONDONTWRITEBYTECODE=1 ROS_DOMAIN_ID=$((40 + RANDOM % 15)) GZ_PARTITION=slip_$$ GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share
cat > "$OUT/floor.sdf" <<EOF
<?xml version="1.0"?><sdf version="1.9"><world name="ward"><physics name="p" type="ignored"><max_step_size>0.001</max_step_size></physics><light type="directional" name="sun"><direction>0 0 -1</direction></light>
<model name="floor"><static>true</static><link name="l"><collision name="c"><geometry><plane><normal>0 0 1</normal><size>50 50</size></plane></geometry><surface><friction><ode><mu>$MU</mu><mu2>$MU</mu2></ode></friction></surface></collision></link></model></world></sdf>
EOF
gz sim -s -r -v 1 "$OUT/floor.sdf" > "$OUT/gz.log" 2>&1 &
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock > "$OUT/bridge.log" 2>&1 &
ros2 launch rmitbot_controller controller.launch.py > "$OUT/controller.log" 2>&1 &
ros2 run ros_gz_sim create -topic robot_description -name rmitbot > "$OUT/create.log" 2>&1
timeout 90 python3 "$HERE/slip.py" "$MU"
