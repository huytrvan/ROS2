"""Every sentence a person reads during the tests. Change the words here, the programs stay as they are.

A card:  title   what it is about, short
         do      what the person does, one step per line
         look    what should happen (optional)
         yes, no the two buttons. Each says what it does
         pic     the picture, a name from pictures in screen.html
{words in brackets} are filled in by day.py. {hand}, {off} and {cut} come from STOP below."""

STOP = {        # how the motors lose their power today
    'plug': dict(hand='Keep one hand at the battery plug.', off='Keep your hands away from the wheels.', cut='UNPLUG THE BATTERY'),
    'button': dict(hand='Release the red button and keep one hand on it.', off='Press the red button.', cut='PRESS THE RED BUTTON')}

PLAN = [        # the list on the left of the page, in this order
    ('Get ready', ['check', 'start', 'order']),
    ('Wheels in the air', ['directions', 'link', 'kill', 'lift']),
    ('On the floor', ['moves', 'lidar', 'map']),
    ('Deliveries', ['empty', 'box', 'people', 'nobadge', 'blocked']),
    ('More', ['drive', 'keys', 'hand', 'slow', 'forward', 'side', 'turn', 'square', 'still', 'power', 'power_floor', 'estop', 'tray', 'camera', 'early', 'demo'])]

NEEDS = {'lift': 'lift', 'tray': 'lift', 'early': 'lift', 'estop': 'button', 'camera': 'camera', 'demo': 'camera'}       # left out when the robot does not have it today

TESTS = {       # name: title, the question it answers, picture, what to prepare
    'check': ('Look over', 'Are all cables and programs in place?', 'usb', ['Plug in the wheel ESP32 and the lidar.', 'Keep the wheels off the floor when you plug the battery in. A motor can jerk.']),
    'start': ('Start the robot', 'Does the robot program reach the wheels?', 'air', ['Put the robot on a stand, all four wheels in the air.']),
    'order': ('Which wheel is which', 'Is every wheel the one the program thinks it is?', 'order', ['All four wheels in the air.', 'You turn them by hand, the motors stay still.']),
    'directions': ('Wheel directions', 'Does every wheel turn the right way?', 'dir_forward', ['All four wheels in the air.']),
    'link': ('Lost connection', 'Do the wheels brake by themselves when the Pi goes silent?', 'link', ['All four wheels in the air.', 'Leave every cable in. The program does it.']),
    'kill': ('Program crash', 'Do the wheels brake when the robot program crashes?', 'link', ['All four wheels in the air.']),
    'lift': ('Lift and its switches', 'Does the lift stop at the top and at the bottom?', 'lift', ['Both limit switches connected.', 'You press each one with a finger.']),
    'moves': ('First moves', 'Does it drive, slide and turn the right way on the floor?', 'dir_slide', ['Put the robot on the floor.', '1 m free on every side.']),
    'lidar': ('Lidar', 'Is front really front, and left really left?', 'box_front', ['Robot on the floor, 1 m away from walls and people.', 'Have a box ready.']),
    'map': ('Make the map', 'Can it draw the room and know where it is?', 'map', ['Put the robot at its start, side to the wall, with about 25 cm of space to the wall.', 'Mark its outline with tape.', 'From now on never lift or push it.']),
    'empty': ('Delivery', 'Can it drive there and back by itself?', 'trip', ['Robot at its start.', 'The way is free.']),
    'box': ('Delivery round a box', 'Does it drive around something new?', 'trip_box', ['Robot at its start.', 'A box wider than 30 cm and taller than the lidar.']),
    'people': ('Delivery with people', 'Does it give way to somebody who walks?', 'trip_people', ['Robot at its start.', 'Somebody who walks across its way, awake and ready to step aside.']),
    'nobadge': ('Nobody collects it', 'Does it come home when nobody is there?', 'trip', ['Robot at its start.']),
    'blocked': ('Way blocked', 'Does it wait, try again and come home?', 'trip_box', ['Robot at its start.', 'A door or a wide box that closes the way completely.']),
    'drive': ('Drive by hand', 'Only driving, everything is recorded.', 'drive', ['Robot on the floor, 2 m free on every side.']),
    'keys': ('Drive and lift by hand', 'Slow driving, and the lift up and down.', 'drive', ['2 m free on every side. Before the air tests: wheels in the air.']),
    'hand': ('Turn it by hand', 'Does the gyro see a turn?', 'dir_turn', ['Robot on the floor.']),
    'slow': ('30 cm forward', 'The very first drive.', 'dir_forward', ['Robot on the floor, 1 m free in front.']),
    'forward': ('1 m forward, three times', 'How exact is forward?', 'dir_forward', ['Tape and a tape measure.']),
    'side': ('1 m to the left, three times', 'How exact is sliding?', 'dir_slide', ['Tape and a tape measure.']),
    'turn': ('One full turn', 'How exact is turning?', 'dir_turn', ['Tape along one side of the robot.']),
    'square': ('2 m square', 'How much does it drift?', 'trip', ['3 m x 3 m free. Tape and a tape measure.']),
    'still': ('Stand still', 'Does it drift when nobody touches it?', 'air', ['Robot on the floor.']),
    'power': ('5 V, wheels in the air', 'Does the Pi keep its 5 V when all motors start?', 'power', ['All four wheels in the air.']),
    'power_floor': ('5 V, on the floor', 'The same with the real load.', 'power', ['2 m free in front and behind, 1 kg on the robot.']),
    'estop': ('Red button', 'Does the button stop it every time?', 'power', ['2 m free in front and behind.']),
    'tray': ('Tray', 'Does the tray hold and stop?', 'lift', ['1 kg in the tray.']),
    'camera': ('Camera', 'How exact is the AprilTag?', 'usb', ['Tag 16 and a tape measure.']),
    'early': ('Early lift', 'Does it save time to lift on the last metre?', 'lift', ['1 kg in the tray.']),
    'demo': ('The whole demonstration', 'Everything from A to Z.', 'trip', ['Both AprilTags on the wall.'])}

WHERE = {       # the first line of the card before the motors move
    'air': 'All four wheels are in the air, nobody touches them.',
    'floor': '{free} free around the robot, hands away.',
    'map': 'Nobody else in the room. You walk beside the robot, not behind it.',
    'home': 'Put tape where the robot stands now. That is the goal. Then hands away.',
    'dock': 'The robot is at its start. Somebody walks beside it, about 1 m away.'}

CARDS = {
    'power': dict(title='The wheels move next', do=['{where}', '{hand}'], yes='Ready, go', no='Not now', pic='{pic}'),
    'ros': dict(title='The robot program starts', do=['{off}', 'This takes up to a minute.'], yes='Start', pic='air'),
    'map_lost': dict(title='This deletes the map', do=['The picture of the map stays saved, but the robot forgets where it is.'], yes='Yes, go on', no='No, keep the map', pic='map'),

    'order': dict(title='Turn the {wheel} wheel forward', do=['Turn it by hand, about one full turn, as if the robot drives forward.', 'Then let go and wait 2 seconds.'], look='It goes on by itself.', pic='wheel_{n}'),
    'dir_go': dict(title='{move}', do=['Tap, then look at the wheels. They turn for 3 seconds.', 'The computer checks the speed. You only look which WAY they turn.'], yes='Turn the wheels', pic='{pic}'),
    'dir_saw': dict(title='Did the wheels turn like in the picture?', do=[], buttons=[('y', 'Yes, all four'), ('again', 'I missed it, show again'), ('n', 'No, one was different')], pic='{pic}'),
    'link_start': dict(title='The Pi goes silent, four times', do=['Leave every cable in, the program does it.', '{off}'], yes='Go on', pic='link'),
    'link_watch': dict(title='Watch the wheels: {n} of 4', do=['They speed up, then the Pi goes silent.', 'If they do NOT stop: {cut}.'], look='All four slow down together and stay still. You press nothing.', pic='link'),
    'kill_saw': dict(title='Did all four wheels brake softly?', do=['They should slow down together in about 1 second and then stay still.'], yes='Yes, softly and together', no='No', pic='link'),
    'lift_finger': dict(title='Can you reach the {where} switch?', do=['{off}', 'You press it with a finger in the next step.'], yes='Yes', no='No, leave it out', pic='lift'),

    'moves_way': dict(title='Which way did it slide?', do=[], buttons=[('y', 'To its LEFT, like the arrow'), ('n', 'To its right'), ('x', 'Not straight, or not at all')], pic='dir_slide'),
    'moves_rollers': dict(title='The wheels are on the wrong sides', do=['Look at the robot from above. The small rollers must form an X.', 'Swap the left and the right wheel, in front and at the back. Motors and cables stay.', 'Then do this test again.'], yes='I understand', pic='rollers'),

    'lidar_box': dict(title='Hold the box {side} of the robot', do=['Half a metre away from the robot.', 'Nothing else within 1 m, stand behind the box.'], look='The red dots show what the lidar sees.', yes='The box is there', pic='box_{pic}'),
    'lidar_wait': dict(title='Take the box away and wait 20 seconds', do=['Nothing moves.'], look='It counts how fast the lidar sends.', pic='lidar'),

    'map_dock': dict(title='Robot at its start?', do=['Side to the wall, about 25 cm of space between them.', 'Mark its outline with tape.', 'From now on NEVER lift or push it. That ruins the map.'], yes='It stands there', pic='dock'),
    'map_tight': dict(title='Too close: {cm} cm', do=['Something is only {cm} cm from the middle of the robot. It needs 42 cm, else it finds no way home.', 'Move the robot further away and mark it again.'], yes='I have moved it', no='Use this place anyway', pic='dock'),
    'map_drive': dict(title='Drive once round the room', do=['Hold a button to drive. Let go to stop.', 'Drive slowly past every wall.', 'Park where the delivery should end. Do not drive back yet.'], end='Save the goal here', pic='map'),
    'goal_near': dict(title='The goal is only {cm} cm from the start', do=['A goal should be at least 1.5 m away.'], yes='Drive on to the goal', no='Keep this goal', pic='map'),
    'map_home': dict(title='Now drive back to the start', do=['Park inside the tape outline, looking the same way as before.', 'It reverses at most 40 cm. Turn round and drive forward instead.'], end='I am back at the start', pic='dock'),
    'dock_front': dict(title='How far too far FORWARD is it?', do=['Measure from the tape outline to the robot, in cm.', 'Too far back? Type a minus. Exact? Type 0.'], unit='cm', pic='measure_front'),
    'dock_left': dict(title='How far too far LEFT is it?', do=['Measure in cm.', 'Too far right? Type a minus. Exact? Type 0.'], unit='cm', pic='measure_left'),
    'map_again': dict(title='The map and your tape do not agree', do=['The map says {map}, your tape says {tape}.', 'Was the number mistyped, or is it parked at an angle? Park and measure again.'], yes='Park and measure again', no='The map is wrong', pic='measure_front'),

    'goal': dict(title='Is this the right goal?', do=['The star is the goal. Another place? Tap it on the map.'], yes='Yes, this goal', pic='trip', tap=1),
    'goal_bad': dict(title='No way to that place', do=['It is too close to something, or the way is closed.', 'Next, tap a place with more space around it.'], yes='Choose another place', pic='trip'),
    'box_put': dict(title='Put the box on its way', do=['At least 1 m free beside the box.', 'The box is taller than the lidar.'], yes='The box stands there', pic='trip_box'),
    'people_many': dict(title='How many people walk around?', do=['Walk across about 2 m in front of it, not too close.'], unit='people', pic='trip_people'),
    'blocked_how': dict(title='Close the way after it starts', do=['Close it completely with a door or a wide box.', 'It waits, tries again and comes home. About 4 minutes.'], yes='Understood', pic='trip_box'),
    'nobadge_how': dict(title='At the goal: do nothing', do=['After 2 minutes it must come home with its load.'], yes='Understood', pic='trip'),
    'goal_off': dict(title='How far from its mark did it stop at the goal?', do=['In cm. Not measured? Leave it empty.'], unit='cm', pic='trip'),
    'home_off': dict(title='How far is it from the tape at the start?', do=['In cm. Not measured? Leave it empty.'], unit='cm', pic='dock'),
    'touched': dict(title='Did it touch anything or anybody?', do=[], yes='Yes, it touched', no='No', pic='trip'),
    'helped': dict(title='Did somebody have to help it?', do=[], yes='Yes', no='No, all by itself', pic='trip'),

    'hand_drive': dict(title='Drive', do=['Hold a button to drive. Let go to stop.'], end='Finished', pic='drive'),
    'drive_ok': dict(title='Did everything go normally?', do=[], yes='Yes', no='No, something was odd', pic='drive'),
    'straight': dict(title='Did it drive straight?', do=['A small wobble is fine.'], yes='Yes, straight', no='No, it went to the side', pic='dir_forward'),
    'next_anyway': dict(title='{test} did not pass', do=['Go on with the next test?'], yes='Go on', no='Stop here', pic='map'),
    'check': dict(title='{title}', do=[], yes='Go on', pic='usb'),
    'done': dict(title='Anything you saw?', do=['Only if something was special.'], yes='Next', pic='')}

STEPS = {       # what the robot says during a delivery, the first that fits counts. 'keys' = what a person does, 'tap' = one button for all of it when the robot has no mast today
    'Load': dict(title='Load the robot', do=['Put the item in and close the lid.'], tap='Loaded. Drive!', send='uoc', keys=[('u', 'Tray is up'), ('o', 'Lid is open'), ('c', 'Lid is closed')]),
    'Lower tray': dict(title='The tray goes down', do=['It drives as soon as the tray is down.'], send='d', keys=[('d', 'Tray is down')]),
    'Drive to ward': dict(title='It drives to the goal', do=['Walk beside it, about 1 m away.']),
    'Approach, 0.2 m/s': dict(title='Almost there', do=['It drives the last metre slowly.']),
    'Raise tray': dict(title='It is at the goal', do=['The tray goes up.'], send='u', keys=[('u', 'Tray is up')]),
    'Badge': dict(title='At the goal: take the item', do=['Measure with the tape: how many cm is it from its mark? It is asked at the end.', 'Then take the item.'], tap='Taken. Drive home!', send='b', keys=[('b', 'Card shown')]),
    'Pick up': dict(title='Take the item', do=['Open the lid, take it out, close the lid.'], send='oc', keys=[('o', 'Lid is open'), ('c', 'Lid is closed')]),
    'Close the lid': dict(title='Close the lid', do=['It only drives with the lid closed.'], send='c', keys=[('c', 'Lid is closed')]),
    'Return': dict(title='It drives home', do=['Keep everybody 1 m away from the start. It drives in backwards and cannot see behind.']),
    'Fault: .*needs help': dict(title='A sensor is silent: {what}', do=['The robot stands still and waits.', 'Push in the cable of that sensor.'], tap='Fixed, go on', send='b', keys=[('b', 'Fixed, go on')]),
    'Fault: ': dict(title='It stopped: {what}', do=['It goes home by itself if it can. If not, drive it home with "Drive by hand".']),
    'Stop: ': dict(title='It waits: {what}', do=['It goes on by itself when all sensors are back.']),
    'Way blocked': dict(title='Something is in the way', do=['It waits 10 seconds, then looks for another way.']),
    'Blocked: wait 60 s': dict(title='The way is blocked', do=['It waits one minute, then tries again.']),
    'Try again': dict(title='It tries again', do=['Walk beside it, about 1 m away.']),
    'Cannot reach the dock: trying again': dict(title='It finds no way home', do=['Is somebody or something at the start? Clear it, it tries again every 20 seconds.', 'Nothing there? Tap STOP, then drive it home by hand with "Drive by hand".']),
    'Delivered': dict(title='Delivered', do=[]), 'Not delivered': dict(title='Home again, not delivered', do=[]), 'Stopped by hand': dict(title='Stopped', do=[])}

HINTS = {       # shown for a few seconds
    'further': 'A bit further: one full turn, forward, without a stop. Is it the yellow wheel?',
    'back': 'It will not reverse further. It reverses at most 40 cm, and never with somebody close behind. Drive forward a little, or turn round.',
    'blocked': 'It will not go that way: something is too close. Try another direction.',
    'carried': 'Was it lifted or turned by hand? That ruins the map. Stop and make the map again.'}

DONE = {'PASS': 'Passed', 'LOOK': 'Passed, but look at the details', 'FAIL': 'Not passed', 'STOPPED': 'Stopped'}

FAILED = {      # after "Not passed": what to do, per test
    'start': ['Start it once more.', 'The same again? Push in the USB cable of the wheel ESP32.'],
    'order': ['Was it the yellow wheel, and was it turned forward? Then do it once more.', 'The same again? Two motor cables are swapped on the board.'],
    'directions': ['Look which wheel was different. Its motor cable or its sensor cable is swapped.'],
    'link': ['Do NOT drive on the floor. The ESP32 must brake by itself when the Pi is silent.'],
    'kill': ['Do NOT drive on the floor. Do "Lost connection" again first.'],
    'moves': ['Look at the wheels from above: the rollers must make an X.', 'Then do it once more.'],
    'lidar': ['Hold the box still, straight in front or straight to the left, and keep everybody else 1 m away. Then do it once more.', 'Lidar too slow? Push its USB cable in.', 'The box is right, but the robot sees it on the other side? Then the lidar is turned on its plate. Do NOT drive with it.'],
    'map': ['Drive slower past the walls and do not carry the robot.', 'Start it again. The old map is replaced.'],
    'lift': ['Look at the two switches: does the tray press each of them at its end?'],
    'empty': ['Drive it back to the start, then do it once more.'], 'box': ['Leave 1 m free beside the box, then do it once more.'],
    'people': ['Nobody closer than 1 m when it comes home. It cannot see behind its mast.'], 'nobadge': ['Drive it back to the start, then do it once more.'], 'blocked': ['Close the way completely. It must wait and then come home.']}

PROBLEMS = [    # a part of the message of the program: what it means, what to do. The first that fits counts
    ('swapped', 'Two USB cables are swapped', ['Swap the lidar cable and the lift cable at the Pi.', 'Leave the wheel ESP32 where it is.']),
    ('Nothing arrives from:.*scan', 'The lidar sends nothing', ['Does it spin? If not, push its USB cable in.', 'Then start the test again. The robot program starts fresh.']),
    ('Nothing arrives from', 'The robot program is silent', ['Start the test again.', 'The same again? Push in the USB cable of the wheel ESP32.']),
    ('No readable data|port of the ESP32', 'The wheel ESP32 does not answer', ['Push its USB cable in, at the Pi and at the ESP32.', 'Then start the test again.']),
    ('wheel does not turn', 'A wheel does not turn, or turns the wrong way', ['Do the motors have power? Is the battery in and full?', 'Turn the wheel by hand: does something rub?']),
    ('wheel races', 'A wheel was too fast', ['Cut the motor power first.', 'Usually the sensor cable of that wheel is loose. Then do "Which wheel is which" again.']),
    ('No map in this ROS', 'There is no map yet', ['Do "Make the map" first. The map is gone after every restart of the Pi.']),
    ('not on its dock', 'The robot is not at its start', ['Drive it back with "Drive by hand".', 'Was it carried? Then make the map again.']),
    ('No way home', 'It would not find the way home', ['The start is too close to a wall: 42 cm are needed from the middle of the robot.', 'Move the start, then make the map again.']),
    ('Not on the floor yet', 'First the tests with the wheels in the air', ['The robot may only drive on the floor when it brakes by itself.']),
    ('Button stays PRESSED', 'Something still wants to drive', ['Keep the motor power off.', 'Start the test again. The robot program starts fresh.']),
    ('come to rest', 'A wheel does not stand still', ['Is the motor power really off?', 'Let go of the wheels, then start again.']),
    ('where the robot is', 'The robot lost its place on the map', ['Was it carried, or was something big moved?', 'Make the map again.']),
    ('no map after', 'The map did not start', ['Is the lidar spinning? If not, push its USB cable in.', 'Then start again.']),
    ('panel.py|deliver.py', 'The delivery program did not start', ['Start the test again.', 'The same again? Restart the Pi and make the map again.']),
    ('No webcam', 'The webcam is not found', ['Push its USB cable in at the Pi, then start again.']),
    ('still runs|from another window', 'The robot program already runs somewhere else', ['Close the other window, or restart the Pi.']),
    ('Stopped, nothing moved|Nothing changed', 'Nothing moved', ['Start it again when you are ready.']),
    ('Ctrl', 'You stopped it', ['Start it again when you are ready.'])]
