# Lens of our Rapoo webcam, 640 x 480 (2 Jan 2027)
**Result: fx 464.0 +- 0.5, fy 463.9 +- 0.5, cx 303.0 +- 0.9, cy 235.4 +- 1.1 px, error 0.11 px, 34 pictures, all five checks of the script passed.** File for the robot: `ostwebcam.yaml` here. Not yet proven with a tag and a tape measure.

| Try | Board | fx | Error |
|---|---|---|---|
| Past team's file (their webcam) | bent paper | 722 | 1.2 px |
| 24 Dec, school PC (only the numbers are left) | sheet flat on the desk | 464 +- 2 | 0.49 px |
| 2 Jan, 1 | paper held by hand, 31 pictures | 453 +- 16 | 0.28 px |
| 2 Jan, 2, flat sheet assumed | paper on a table, not taped, 30 pictures | 506 +- 5 | 0.44 px |
| 2 Jan, 2, real shape of the sheet calculated too | same pictures, 28 of them | 458 +- 3 | 0.07 px |
| **2 Jan, 3** | **sheet taped flat on the table, camera moved, 34 pictures** | **464.0 +- 0.5** | **0.11 px** |
| 2 Jan, 3, real shape calculated too | the same pictures: flat within 0.2 mm | 461 +- 1 | 0.08 px |

- The good values lie between 458 and 464, so the real uncertainty is about 1%, more than the +- 0.5 of one try.
- The +- of 506 was far too small: a sheet that bulges the same way in every picture makes the same mistake every time. The sheet bulged by about 3.5 mm.
- The sheet lay still, so its shape is the same in all pictures and can be calculated (`cv2.calibrateCameraRO`, script `experiments/webcam_check/calib_real_shape.py`, outputs `real_shape_*.txt`).
- **Two focal lengths in the file:** `apriltag_ros` uses only `projection_matrix` (tested with one tag and two different values). Our robot gives it the raw picture, so here both are the same.
- Calculated error of the tag distance with the raw picture, tag at 1 m: old file +60% in the middle, +37% near the edge. New file 0% in the middle, -2.3% near the edge.
- The pictures show people, so they stay out of this public repo (`logs/webcam/`).
- Who did what: Huy saw that the webcam was off and took the pictures. Claude wrote the script and calculated.
