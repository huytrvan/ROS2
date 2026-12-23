# Battery, power cuts, falls, ways out (23 Dec 2026)
Huy's questions. Battery figures are ASM1's estimates (nothing measured yet, test U25), drive times are from the hospital ward in Gazebo (`random_ward/hospital.py`).

## How many deliveries before the battery is empty?
**About 18 to 20 on 80% of the battery, in about 2 hours.** Then it must charge.
- 12.8 V x 6 Ah = 76.8 Wh, 80% = 61.4 Wh. Driving 43 W (ASM1 Table 22). Standing: 43 - 25.6 (drive motors) = 17.4 W.
- One delivery, 26 to 30 m each way: 200 s driving + 40 s loading + 44 s lift (up and down) + 30 to 120 s until the nurse comes = 2.9 to 3.4 Wh.
- **Waiting costs too:** standing at the dock without charging empties the 80% in about 4 hours. ASM1's 30 deliveries a day need charging in between.
- Way home from the far corner: 1.2 Wh, under 2% of the battery. The 20% reserve is about 21 minutes of driving, so it is plenty.

## Low battery: something is missing
- ASM1 promises "below 20%: finish or call off, then return". **I found no battery measurement** in Harry's firmware, the BOM or ASM1.
- Voltage alone is a poor sign: LiFePO4 stays almost flat until nearly empty. Better: count the current (needs a sensor, so not this week).
- **Without new hardware:** count the time since the last full charge; after 45 minutes (ASM1's required minimum) take no new delivery. Set the real number after U25.
- The way home itself exists: `deliver.py` already turns round and drives to the dock when it is called off (tested with Ctrl+C).

## Power cut
| Cut | What happens | State |
|---|---|---|
| Hospital mains | robot runs on its battery, the lidar works in the dark; **the camera cannot read tags in the dark**, Wi-Fi and base station are off, the lift stops | run `deliver.py` on the Pi, so it comes home without Wi-Fi |
| Pi or ROS stops | wheels must stop by themselves | tested with the pretend ESP32 (F40), steps for Huy and Harry are written |
| Whole robot | drive power is gone. After the restart it does not know where it is | put it on the dock by hand, start again. The brake effect of the motors without power is not measured |

## Someone has fallen
- The lidar sees a person lying down as an obstacle; in the hospital ward the robot drove round them.
- **Good simple version:** way blocked, so tell the base station "blocked at this place, please look". That is ASM1 scenario 2 already, no camera needed.
- **"A person has fallen" needs the camera** and will give false alarms and miss people. One wearable-camera study: 91% found, 11% false alarms. Do not promise it as a medical alarm.
  Optional after lesson 11, if the Pi has room (`vision_and_bumps.md`).

## Ways out of the ward (doors, lifts)
- **Draw the way out and the lift shut on the saved map** (a black line in the `.pgm`). Then Nav2 never plans through them, open or not.
- Doors that swing are not on the map; the lidar sees the leaf. ASM1 A2 assumes no doors on the route.
- The robot does not use lifts (ASM1: one floor).
