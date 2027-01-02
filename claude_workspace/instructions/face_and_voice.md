# Face and voice of the robot (2 Jan 2027)

A page for a monitor on the robot, `/face`, from the same server as the tests and the demo. It only looks and speaks: nothing in it can move the robot, and no safety depends on it.

## Open it
1. Start the page server on the Pi: `~/t`. It prints the address and the six-digit code.
2. On the computer with the monitor, open the demo address with `/face` instead of `/demo`, in Chrome or Edge.
3. Press **Start with sound** if it is shown. A browser plays sound only after one tap. The same tap makes it full screen.

- `/face?try` shows every state by hand, without a robot.
- `/face?back` when the monitor looks backwards. Otherwise the eyes look to the wrong side.
- The Pi has no browser and no desktop (looked on 2 Jan). With the monitor on the Pi itself, a browser must be installed first. Not done, and the load on the Pi is not measured.

## What it does
| State | Face | Says (one of 3 to 5, never the same twice in a row) |
|---|---|---|
| Always | breathes, blinks unevenly, glances away now and then, looks at the person while it speaks. Stopped: nothing moves | |
| Loading | smile, looks down | please load the item. Again after 45 s, three times at most |
| Tray moves | straight mouth | please keep your hands away |
| Starts, goes back | smile | on my way, going back. Once |
| Person near, it waits | smile | please go first, I am waiting |
| It moves aside | looks to that side | I am moving aside for you |
| It moves aside, person walks **towards** it | looks to that side | "Keep walking on your right. I will go on your left." (or left and right) |
| Reverses | straight mouth | I am moving backwards |
| Waited more than 2 s for a person | | thank you, once a minute at most |
| Path blocked | round mouth | please make some space |
| At the goal | smiling eyes | card, then please take the item |
| Fault / stopped / no connection | yellow, straight mouth / red "!" / grey dots | call the staff / keep your distance / silent |

The words also stand on the screen. While it waits for somebody they stay.

## Sides
The robot moves to **its** right (`keep: right`). Face to face, the person then has it on the **left** and keeps to the **right**. So the usual sentence is "Keep walking on your right. I will go on your left." Huy's first sentence (left, right) is said when the robot moves to its left. The wrong one would send people into the robot.
It may say a side only to somebody who walks towards it. `decide.py` does not tell that yet, so **until the change below it says "I am moving aside for you"**, which is always true.

### Change for Huy, `decide.py`, last line of `step()`
At the end of `self.say.publish(String(data='Person comes: ' + (...)))` add, before the last two brackets:
```python
 + (', facing' if all(self.comes(t, h) and abs(t.speed()[1] * math.cos(h) - t.speed()[0] * math.sin(h)) < 0.3 * math.hypot(*t.speed()) for t in people) else '')
```
`comes()` = walks against our route. The second part = at most about 17 degrees across it. Everybody near must do so, else the sentence is wrong for one of them. The page already understands it. Formula checked with six directions, **not run in `decide.py`**.

## Change the words or the voice
Words: `VOICE` in `words.py`. Then on the laptop, not on the Pi: `~/kokoro_tts/env/bin/python make_voice.py`. It records only what changed. Another voice: `NAME` in `make_voice.py`.
Voice: Kokoro-82M, `af_heart`, Apache 2.0, a computer voice: name it in the report. Gemini ranked Azure first and Kokoro second. Kokoro was taken because it is free, needs no account, and its files may stand in a public repository.

## Why this face
Two faces before were creepy for Huy (wide talking mouth on yellow, then wide white eyes). Kalegina et al., HRI 2018, 157 robot faces: no mouth or no pupils = less friendly, "creepy"; cheeks or eyes close together = less intelligent; lowered lids = "suspicious". Gemini said that a face needs no mouth, the study says the opposite. The style (round cyan eyes, small filled smile, navy) follows a picture Huy chose, drawn by us. Our eyes have no pupils either: Huy's choice, so ask a few people.

## Not known yet
- Whether people hear it in a noisy corridor, and whether the line comes early enough: a side sentence lasts 2.6 to 3.5 s.
- With the hesitation (F102) not fixed, things that do not walk can be greeted as people.
- The tray sentence starts together with the tray, not before it.
