import time, rclpy
from geometry_msgs.msg import TwistStamped
rclpy.init(); n = rclpy.create_node('pretend_keyboard'); p = n.create_publisher(TwistStamped, '/cmd_vel_keyboard', 10)
time.sleep(1)
for name, x, y, w, t in (('forward',.5,0,0,3),('reversal',-.5,0,0,3.5),('stop',0,0,0,1.5),('left',0,.5,0,2.5),('stop',0,0,0,1.5),('diagonal',.5,.5,0,2.5),('stop',0,0,0,1.5),('turn',0,0,1.,3),('stop',0,0,0,1.5),('curve',.4,0,1.,2.5),('SILENT',None,0,0,3)):
    print(name, flush=True); e = time.time() + t
    while time.time() < e:
        if x is not None:
            m = TwistStamped(); m.header.stamp = n.get_clock().now().to_msg(); m.header.frame_id = 'base_footprint'
            m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = float(x), float(y), float(w); p.publish(m)
        time.sleep(.05)
