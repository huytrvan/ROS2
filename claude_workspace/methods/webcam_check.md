# Webcam: what to measure and how (24 Dec 2026)
Script: `experiments/webcam_check/webcam_check.py` (OpenCV only, no ROS; VM, PC or Pi). Tested with a virtual webcam (`test_webcam_check.py`, 30 s), **not yet with the real one**.
Run it in a normal terminal, in this order, always with the same `--res` as the robot (640x480). Results: `logs/webcam/<date>/`.

| Step | Command | What it tells us | Used for |
|---|---|---|---|
| 1 | `modes` | picture sizes, the frame rate really reached | `image_width`, `framerate`, `pixel_format` of `usb_cam` |
| 2 | `still` (camera and scene still) | noise, flicker, lost pictures, sharpness | the "good" and "poor" pictures of `tag_limits.md`; camera noise in the sim |
| 3 | `board`, then `calib --square <m>` | focal length, lens centre, distortion, angle of view | `camera_info`: every tag distance depends on it |
| 4 | `tag --size <m> --true <m>` at 0.5, 1, 1.5, 2 m; at 0 and 45 deg | read rate and distance error | proof for ASM1 U9 (2 m), check of `tag_limits.md` |

- **Print the board at 100%, measure it, tape it flat** on something stiff. 5 squares with a ruler, divided by 5, is `--square`. A 1% wrong square gives no error message.
- **`--size` = the black square of the printed tag**, not the white paper (F31). 1% too big = every distance 1% too long.
- Measure the tape distance from the lens to the middle of the tag. Autofocus off, if the camera has it: a moving focus changes the calibration.
- In a VM: connect the webcam to the VM; if there is no picture, set the USB controller to 3.1. The frame rate in a VM can be lower than on the Pi: repeat `modes` and `still` there.

## The past team's calibration must not be used (F54)
Their 46 photos (`rmit_ros2_ws/src/rmitbot_vision/config/calibrationdatawebcam/`) through our script: error 1.2 px on unseen pictures (good: below 0.5), lens centre
189 px from the picture centre (their file says cy = 32 of 480), fx and fy 2.3% apart. The photos show why: bent paper held by hand, some blurred. It is also their webcam, not ours.

## What you need to understand (the lecturer may ask)
- **Camera model:** a point at (X, Y, Z) lands on pixel u = fx X/Z + cx, v = fy Y/Z + cy. fx, fy = focal length in pixels, (cx, cy) = where the lens looks straight ahead.
  Distance to a tag = fx x real width / width in pixels, so 2% error in fx is 2% error in distance.
- **Distortion** (k1, k2: straight lines look bent; p1, p2: lens slightly tilted). `image_proc` removes it: `image_raw` + `camera_info` -> `image_rect`, which `apriltag_ros` expects.
- **Calibration:** the board's corners are known in metres and measured in pixels. The solver looks for the lens numbers that fit all pictures best. The leftover is the error in pixels.
- **Why tilt the board:** seen only straight on, a longer lens and a board farther away look the same, so fx is not fixed. Tilting separates them.
- **Why test on unseen pictures:** a small error on the pictures used for the fit does not prove much.
