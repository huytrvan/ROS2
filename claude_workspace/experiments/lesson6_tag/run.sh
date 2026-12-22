#!/bin/bash
# Which tag size is right in apriltag_params.yaml? The lesson 6 camera looks at the lesson 6 tag from 0.5, 1, 1.5 and 2 m (four copies side
# by side, light as in ed3_room, no robot, no window), and each picture is measured with 0.1215 (6/8, PDF) and 0.1296 (8/10, black square of the picture). ~40 s. 23 Dec 2026.
# Usage: [ENGINE=ogre2] [EMISSIVE="0 0 0 1"] bash run.sh [OUT_DIR]     ENGINE = Gazebo's renderer (lesson 6 sensors: ogre). Own ROS_DOMAIN_ID and GZ_PARTITION; kills only what it started.
if [[ $$ != $(ps -o pgid= -p $$ | tr -d ' ') ]]; then exec setsid -w bash "$0" "$@"; fi
cleanup() { trap '' TERM; kill -- -$$ 2>/dev/null; sleep 1; pgrep -g $$ | grep -vx $$ | xargs -r kill -9 2>/dev/null; }   # some apriltag nodes ignore the first signal
trap cleanup EXIT; trap 'exit 130' INT TERM
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd)
OUT=$(realpath -m "${1:-$REPO/logs/lesson6_tag/$(date +%F_%H%M%S)}"); mkdir -p "$OUT"
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
if [[ -x $MAMBA_ROOT_PREFIX/bin/micromamba ]]; then
  eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
  source "$HOME/ros2_env/apriltag_ws/install/setup.bash"
else source /opt/ros/jazzy/setup.bash; fi
export ROS_DOMAIN_ID=$((60 + RANDOM % 15)) GZ_PARTITION=l6tag_$$; ENGINE=${ENGINE:-ogre}
YAML=$REPO/lesson6_ws/src/rmitbot_vision/config/apriltag_params.yaml
python3 - "$OUT/tag.sdf" "$REPO/lesson6_ws/src/rmitbot_description/models/apriltag_36h11_0" "$ENGINE" "${EMISSIVE:-}" <<'PY'
import re, sys
M = re.search(r'<model.*</model>', open(sys.argv[2] + '/model.sdf').read(), re.S).group(0)      # the lesson's tag, with the full path of its picture
M = M.replace('materials/textures', sys.argv[2] + '/materials/textures').replace('<static>', '<pose>POSE</pose><static>')
if sys.argv[4]: M = re.sub('<emissive>[^<]*<', f'<emissive>{sys.argv[4]}<', M)
w = '''<sdf version="1.9"><world name="tag"><plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
<plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
<plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>''' + sys.argv[3] + '''</render_engine></plugin>
<light type="directional" name="sun"><pose>0 0 10 0 0 0</pose><cast_shadows>true</cast_shadows><diffuse>0.9 0.9 0.9 1</diffuse><specular>0.2 0.2 0.2 1</specular><direction>-0.4 0.2 -0.9</direction></light>'''
for i, d in enumerate((0.5, 1.0, 1.5, 2.0)):          # camera at x 0, z 0.1285 as on the robot; the tag's own pose is x 3.8, z 0.2
    w += f'''{M.replace('"apriltag_36h11_0"', f'"tag{i}"').replace('POSE', f'{d-3.8} {20*i} 0 0 0 0')}
<model name="cam{i}"><static>true</static><pose>0 {20*i} 0.1285 0 0 0</pose><link name="l"><sensor name="c" type="camera"><always_on>true</always_on><update_rate>5</update_rate>
<topic>/cam{i}/image</topic><gz_frame_id>cam{i}</gz_frame_id><camera><horizontal_fov>1.089</horizontal_fov><image><format>R8G8B8</format><width>640</width><height>480</height></image>
<clip><near>0.05</near><far>8.0</far></clip><camera_info_topic>cam{i}/camera_info</camera_info_topic></camera></sensor></link></model>'''
open(sys.argv[1], 'w').write(w + '</world></sdf>')
PY
gz sim -s -r -v 2 "$OUT/tag.sdf" > "$OUT/gz.log" 2>&1 &
B=(); for i in 0 1 2 3; do B+=("/cam$i/image@sensor_msgs/msg/Image[gz.msgs.Image" "/cam$i/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo"); done
ros2 run ros_gz_bridge parameter_bridge "${B[@]}" > "$OUT/bridge.log" 2>&1 &
for i in 0 1 2 3; do for s in 0.1215 0.1296; do
  ros2 run apriltag_ros apriltag_node --ros-args -r __node:=tag_${i}_${s#0.} --params-file "$YAML" -p size:=$s -p tag.ids:="[0]" -p tag.frames:="[t${i}_$s]" \
    -r image_rect:=/cam$i/image -r camera_info:=/cam$i/camera_info > "$OUT/node_${i}_$s.log" 2>&1 &
done; done
python3 - "$OUT" <<'PY' | tee "$OUT/summary.txt"
import sys, time, rclpy
import numpy as np
from PIL import Image as Pic
from sensor_msgs.msg import Image
from tf2_ros import Buffer, TransformListener
from rclpy.time import Time
rclpy.init(); n = rclpy.create_node('tag_size'); b = Buffer(); l = TransformListener(b, n); D = (0.5, 1.0, 1.5, 2.0); R = {}; I = {}; e = time.time() + 20
for i in range(4): n.create_subscription(Image, f'/cam{i}/image', lambda m, i=i: I.__setitem__(i, m), 5)
while time.time() < e and not (len(R) == 8 and min(map(len, R.values())) >= 20):
    rclpy.spin_once(n, timeout_sec=0.05)
    for i in range(4):
        for s in ('0.1215', '0.1296'):
            try: t = b.lookup_transform(f'cam{i}', f't{i}_{s}', Time())
            except Exception: continue
            k = R.setdefault((i, s), {}); v = t.transform.translation; k[(t.header.stamp.sec, t.header.stamp.nanosec)] = (v.x, v.y, v.z)
for i, m in I.items(): Pic.fromarray(np.frombuffer(bytes(m.data), np.uint8).reshape(m.height, m.width, 3)).save(f'{sys.argv[1]}/cam{i}.png')
if len(I) < 4: print(f'pictures from {len(I)} of 4 cameras')
print('camera to tag   size 0.1215 (6/8)        size 0.1296 (8/10)')
for i, d in enumerate(D):
    o = f'{d:.1f} m        '
    for s in ('0.1215', '0.1296'):
        r = list(R.get((i, s), {}).values())
        o += f'   {sum(v[2] for v in r)/len(r):.3f} m ({100*(sum(v[2] for v in r)/len(r)/d-1):+.1f}%)   ' if r else '   not detected   '
    print(o)
PY
