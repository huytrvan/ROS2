# claude_workspace: Claude's context, findings, methods and test scripts

Kept in git so a future Claude session (and the final report) can see where every change, number and fix came from.
The lecturer wants the exact steps to rebuild what we did; this folder holds the evidence.

| Folder | What is in it |
|---|---|
| `instructions/` | Steps for Huy to apply himself: `lesson2_steps_for_huy.md` (payload args, Xbox lift, payload_z), `lessons_2-11_checklist.md` (every lesson: purpose, done list, changes) |
| `findings/` | `bugs_and_fixes.md`: each problem with symptom, cause, fix and the evidence file |
| `experiments/` | Every throw-away script used to find a bug or a number (headless Gazebo): `odom_vs_gazebo/` (G9 wheel friction), `wrench_calibration/` and `tipping_debug/` (F8), `plots/` (CSV -> PNG) |
| `drafts/` | Tested versions of the lesson files the instructions describe (compare with `diff`) |
| `results/` | Outputs worth keeping: tipping runs and lesson 2 measurements of 20 Dec 2026 (CSV, PNG, test output) |
| `methods/` | How things were tested and where parameters come from (to be written, see below) |

Scripts in `experiments/` were run from the scratch folder of the session that wrote them. Paths in them may point to
that folder; each needs a built `lesson2_ws`, `source install/setup.bash`, and its own `ROS_DOMAIN_ID` / `GZ_PARTITION`
(see `../CLAUDE.md` section 6). Kill a test sim by its partition marker (`findings/bugs_and_fixes.md` F6).

The main test and install scripts are at the repo root: `test_ros2_packages.sh` (offline, `--sim N`, `--tip`, `--env`)
and `setup_ros2_ubuntu.sh`. Their logs go to `../logs/` (git-ignored); copy a result here when it matters for the report.

## Still to write (20 Dec 2026, stopped at the usage limit)
- `methods/testing_methods.md`: isolated headless sims, Gazebo true pose, measurement definitions (t95, stop distance + 0.05 m reaction), the tipping method (CoM from URDF, edges from wheel joints, push at tray with r x F), self-update test in throw-away git repos.
- `methods/parameter_sources.md`: one table, every parameter and its source (ASM1 section, CAD, our choice, test).
- `methods/rebuild_from_scratch.md`: exact steps for the report (clone, `setup_ros2_ubuntu.sh`, build, tests).
- Path tests (square, circle, MATLAB WP1 trajectories) as a test mode; repeat with the EKF in lesson 3.
