# AprilTag: how small, how far, how slanted, how high (23 Dec 2026)
Made with `experiments/tag_limits/tag_limits.py` (1 min): 8800 drawn webcam pictures of tag 36h11, read by the same library as `apriltag_ros`.
**Good** picture: sharp, bright. **Poor**: weak light, out of focus, robot moving. Drawn pictures, not our webcam: check the main row once with the real one.
No picture was read as a wrong number.

## The rule: the black square must be wide enough in PIXELS
| Black square needed (95% of pictures read) | Straight on | 45 deg from the side | 60 deg |
|---|---|---|---|
| Good picture | 12 px | 16 px | 24 px |
| Poor picture | 28 px | 40 px | not reliable |

Distance = 528 x black square / pixels. 528 = focal length of the simulated camera at 640 x 480; twice that at 1280 x 960. The real webcam has its own number
(calibration, `camera_info`); a past team's webcam had about 720, which reaches 1.4x farther but sees less to the sides.

## Farthest reliable distance, POOR picture (plan with this)
| Black square | 50 mm | 80 mm | 100 mm | **130 mm** | 160 mm |
|---|---|---|---|---|---|
| 640 x 480, straight on | 0.9 m | 1.5 m | 1.9 m | **2.4 m** | 3.0 m |
| 640 x 480, 45 deg | 0.7 m | 1.1 m | 1.3 m | **1.7 m** | 2.1 m |
| 320 x 240, straight on | 0.5 m | 0.8 m | 0.9 m | 1.2 m | 1.5 m |

- ASM1 U9 wants 2 m. **130 mm at 640 x 480 does it from the front, not from 45 deg in a poor picture.** 160 mm (200 mm with the white edge, fits on A4) does both.
- **320 x 240 (lesson 11) is too small for 2 m.** Save processor time with fewer pictures per second instead: 10 per second is enough (ASM1 U9).
- `decimate: 2.0` in `apriltag_params.yaml` needs 3.5 times less processor time (49 -> 14 ms per picture on this PC) and costs no distance in a poor picture.

## Heights the camera can reach (lens 1.15 m high, whole tag in the picture, seen at most 45 deg slanted)
| Distance | No servo | +-15 deg | **+-30 deg or more** |
|---|---|---|---|
| 0.7 m | 0.89 to 1.41 m | 0.65 to 1.65 m | **0.45 to 1.85 m** |
| 1.0 m | 0.78 to 1.52 m | 0.44 to 1.86 m | **0.15 to 2.15 m** |
| 1.5 m | 0.59 to 1.71 m | 0.08 to 2.22 m | **floor to 2.65 m** |
| 2.0 m | 0.40 to 1.90 m | floor to 2.57 m | **floor to 3.15 m** |

- **+-30 deg is enough.** More turning adds nothing, because the tag then looks too slanted. The MG90S can do about 180 deg, so the bracket may block a lot of it.
- **If a tag is too high or low: drive back, not tilt more.** Look for tags from 1.5 to 2 m.
- Not covered: with the lift up, the box may hide low tags. Look for the tag before raising the lift.
