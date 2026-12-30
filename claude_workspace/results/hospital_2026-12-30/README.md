# Hospital ward in Gazebo with the programs of 30 Dec 2026
`experiments/random_ward/run.sh hospital_normal 1`, camera film on, map made by slam_toolbox. Reason: Huy's video `1_hospital_normal 1.mp4` as the model for the hallway, the 90 degree turn and the docking.

| Run | Programs | Result |
|---|---|---|
| h1 | first version with the nose straight | PASS, 261 s, nearest person 11 cm. **The acceleration of this run does not count:** old workspace without `accel_limit.py` (up to 0.90 m/s2) |
| h2 | same | **invalid:** the map was made on an overloaded VM, walls 18 cm off instead of 2 |
| h3 | first fixes | **invalid:** two runs were started into one folder by mistake, both sent commands |
| **h4** | `decide.py` as tonight, `deliver.py` before the 7 points of F97, `accel_limit.py` on | **PASS, 274 s**, room and dock 7 cm off, gave way 7 times, once "Way blocked: wait 10 s" |

**h4 in detail** (`summary.txt`, `track.csv`, `path.png`, `pictures/h4 way home and dock.png`):
- Hallway: nose in the driving direction, slides aside for people without turning. Dock: turns while it slides in, last part backwards, stands with its back to the dock.
- Highest acceleration 0.51 m/s2 in the film, 0.71 m/s2 when worked out from the recorded places (noisier). Limit 0.75.
- **Nearest person 5 cm**, a nurse walking past at 214 s while the robot drove 0.4 m/s. Not better than before: earlier runs of the same ward 1 to 28 cm. No contact. The 0.35 m to walking people is what the robot aims for, not what it always gets, because these people do not make way.
- The film (80 MB) is not in this repository.
