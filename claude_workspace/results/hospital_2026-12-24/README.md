# Hospital ward, 24 Dec 2026 (videos approved by Huy)
One file per drive: n1 = normal 1, h1 / u_h4 = hard 1 / 4, i1 / u_i3 = impossible 1 / 3, wet = normal 1 with an icy patch (friction 0.05), c_n5 = normal 5 with careless people, u_n5 = normal 5.
All 8 pass. Nav2 (MPPI) + `delivery/give_way.py` + `delivery/accel_limit.py` + `delivery/deliver.py`.

- n1, h1, u_h4, u_i3 and wet ran without the last one-line fix in `deliver.py` (wait until the simulation clock runs). It only matters at the start.
- **Floor strips (10 to 12.7 mm):** wheels slip up to 24 cm in 2 s when the robot crawls onto one; the place was wrong by 53 cm for a moment (hard 1) and the robot came within 1 cm of a desk. Knocks of 1.4 to 1.6 m/s2 although the command stays below 0.75.
- Test rules changed on 24 Dec: people wait or step back when they do not fit past the robot; "impossible" passes when the robot looked at each closed corridor from 8 m or nearer; 300 s per try; staff remove a fallen box that blocks the dock for 60 s (did not happen here).
- `experiments/random_ward/tools/`: the scripts that ran and measured this (they point to a temporary folder: change `S`).
