# Webcam measured, 24 Dec 2026 (Rapoo USB camera, VMware VM `ubuntu24`, `experiments/webcam_check/`)
| What | Result |
|---|---|
| Rate, MJPG 320x240 to 1920x1080 | 30 pictures/s in every size; 640x480 for 10 s: 30.0, no pauses, longest 38 ms |
| Rate, YUYV | 640x480: 30, 1280x720: 10, 1920x1080: 5 |
| Noise at 640x480 MJPG | **1.1 to 1.2 of 255** (after MJPG compression); `tag_limits.md` assumed 3 for a good picture |
| Flicker | 0.21 in the calmest run |
| Settings | flicker filter was 60 Hz, brightness 50. Set to 50 Hz (Vietnam) and 0. Check after every reconnect. No focus setting |

- `raw_output.txt` has every run. **Do not use the first "still" run (noise 19.8):** people moved and lamps were in view; the script counted that as noise. It now leaves movement out.
- Later runs still say NOT STILL (7 to 12%): the scene was not fully still, or the movement check is too strict for this camera. The noise number leaves those pixels out.
- `virtual_webcam_test.txt`: the script against known values. `past_team_*.txt`: their photos through our script (F54). Square size not known for these, it does not change the lens numbers.
- **Open:** lens calibration (board printed at 100%, flat), tag at 0.5 to 2 m, blur while driving, dim light, the same on the Pi. Photos with people stay out of this public repo.
