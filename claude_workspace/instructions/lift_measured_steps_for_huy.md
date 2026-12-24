# Lift: measured speed and full travel (24 Dec 2026)

**Measured by Huy on the real lift:** 40 cm in 3.5 s with 1 kg, 3.6 s empty. We use 3.55 s for both (up to 1 kg): 0.113 m/s on average.
**Wish of the team:** travel from 25 mm above the base to 25 mm below the top of the mast.

## What fits (from Duy's 3D model, tray slid up and down in steps; heights above the floor)
| Part | Height |
|---|---|
| Top of the base | 127 mm |
| Top of the lidar, under the tray | 162 mm (model). **Measure it on the robot** |
| Tray bottom at "25 mm above the base" | 152 mm: **impossible**, it hits the lidar and the lift's motor mount |
| Lowest the carriage can go: it sits on the motor mount | 179 mm |
| **Bottom switch: 25 mm above that** | **204 mm** (42 mm above the lidar) |
| Highest it can go: the nut touches the collar on the lead screw (collar at 1091 mm) | 968 mm |
| **Top switch: 25 mm below that** | **943 mm** |

So the travel is 943 - 204 = **0.74 m**, about 6.4 s. The mast itself ends at 1147 mm, but the collar and the top bracket come first.
Measure both switch heights on the real robot. If they differ, only `0.204` and the `0.74` numbers change. ASM1 speaks of a tray up to 1.0 m: this lift stops about 5 cm below that.

## Edits in `lesson2_ws` (then Claude copies them to lessons 3 to 6)
1. `rmitbot_description/urdf/rmitbot_platform.xacro`, the **prismatic** joint
   - find `<origin xyz="-0.064 0.0121 0.4" rpy="0 0 0"/>`, replace with `<origin xyz="-0.064 0.0121 0.204" rpy="0 0 0"/>`
   - find `upper="0.5" velocity="0.1"`, replace with `upper="0.74" velocity="0.2"`
   - in the note above it, "z at 0.4 ..." becomes: `z at 0.204 = bottom switch: 25 mm above the motor mount the carriage would sit on, 42 mm above the lidar.`
   - Why: joint 0 is now the real bottom. Gazebo never moves a joint faster than `velocity`, so it must be above 0.12.
2. `rmitbot_description/urdf/rmitbot_ros2_control.xacro`: `<param name="max">0.5</param>` becomes `<param name="max">0.74</param>`. In the note: "0 to 0.74 m".
3. `rmitbot_controller/config/rmitbot_controller.yaml`, block `lift_ramp`
   - `lift_max: 0.74`, `lift_speed: 0.12`, `lift_accel: 0.5`
   - note: `measured on the real lift: 40 cm in 3.55 s (0.12 m/s with 0.5 m/s^2 gives 3.57 s). ASM1 says 22.5 mm/s.`
   - Why 0.12 and not 0.113: starting and stopping takes time too. `lift_accel` is our guess, it was not measured.
4. `rmitbot_controller/config/xbox_teleop.yaml`: `lift_max: 0.74`, `lift_accel: 0.5` (they must equal step 3).
5. `rmitbot_controller/scripts/rmitbot_teleop_keyboard.py`: `declare_parameter('lift_max', 0.5` becomes `declare_parameter('lift_max', 0.74`.

Check: `bash test_ros2_packages.sh --lesson 2`. The test reads the new numbers itself and expects 6.4 s for the full travel.

## What it changes
- **Time:** full travel in about 6.5 s instead of 22 s for 50 cm. Four tray moves per delivery.
- **Tipping (hand calculation, same method as the test of 20 Dec):** at the top it tips above 2.0 m/s2 with 1 kg, we allow 0.75. A push at the tray tips it at 11.4 N empty and 13.0 N with 1 kg
  (before: 11.9 and 13.6 N). ASM1 asks for 15 N. Driving with the tray at the bottom is safer than before.
- **Fingers:** ASM1 chose 22.5 mm/s against crushing. 0.12 m/s is five times faster, so the proposal text no longer fits: say so in the report, or slow the motor down (PWM) near people.
