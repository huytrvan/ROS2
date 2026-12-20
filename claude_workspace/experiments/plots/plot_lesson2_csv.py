#!/usr/bin/env python3
"""Plot drive.csv and lift.csv from `test_ros2_packages.sh --sim 2` (the same curves you would drag into PlotJuggler).

Usage: python3 plot_lesson2_csv.py <folder with drive.csv and lift.csv>
Writes drive.png and lift.png into that folder. Needs matplotlib (in the ROS env).
"""
import csv, os, sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

d = sys.argv[1]
def load(name):
    r = list(csv.DictReader(open(os.path.join(d, name))))
    return {k: [float(x[k]) for x in r] for k in r[0]}

v = load('drive.csv'); t = v['t_s']
fig, ax = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
ax[0].plot(t, v['cmd_vx'], '--', label='/cmd_vel linear.x (command)')
ax[0].plot(t, v['odom_vx'], label='/odom twist linear.x')
ax[0].axhline(0.5, color='grey', lw=.6); ax[0].set_ylabel('m/s'); ax[0].legend(); ax[0].grid(alpha=.3)
ax[0].set_title('0.5 m/s step for 5 s, then stop (limiter 0.5 m/s^2 both ways)')
ax[1].plot(t, [x - v['odom_x'][0] for x in v['odom_x']], label='/odom x travelled')
ax[1].set_ylabel('m'); ax[1].legend(); ax[1].grid(alpha=.3)
for k, lab in (('wheel_fl_rad_s', 'FL'), ('wheel_fr_rad_s', 'FR'), ('wheel_rl_rad_s', 'RL'), ('wheel_rr_rad_s', 'RR')):
    ax[2].plot(t, v[k], label=lab)
ax[2].axhline(0.5 / 0.0485, color='grey', lw=.6)   # 10.3 rad/s = 0.5 m/s / wheel radius
ax[2].set_ylabel('wheel rad/s (/joint_states)'); ax[2].set_xlabel('sim time (s)'); ax[2].legend(); ax[2].grid(alpha=.3)
fig.tight_layout(); fig.savefig(os.path.join(d, 'drive.png'), dpi=110)

l = load('lift.csv'); t = l['t_s']
fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
ax[0].plot(t, l['goal_m'], '--', label='/lift_goal'); ax[0].plot(t, l['lift_pos_m'], label='lift_carriage_joint position')
ax[0].set_ylabel('m'); ax[0].legend(); ax[0].grid(alpha=.3); ax[0].set_title('Lift 0 to 0.5 m through lift_ramp')
ax[1].plot(t, l['lift_vel_m_s']); ax[1].axhline(0.0225, color='grey', lw=.6)
ax[1].set_ylabel('m/s (cruise 0.0225)'); ax[1].set_xlabel('sim time (s)'); ax[1].grid(alpha=.3)
fig.tight_layout(); fig.savefig(os.path.join(d, 'lift.png'), dpi=110)
print('wrote', os.path.join(d, 'drive.png'), os.path.join(d, 'lift.png'))
