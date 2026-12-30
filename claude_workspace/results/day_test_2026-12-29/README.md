# The three test commands, run without the robot (29 Dec 2026)
`robot_tests/day.py` in the VM with a pretend robot (`experiments/day_test`): `air.csv`, `floor.csv`, `room.csv` are what the program itself wrote, one line per test.
**These are tests of the test program, not results of the robot.** 5 V, camera, lift, lidar, gyro and the person at the keyboard are pretended. Real: Harry's wheel firmware without its gyro part (compiled for the PC), `rpi.launch.py` without the lidar driver, SLAM, Nav2, `decide.py`, `deliver.py`, `panel.py`.
The LOOK lines are gaps in the recording because several runs shared one computer (assumed, no single run was made to prove it).
`room.csv`, last line: the camera test failed only because the pretend camera was not switched on for the word `room`. Corrected, then run alone: PASS (seen on the screen, that file was not kept).

**Limits, added 30 Dec after a blind check by Gemini (29c):** in `people` nobody walked: the pretend person was only a number, so making way for people was not tested here. `kill`, `directions`, `slow` and "did it touch anything" were answered with a fixed yes or no. The first three lines of `floor.csv` and `room.csv` were written by `par.sh`, so that the floor tests may start. The program was changed after these runs (group order, three runs of 1 m): newer runs in `../day_test_2026-12-30/`.
