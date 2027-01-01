# Replay: a real delivery again through `decide.py` (1 Jan 2027)
```bash
python3 replay.py ~/results/0101_021809_box old_decide.py new_decide.py
```
Real: lidar, wheels, gyro, map position, Nav2's wishes, all from the recording. New: only what `decide.py` makes of them. About 15 s per version.
It shows **false stops**. It cannot show the new driving time, because the robot moves as it did then. Reaction to people: `../delivery/try_decide.py` with `LEGS=1`.
**Always use both.** A version that looked perfect here touched pretend people there (F102).
