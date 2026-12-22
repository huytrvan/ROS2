# Where every parameter comes from (lesson 2, 20 Dec 2026)

Source types: **ASM1** (our proposal, "ExcelBot Absolute Final v3", by section), **CAD** (Duy's / Huy's Fusion model),
**kit** (datasheet), **derived** (computed from others, formula given), **choice** (ours, no spec; say so in the report),
**test** (found by a run in Gazebo). Files are under `lesson2_ws/src/`.

## Drive (`rmitbot_controller/config/rmitbot_controller.yaml`, `rmitbot_description/urdf/rmitbot_ros2_control.xacro`)
| Parameter | Value | Source | How |
|---|---|---|---|
| `wheels_radius` | 0.0485 m | kit / ASM1 | 97 mm mecanum wheel / 2 |
| `sum_of_robot_center_projection_on_X_Y_axis` (k) | 0.2805 m | CAD, derived | k = l + w = half wheelbase 0.12 + half track 0.1605 (wheel joint origins in Duy's CAD). Decided 17 Dec; Fusion shows 0.1807 for w (k 0.3007): measure the real robot |
| wheel velocity clamp | ±30 rad/s | kit, derived | motor max 333 rpm = 34.9 rad/s; 0.5 m/s needs 0.5 / 0.0485 = 10.3 rad/s (matches MATLAB WP1 peak); strafing + turning together need more |
| `linear max_acceleration` | 0.5 m/s^2 | ASM1 DI5 | acceleration cap |
| `linear max_deceleration` | -0.5 m/s^2 | ASM1 DI5 / DI6 | same cap; ASM1 appendix: 0.5 x 0.1 + 0.5^2 / (2 x 0.5) = 0.30 m stop. Must be negative (else the controller does not load) |
| `angular max_acceleration` | 1.0 rad/s^2 | choice | ASM1 caps only linear acceleration |
| `reference_timeout` | 1.0 s | course default | controller holds the last command this long |
| `update_rate` | 100 Hz | course default | |
| Xbox `scale_linear` / turbo | 0.3 / 0.5 m/s | choice / ASM1 | turbo = ASM1 0.5 m/s cap |
| Xbox `require_enable_button`, `enable_button` | true, 6 (LB) | choice (safety) | a bumped stick cannot drive |

## Lift (`rmitbot_controller.yaml` block `lift_ramp`, `rmitbot_platform.xacro`, `rmitbot_ros2_control.xacro`)
| Parameter | Value | Source | How |
|---|---|---|---|
| `lift_speed` | 0.0225 m/s | ASM1 | 22.5 mm/s, slow on purpose (crushing hazard, DI6); 0.5 m in ~22 s (measured 22.7 s) |
| `lift_accel` | 0.1 m/s^2 | choice | ASM1 gives no lift acceleration; 0.0225 m/s reached in 0.23 s |
| `lift_min` / `lift_max` | 0 / 0.5 m | ASM1 (tray travel) | must equal the command-interface min/max in the ros2_control xacro |
| joint `lower` | -0.01 m | test (G1) | a joint resting exactly on its limit is locked by Gazebo |
| joint `effort` | 100 N | choice | carriage 2.854 kg + 2.5 kg payload = 53 N weight |
| joint `damping` / `friction` | 0.7 / 0.1 | choice | settles instead of bouncing in Gazebo; the real T8 lead screw is self-locking (DI7) |
| prismatic joint origin z | 0.4 m (sim start) | choice, to measure | CAD lowest 0.17892 m; rule: carriage bottom at least ~0.227 m above the floor (lidar clearance) |

## Masses (`rmitbot_platform.xacro`, see `../../CLAUDE.md` section 8)
| Link | Mass | Source |
|---|---|---|
| `base_link` (chassis and all fixed parts) | 6.438 kg, CoM (-0.0266, 0.0011, 0.2286) | CAD (Fusion with real materials, 19 Dec) |
| `lift_carriage_1` | 2.854 kg, CoM (0.0951, 0.0024, 0.36388) in its frame | CAD |
| each wheel | 0.1507 kg | CAD (143 g wheel + coupling) |
| payload (`electronics_link`) | 0.001 / 1 / 2.5 kg | ASM1 (empty / rated / proof load); not 0 (Gazebo rejects a zero-mass link) |
| payload z | 0.06 m in the carriage frame | placeholder: measure (`../instructions/lesson2_steps_for_huy.md`, D) |
Total empty 9.90 kg (Gazebo `gz model -l` agrees: `../experiments/tipping_debug/gz_model_links_payload1kg.txt`).

## Gazebo wheel model (`rmitbot_gazebo.xacro`)
| Parameter | Value | Source |
|---|---|---|
| `mu` / `mu2` | 1.0 / 0.0 | course (sphere-wheel mecanum approximation) |
| `fdir1` | (1, ±1, 0) in `base_footprint` | course; roller direction alternates per wheel. Only works if the wheel `<collision>` has no name (G9) |

## Test thresholds (`test_ros2_packages.sh`)
| Threshold | Value | Why |
|---|---|---|
| tilt = "starts to tip" | 2 deg | rigid wheels: below the limit the tilt is ~0, so 2 deg means a wheel has left the floor |
| push force | 15 N at the tray | ASM1 DI5 / test U18 |
| push ramp | +1 N every 0.5 s from 5 N | slow enough to be quasi-static (step pushes overshoot, F10) |
| fallen | > 10 deg after release | stop that payload's run |
| reaction distance | 0.05 m | 0.1 s at 0.5 m/s, as in the ASM1 appendix |
| odom vs Gazebo | < 0.15 m, < 0.15 rad | after forward, strafe and turn (~1.6 m); the fixed model gives 0.012 m, 0.002 rad |
| t95 | 0.7 to 1.5 s | the 0.5 m/s^2 limiter gives 0.95 s |
| lift stops after release | < 6 mm | braking distance 0.0225^2 / (2 x 0.1) = 2.5 mm plus controller lag |
| key release (keyboard) | peak < 1.0 m/s^2 | the ramp is 0.5; a dead stop is several m/s^2 (F22), so 1.0 separates them |
| parked (Xbox lift) | < 0.02 m/s, < 0.05 rad/s | choice: noise level of `/odom` when standing still |
