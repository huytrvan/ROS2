import rclpy, threading, time, math, sys, pickle
from tf2_msgs.msg import TFMessage
from sensor_msgs.msg import LaserScan
from rclpy.qos import qos_profile_sensor_data
from gz.transport13 import Node
from gz.msgs10.pose_v_pb2 import Pose_V
rclpy.init(); n=rclpy.create_node('rec'); ev=[]; true=[]
T=lambda s: s.sec+s.nanosec/1e9
n.create_subscription(LaserScan,'scan',lambda m: ev.append((T(m.header.stamp),'scan',m)),qos_profile_sensor_data)
def tf(m):
    for t in m.transforms:
        if t.header.frame_id=='odom': ev.append((T(t.header.stamp),'odom',t))
n.create_subscription(TFMessage,'/tf',tf,100)
def cb(m):
    for p in m.pose:
        if p.name=='rmitbot': true.append((m.header.stamp.sec+m.header.stamp.nsec/1e9,p.position.x,p.position.y,2*math.atan2(p.orientation.z,p.orientation.w)))
g=Node(); g.subscribe(Pose_V,'/world/ward/pose/info',cb); threading.Thread(target=rclpy.spin,args=(n,),daemon=True).start()
time.sleep(float(sys.argv[2])); pickle.dump((list(ev),list(true)),open(sys.argv[1],'wb')); print(len(ev),len(true),flush=True); import os; os._exit(0)
