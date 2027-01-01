# The robot hesitates: one change in `decide.py` (1 Jan 2027)
**What was wrong:** in the run with the box, Nav2 wanted to drive for 44 s and was held back for 7.3 s. `decide.py` said "wait" and "go on" 24 times, mostly for things that were not walking.
**Why:** the lidar sees legs. When one leg, or one bar of the clothes rack, is hidden for a moment, the middle of the thing jumps by 30 cm. Speed came from only two points, so a jump looked like walking at 0.6 m/s.
**Idea:** a hidden leg makes the point jump **once**. Walking moves it **every time**. The median of many small steps ignores one jump.

File: `rmit_ros2_ws/src/rmitbot_navigation/scripts/decide.py`

**1.** Above the line that starts with `STANDS = 3.0`, add:
```python
WALKS = 0.2                     # m/s, slower is standing: then only guard() keeps the distance
```
**2.** In `class Track`, replace the whole function `speed` by:
```python
    def speed(self):            # m/s in x and y: the median of steps over 2 lidar pictures
        p = np.array(self.path[-10:])
        if len(p) < 5:
            return 0.0, 0.0
        step = p[2:] - p[:-2]
        vx, vy = np.median(step[:, 1:] / step[:, :1], 0)
        return float(vx), float(vy)
```
**3.** In `def step`, in the line `people = [...]`, add one condition after `t.stands() < 1.0`:
```python
and math.hypot(*t.speed()) > WALKS
```
Then build, and run `~/t` "Delivery, box in the path" and "Delivery, people walking".

**Assumption it rests on:** people near the robot walk at 0.2 m/s or faster. Somebody slower counts as standing. `guard()` still keeps its distance from them.
**Price:** somebody who stands and starts to walk is noticed after 0.55 s instead of 0.17 s (1 m/s, 2 cm noise). In the difference of 0.4 s the robot drives at most 0.2 m. So try it first with a person who is ready to step aside.
