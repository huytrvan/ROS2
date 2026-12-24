# A speaker later: which sound for which status (24 Dec 2026, agreed idea, NOT built)
Hardware is frozen this week, and the proposal has no buzzer. Nothing in the driving code has to change for a USB speaker: the robot already says what it does on two topics (`std_msgs/String`).

| Topic | Text starts with | Sound |
|---|---|---|
| `/give_way` | `Person comes: move`, `make way`, `slow` | **voice**, friendly: "After you", "I'll keep to the side" |
| `/give_way` | `Person comes: wait` | **voice**: "Please go ahead, I'll wait" |
| `/delivery_step` | `Drive to ward`, `Return` | soft, quiet tone, only while it really moves |
| `/delivery_step` | `Approach` | the same tone, slower |
| `/delivery_step` | `Badge` | **voice**: "Delivery for you, please tap your badge" |
| `/delivery_step` | `Pick up` | **voice**: "Please take the medicine and close the lid" |
| `/delivery_step` | `Way blocked`, `Blocked`, `Cannot reach the dock` | **voice**: "Excuse me, I can't get past" |
| `/delivery_step` | `Stop:`, `Fault:` | **voice**: "Something is wrong, I need help, please" |
| `/delivery_step` | `Load`, `Lower tray`, `Raise tray`, `Delivered` | silent |

## Rules, so that nobody gets annoyed
- Speak only when the status **changes**, and at least 10 s after the last sentence. Exception: `Fault`.
- One folder of recordings per row (`sounds/make_way/1.wav, 2.wav ...`), pick one at random, never the same twice in a row.
- Quieter at night. Never say a patient's name, room or medicine (privacy, ASM1).
- Sound is only an extra. The robot has to be just as safe without it: people may not hear it.

## How to build it
One small program `speaker.py`: listens to both topics, looks up the first words in the table, plays a file. If it crashes, the robot drives on as before.
**So do not change the texts above** in `deliver.py` and `decide.py` without changing this table.
