# Can the lidar tell that the map no longer fits? (29 Dec 2026)

A calculation, not a drive: ideal lidar (360 beams, 1 cm noise), drawn ward of 26 x 17 m, corridor 2.6 m, 300 places per case. Not tested in Gazebo or on the robot. Run: `python3 fit.py`, `through.py`, `small_errors.py` (need numpy).

- `fit.py`: share of beams that end within 15 cm of a mapped wall
- `through.py`, `small_errors.py`: share of beams that go more than 30 cm **through** a mapped wall

| Case | ends at a wall: middle (lowest 5% to highest 5%) | goes through a wall |
|---|---|---|
| nothing changed | 1.00 (1.00 to 1.00) | 0.00 (0.00 to 0.00) |
| 30 new things | 0.65 (0.38 to 0.86) | 0.00 (0.00 to 0.00) |
| 60 new things | 0.46 (0.23 to 0.75) | 0.00 (0.00 to 0.00) |
| 30 things, 10 cm and 2 deg wrong | | 0.04 (0.01 to 0.09) |
| 30 things, 25 cm and 1 deg wrong | | 0.08 (0.02 to 0.21) |
| 30 things, 0.3 m wrong | 0.34 (0.10 to 0.60) | 0.13 (0.03 to 0.29) |
| 30 things, 1 m wrong | 0.13 (0.02 to 0.40) | 0.33 (0.07 to 0.52) |
| 6 m of corridor wall gone, robot right | | 0.22 (0.07 to 0.36) |
| a door-wide piece gone, robot right | | 0.02 (0.00 to 0.09) |

**Result:** new things hide walls, so "ends at a wall" cannot tell a full ward from a lost robot. New things never let a beam go through a wall, so the second number can.
**Limit:** with more than 15% as the alarm, an error of 1 m is seen about half the time (see below), one of 0.3 m mostly not. A new wall is not seen by it either, Nav2 sees that as a blocked way.

## Corrected on 30 Dec 2026, after a blind check by Gemini (29c), recalculated by Claude (`drops.py`)
| Case, 30 new things, 200 places | through a wall: middle (5% to 95%) | over 15% |
|---|---|---|
| Right place, 8% of the beams get no answer, counted as 12 m (as in `through.py`) | 0.08 (0.06 to 0.10) | 0% |
| Right place, 20% get no answer, counted as 12 m | 0.19 (0.16 to 0.22) | **96%, false alarm** |
| Right place, 8% get no answer, left out | 0.00 (0.00 to 0.00) | 0% |
| 0.3 m wrong along the corridor | 0.07 (0.02 to 0.15) | 6% |
| 1 m wrong along the corridor | 0.16 (0.05 to 0.27) | 55% |
| 2 m wrong along the corridor | 0.15 (0.06 to 0.31) | 50% |
| 4 m wrong along the corridor (doors stand every 4 m, it looks the same) | 0.00 (0.00 to 0.59) | 12% |

- **Beams without an answer must be left out**, not counted as far away. The first version was wrong there. A real lidar loses beams on dark, shiny and glass things.
- **The first table made 1 m look easier than it is:** the error went in any direction, so the wrong place was often behind a wall. Along the corridor, the usual direction, it is seen about half the time.
- "6 m of corridor wall gone" is really 4.9 m of wall, because a door is in it. All places are in the corridor. Doors that were shut while mapping and are open later were not calculated: they also let beams through.
- **So this number alone is not enough to say "I am lost".** It can only be one sign.

**Who did what:** Claude had the idea of comparing lidar and map before Gemini answered, first with "ends at a wall". Its own calculation showed that this is the wrong number. Gemini first chose AMCL and its covariance, blind. After it saw F47, F48 and this table (round 2, not blind) it chose slam_toolbox on a saved map and "through a wall", more than 15% for 3 s as a start value.
