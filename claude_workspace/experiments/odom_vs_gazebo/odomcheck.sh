#!/usr/bin/env bash
# isolated headless sim: compare odom with gazebo pose per motion
export ROS_DOMAIN_ID=77 GZ_PARTITION=exp_isolated_odom LC_NUMERIC=C
WS=$HOME/Downloads/ROS2/lesson2_ws
source $WS/install/setup.bash
export GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share
gz sim -s -r -v 1 empty.sdf > $1/gz.log 2>&1 &
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock > $1/br.log 2>&1 &
ros2 launch rmitbot_controller controller.launch.py > $1/ctl.log 2>&1 &
sleep 4
ros2 run ros_gz_sim create -topic robot_description -name rmitbot > $1/sp.log 2>&1
for i in $(seq 40); do ros2 control list_controllers 2>/dev/null | grep -c active | grep -q 3 && break; sleep 1; done
ros2 control list_controllers
odom() { timeout 10 ros2 topic echo /odom --once 2>/dev/null | awk '/position:/{s="p"} /orientation:/{s="o"} s=="p"&&$1=="x:"{x=$2} s=="p"&&$1=="y:"{y=$2} s=="o"&&$1=="z:"{z=$2} s=="o"&&$1=="w:"{w=$2; printf "%.3f %.3f %.3f\n",x,y,2*atan2(z,w); exit}'; }
gzp() { timeout 10 gz topic -e -n 1 -t /world/empty/pose/info 2>/dev/null | awk '/^pose \{/{inp=1;nm="";px=py=oz=0;ow=1;part="";next} inp&&/^\}/{if(nm=="rmitbot"){printf "%.3f %.3f %.3f\n",px,py,atan2(2*ow*oz,1-2*oz*oz);exit} inp=0;next} inp&&$1=="name:"{nm=$2;gsub(/"/,"",nm)} inp&&/position \{/{part="p";next} inp&&/orientation \{/{part="o";next} inp&&part=="p"&&$1=="x:"{px=$2} inp&&part=="p"&&$1=="y:"{py=$2} inp&&part=="o"&&$1=="z:"{oz=$2} inp&&part=="o"&&$1=="w:"{ow=$2}'; }
drive() { timeout 15 ros2 topic pub -r 20 -t 40 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: $1}" >/dev/null 2>&1; sleep 2.5; }
echo "start odom=$(odom) gz=$(gzp)"
for m in "{linear: {x: 0.3}}" "{linear: {y: 0.3}}" "{angular: {z: 0.5}}" "{linear: {x: -0.3}}"; do
  drive "$m"; echo "after $m: odom=$(odom) gz=$(gzp)"
done
timeout 5 gz topic -e -n 1 -t /world/empty/pose/info | head -30 > $1/pose_sample.txt
