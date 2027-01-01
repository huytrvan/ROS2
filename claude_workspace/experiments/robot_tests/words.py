"""Every sentence on the test page. Change the words here, the programs stay as they are.
Style: a printed test procedure. Only what a person needs for the step. Titles are nouns, steps are commands, one action each. No reasons, no chat, no codes.
Fixed terms: robot, start position, goal, motor power, wheels raised, robot software.

A card:  title   what it is about, short
         do      the steps, one action per line
         look    the expected result (optional)
         yes, no the two buttons. Each says what it does
         pic     the picture, a name from pictures in screen.html
{words in brackets} are filled in by day.py. {hand}, {off} and {cut} come from STOP below."""

STOP = {        # how the motors lose their power today
    'plug': dict(hand='Keep one hand on the battery plug.', off='Keep hands clear of the wheels.', cut='UNPLUG THE BATTERY'),
    'button': dict(hand='Release the red button. Keep one hand on it.', off='Press the red button.', cut='PRESS THE RED BUTTON')}

PLAN = [        # the list on the left of the page, in this order
    ('Preparation', ['check', 'start', 'order']),
    ('Wheels raised', ['directions', 'link', 'kill', 'lift']),
    ('On the floor', ['moves', 'lidar', 'map']),
    ('Deliveries', ['empty', 'box', 'people', 'nobadge', 'blocked']),
    ('Additional tests', ['load', 'drive', 'keys', 'hand', 'slow', 'forward', 'side', 'turn', 'square', 'still', 'power', 'power_floor', 'estop', 'tray', 'camera', 'early', 'demo'])]

NEEDS = {'lift': 'lift', 'tray': 'lift', 'early': 'lift', 'estop': 'button', 'camera': 'camera', 'demo': 'camera'}       # left out when the robot does not have it today

RAISED, AT_START, TAPE = 'Raise the robot. All four wheels must be clear of the floor.', 'Place the robot at the start position.', 'Prepare tape and a tape measure.'
TESTS = {       # name: title, purpose, picture, preparation
    'check': ('System check', 'Checks cables, devices and software.', 'usb', ['Connect the wheel ESP32 and the lidar.', 'Keep the wheels off the floor while connecting the battery.']),
    'start': ('Software start', 'Checks communication with the wheel ESP32.', 'air', [RAISED]),
    'order': ('Wheel identification', 'Checks which cable goes to each wheel.', 'order', [RAISED]),
    'directions': ('Wheel directions', 'Checks the direction of each wheel.', 'dir_forward', [RAISED]),
    'link': ('Connection loss', 'Checks braking when the Pi stops sending commands.', 'link', [RAISED, 'Leave all cables connected.']),
    'kill': ('Software crash', 'Checks braking when the software stops.', 'link', [RAISED]),
    'lift': ('Lift limit switches', 'Checks that the tray stops at the top and bottom.', 'lift', ['Connect both limit switches.']),
    'moves': ('Basic movements', 'Checks forward, sideways and turning.', 'dir_slide', ['Place the robot on the floor.', 'Clear 1 m on every side.']),
    'lidar': ('Lidar orientation', 'Checks the front and left directions of the lidar.', 'box_front', ['Place the robot on the floor, 1 m from walls and people.', 'Prepare one box.']),
    'load': ('Load map', 'Loads the saved map.', 'dock', ['Place the robot at the start position.']),
    'map': ('Make map', 'Creates the map.', 'map', ['Place the robot at the start position, side 25 cm from the wall.']),
    'empty': ('Delivery, clear path', 'Checks one complete delivery.', 'trip', [AT_START, 'Clear the path.']),
    'box': ('Delivery, box in the path', 'Checks driving around an obstacle.', 'trip_box', [AT_START, 'Prepare a box wider than 30 cm and taller than the lidar.']),
    'people': ('Delivery, people walking', 'Checks that the robot gives way to people.', 'trip_people', [AT_START, 'One person crosses the path, ready to step aside.']),
    'nobadge': ('Delivery, no collection', 'Checks the return with the item.', 'trip', [AT_START]),
    'blocked': ('Delivery, path blocked', 'Checks waiting, retry and return.', 'trip_box', [AT_START, 'Use a door or a wide box to block the path.']),
    'drive': ('Manual driving', 'All data is recorded.', 'drive', ['Place the robot on the floor.', 'Clear 2 m on every side.']),
    'keys': ('Manual driving and lift', 'Slow control of wheels and lift.', 'drive', ['Clear 2 m on every side.', 'Keep the wheels off the floor if the raised-wheel tests are not complete.']),
    'hand': ('Gyro', 'Checks the turn angle measured by the gyro.', 'dir_turn', ['Place the robot on the floor.']),
    'slow': ('Forward, 30 cm', 'First movement on the floor.', 'dir_forward', ['Place the robot on the floor.', 'Clear 1 m in front.']),
    'forward': ('Forward, 1 m, three runs', 'Measures the accuracy.', 'dir_forward', [TAPE]),
    'side': ('Sideways, 1 m, three runs', 'Measures the accuracy.', 'dir_slide', [TAPE]),
    'turn': ('Full turn', 'Measures the accuracy.', 'dir_turn', ['Place tape along one side of the robot.']),
    'square': ('Square, 2 m', 'Measures the drift.', 'trip', ['Clear 3 m x 3 m.', TAPE]),
    'still': ('Standstill', 'Measures the drift.', 'air', ['Place the robot on the floor.']),
    'power': ('5 V supply, wheels raised', 'Checks the supply of the Pi.', 'power', [RAISED]),
    'power_floor': ('5 V supply, on the floor', 'Checks the supply of the Pi under load.', 'power', ['Clear 2 m in front and behind.', 'Place 1 kg on the robot.']),
    'estop': ('Red button', 'Checks that the red button stops the robot.', 'power', ['Clear 2 m in front and behind.']),
    'tray': ('Tray', 'Checks that the tray holds the load and stops.', 'lift', ['Place 1 kg in the tray.']),
    'camera': ('Camera', 'Measures the AprilTag accuracy.', 'usb', ['Prepare tag 16 and a tape measure.']),
    'early': ('Early lift', 'Measures the time saved.', 'lift', ['Place 1 kg in the tray.']),
    'demo': ('Full demonstration', 'Runs the complete sequence.', 'trip', ['Attach both AprilTags to the wall.'])}

WHERE = {       # the first line of the card before the motors move
    'air': 'Keep the wheels off the floor. Keep hands away.',
    'floor': 'Clear {free} around the robot. Keep hands away.',
    'map': 'Clear the room. Walk beside the robot, not behind it.',
    'home': 'Mark the robot position with tape: this is the goal. Keep hands away.',
    'dock': 'Walk beside the robot, 1 m away.'}

CARDS = {
    'power': dict(title='Motors on', do=['{where}', '{hand}'], yes='Start motors', no='Cancel', pic='{pic}'),
    'ros': dict(title='Robot software start', do=['{off}'], yes='Start', pic='air'),
    'no_webcam': dict(title='{found}', do=['Check the webcam cable at the Pi. Without a webcam, the robot uses only the map, no AprilTags.'], yes='Check again', no='Continue without webcam', pic=''),
    'map_lost': dict(title='Map will be deleted', do=[], yes='Delete map', no='Keep map', pic='map'),

    'order': dict(title='Turn the {wheel} wheel forward', do=['Turn the wheel by hand, one full turn.', 'Release it and wait 2 seconds.'], pic='wheel_{n}'),
    'dir_go': dict(title='{move}', do=['Watch the direction of each wheel.'], yes='Start wheels', pic='{pic}'),
    'dir_saw': dict(title='Did all wheels turn as shown?', do=[], buttons=[('y', 'Yes'), ('again', 'Repeat'), ('n', 'No')], pic='{pic}'),
    'link_start': dict(title='Connection loss, four runs', do=['{off}'], yes='Continue', pic='link'),
    'link_watch': dict(title='Connection loss, run {n} of 4', do=['If the wheels do NOT stop: {cut}.'], pic='link'),
    'kill_saw': dict(title='Did all four wheels brake together?', do=[], yes='Yes', no='No', pic='link'),
    'lift_finger': dict(title='Can you reach the {where} switch?', do=['{off}', 'Next, you will press this switch by hand.'], yes='Can reach', no='Skip', pic='lift'),

    'moves_way': dict(title='Which way did the robot move sideways?', do=[], buttons=[('y', 'Left'), ('n', 'Right'), ('x', 'Not straight, or no movement')], pic='dir_slide'),
    'moves_rollers': dict(title='Wheels mounted on the wrong side', do=['Swap front-left with front-right, and rear-left with rear-right. Do not move motors or cables.', 'Seen from above, the rollers must form an X.'], yes='Close', pic='rollers'),

    'lidar_box': dict(title='Hold the box {side} of the robot', do=['Distance: 50 cm.', 'Stand behind the box. Keep everything else 1 m away.'], yes='Box in position', pic='box_{pic}'),
    'lidar_wait': dict(title='Lidar scan rate, 20 seconds', do=['Remove the box.'], pic='lidar'),

    'map_dock': dict(title='Start position', do=['Place the robot with its side 25 cm from the wall.', 'Mark its outline with tape.', 'Do NOT lift or push the robot after this step.'], yes='Robot in position', pic='dock'),
    'map_tight': dict(title='Start position too close', do=['Distance to the nearest object: {cm} cm. Required: 42 cm.', 'Move the robot and mark the outline again.'], yes='Robot moved', no='Use anyway', pic='dock'),
    'map_drive': dict(title='Drive to make the map', do=['Hold a button to drive. Release it to stop.', 'Drive slowly past every wall. Stop at the goal.'], end='Save goal', pic='map'),
    'goal_near': dict(title='Goal is only {cm} cm from the start position', do=['Recommended: at least 1.5 m.'], yes='Continue driving', no='Keep goal', pic='map'),
    'map_home': dict(title='Return to the start position', do=['Stop inside the tape outline, facing the original direction.', 'Reverse limit: 40 cm.'], end='At start position', pic='dock'),
    'dock_front': dict(title='Forward offset', do=['Distance from the tape outline. Forward +, backward -.'], unit='cm', pic='measure_front'),
    'dock_left': dict(title='Left offset', do=['Distance from the tape outline. Left +, right -.'], unit='cm', pic='measure_left'),
    'map_again': dict(title='Map and tape differ', do=['Map: {map}. Tape: {tape}.', 'Check the entered value and the angle of the robot.'], yes='Park and measure again', no='Reject map', pic='measure_front'),

    'load_dock': dict(title='Start position', do=['Motors off.', 'Place the robot exactly at the start position.'], yes='Load map', pic='dock'),
    'goal': dict(title='Delivery goal', do=['The star shows the goal. Tap the map to change it.'], yes='Confirm goal', pic='trip', tap=1),
    'goal_bad': dict(title='Goal cannot be reached', do=['Select a goal with more free space.'], yes='Select another goal', pic='trip'),
    'box_put': dict(title='Box in the path', do=['Place the box in the path. Leave 1 m free beside it.'], yes='Box in position', pic='trip_box'),
    'people_many': dict(title='Number of people walking', do=['Cross the path 2 m in front of the robot.'], unit='people', pic='trip_people'),
    'blocked_how': dict(title='Blocking the path', do=['Wait until the robot has started.', 'Block the path completely.'], yes='Continue', pic='trip_box'),
    'nobadge_how': dict(title='No collection at the goal', do=['Do not touch the robot. It returns after 2 minutes.'], yes='Continue', pic='trip'),
    'goal_off': dict(title='Distance from the mark at the goal', do=['Leave empty if not measured.'], unit='cm', pic='trip'),
    'home_off': dict(title='Distance from the tape at the start position', do=['Leave empty if not measured.'], unit='cm', pic='dock'),
    'touched': dict(title='Did the robot touch an object or a person?', do=[], yes='Yes', no='No', pic='trip'),
    'helped': dict(title='Did anyone have to help the robot?', do=[], yes='Yes', no='No', pic='trip'),

    'hand_drive': dict(title='Manual driving', do=['Hold a button to drive. Release it to stop.'], end='Finish', pic='drive'),
    'drive_ok': dict(title='Was the behaviour normal?', do=[], yes='Yes', no='No', pic='drive'),
    'straight': dict(title='Did the robot drive straight?', do=[], yes='Yes', no='No', pic='dir_forward'),
    'next_anyway': dict(title='{test}: not passed', do=[], yes='Next test', no='Stop', pic='map'),
    'check': dict(title='{title}', do=[], yes='Continue', pic='usb'),
    'done': dict(title='Remarks', do=['Optional.'], yes='Next', pic='')}

STEPS = {       # the phases of a delivery, the first that fits counts. 'keys' = what a person does, 'tap' = one button for all of it when the robot has no mast today
    'Load': dict(title='Loading', do=['Place the item in the robot and close the lid.'], tap='Run delivery', send='uoc', keys=[('u', 'Tray is up'), ('o', 'Lid is open'), ('c', 'Lid is closed')]),
    'Lower tray': dict(title='Lowering the tray', do=[], send='d', keys=[('d', 'Tray is down')]),
    'Drive to ward': dict(title='Driving to the goal', do=['Walk beside the robot, 1 m away.']),
    'Approach, 0.2 m/s': dict(title='Approaching', do=[]),
    'Raise tray': dict(title='Goal reached', do=[], send='u', keys=[('u', 'Tray is up')]),
    'Badge': dict(title='Collection at the goal', do=['Measure the distance to the mark.', 'Remove the item.'], tap='Return', send='b', keys=[('b', 'Card shown')]),
    'Pick up': dict(title='Collection', do=['Open the lid, remove the item, close the lid.'], send='oc', keys=[('o', 'Lid is open'), ('c', 'Lid is closed')]),
    'Close the lid': dict(title='Close the lid', do=[], send='c', keys=[('c', 'Lid is closed')]),
    'Return': dict(title='Returning', do=['Keep everybody 1 m away from the start position.']),
    'Fault: .*needs help': dict(title='Sensor fault: {what}', do=['Check the cable of this sensor.'], tap='Continue', send='b', keys=[('b', 'Continue')]),
    'Fault: ': dict(title='Stopped: {what}', do=['If the robot does not return, use "Manual driving".']),
    'Stop: ': dict(title='Waiting: {what}', do=[]),
    'Way blocked': dict(title='Path blocked, waiting 10 s', do=[]),
    'Blocked: wait 60 s': dict(title='Path blocked, waiting 60 s', do=[]),
    'Try again': dict(title='Trying again', do=[]),
    'Cannot reach the dock: trying again': dict(title='No path to the start position', do=['Clear the start position.', 'If it is clear, press STOP and use "Manual driving".']),
    'Delivered': dict(title='Delivery complete', do=[]), 'Not delivered': dict(title='Returned without delivery', do=[]), 'Stopped by hand': dict(title='Stopped', do=[])}

MENU = dict(title='ExcelBot 2026C', about=['A student-built robot that brings medicine to hospital nurses.',        # the box under the title. Move a word out of the last line when the real robot has shown it
    ('Why', 'The tray rises to 1 m, so the nurse does not bend.'), ('Driving', 'By itself, with a laser scanner and a map it made.'), ('Wheels', 'Move it sideways without turning.'),
    ('Safety', 'It goes around obstacles, and brakes if its computer fails.'), ('Still testing', 'Red button, tray lift, card lock, AprilTags, giving way to people.')], tests='Robot tests', map='Make map', stops='Locations', demo='Demo')       # the first page
STAGES = ['Start', 'Goal', 'Back at start']       # the three stops of the line on the demo page
DEMO = [        # the demo page: step of the robot, stage (None = stays), what the audience reads, at most four words. The first that fits counts
    ('Load', 0, 'Waiting for item'), ('Lower tray', None, 'Lowering tray'), ('Drive to ward', 1, 'Driving to {stop}'), ('Approach', None, 'Approaching'),
    ('Raise tray', 2, 'Goal reached'), ('Badge', 2, 'Waiting for collection'), ('Pick up', 2, 'Waiting for collection'), ('Close the lid', None, 'Close the lid'),
    ('Return', 3, 'Returning to start'), ('Fault: lift', None, 'Lift fault'), ('Fault', None, 'Needs help'), ('Stop: ', None, 'Waiting for sensor'), ('Way blocked', None, 'Path blocked, waiting'), ('Blocked', None, 'Path blocked'),
    ('Try again', None, 'Trying again'), ('Cannot reach', None, 'Return path blocked'), ('Delivered', 4, 'Delivery complete'), ('Not delivered', 4, 'Returned with item'), ('Stopped', None, 'Stopped')]
SIGN = {0: 'Loading', 1: 'To goal', 2: 'At goal', 3: 'Returning', 4: 'Delivered', 'person': 'Giving way', 'wait': 'Waiting', 'home': 'Returned', 'bad': 'Stopped'}       # the phone on the robot, at most two words
STOPPED = 'The motors still have power: press the red button before you touch the robot. Drive it back with "Manual driving" in the robot tests.'
STATS = {       # the drop-down at the end of the demo
    'done': 'Delivered and returned', 'total': 'Total time', 'way': 'Time to the location', 'speed': 'Top speed', 'near': 'Closest obstacle to the robot centre',
    'goal': 'Distance from the exact location, by its own map', 'home': 'Distance from the exact start, by its own map', 'tag': 'AprilTag seen at the location', 'tag0': 'AprilTag used at the start',
    'pauses': 'Pauses by the operator', 'gave': 'Times it gave way', 'load': 'Pi load', 'max': 'at most '}
GIVES_WAY = {'wait': 'Waiting', 'slow': 'Slowing down', 'move left': 'Moving left', 'move right': 'Moving right', 'make way': 'Reversing'}       # what decide.py does, below PERSON
PERSON = 'Giving way'       # instead, while decide.py makes way

HINTS = {       # shown for a few seconds
    'further': 'Turn the yellow wheel one full turn without a pause.',
    'back': 'Reverse limit reached. Drive forward or turn.',
    'blocked': 'Obstacle too close. Drive in another direction.',
    'carried': 'Robot was lifted or turned. Stop and repeat "Make map".'}

DONE = {'PASS': 'Passed', 'LOOK': 'Passed with remarks', 'FAIL': 'Not passed', 'STOPPED': 'Stopped'}

AGAIN = ['Return the robot to the start position and repeat the test.']
FAILED = {      # after "Not passed": what to do, per test
    'load': ['Place the robot exactly at the start position. Then load the map again.', 'If furniture was moved, repeat "Make map".'],
    'start': ['Repeat the test.', 'If it fails again, check the USB cable of the wheel ESP32.'],
    'order': ['Repeat the test. Turn only the yellow wheel, forward.', 'If it fails again, two motor cables are swapped.'],
    'directions': ['Check the motor and sensor cable of the wheel that differed.'],
    'link': ['Do NOT drive on the floor.'],
    'kill': ['Do NOT drive on the floor. Repeat "Connection loss" first.'],
    'moves': ['Seen from above, the rollers must form an X.', 'Repeat the test.'],
    'lidar': ['Repeat the test. Hold the box still. Keep everybody else 1 m away.', 'Scan rate too low: check the lidar USB cable.', 'Wrong side again: the lidar is mounted facing the wrong way. Do NOT drive.'],
    'map': ['Repeat the test. Drive more slowly past the walls. Do not lift the robot.'],
    'lift': ['Check that the tray presses the top and bottom limit switches.'],
    'empty': AGAIN, 'box': ['Leave 1 m free beside the box.'] + AGAIN,
    'people': ['Keep everybody 1 m away during the return.'], 'nobadge': AGAIN, 'blocked': ['Block the path completely and repeat the test.']}

REPEAT = 'Repeat the test.'
PROBLEMS = [    # a part of the message of the program: what it means, what to do. The first that fits counts
    ('swapped', 'USB cables swapped', ['Swap the lidar cable and the lift cable at the Pi.', 'Do not move the cable of the wheel ESP32.']),
    ('Nothing arrives from:.*scan', 'No lidar data', ['Check that the lidar spins. If not, check its USB cable.', REPEAT]),
    ('Nothing arrives from', 'No data from the robot software', [REPEAT, 'If it fails again, check the USB cable of the wheel ESP32.']),
    ('No readable data|port of the ESP32', 'No data from the wheel ESP32', ['Check its USB cable at the Pi and at the ESP32.', REPEAT]),
    ('wheel does not turn', 'Wheel does not turn correctly', ['Check the motor power and the battery.', 'Turn the wheel by hand. Check that it moves freely.']),
    ('wheel races', 'Wheel too fast', ['Turn off the motor power.', 'Check the sensor cable of this wheel. Then repeat "Wheel identification".']),
    ('No saved map', 'No saved map', ['Run "Make map" first.']),
    ('No map in this ROS', 'No map available', ['Run "Make map" first.']),
    ('not on its dock', 'Robot not at the start position', ['Return the robot with "Manual driving".', 'If the robot was lifted, repeat "Make map".']),
    ('No way home', 'No path back to the start position', ['Move the start position. Required: 42 cm from the robot centre to the wall.', 'Repeat "Make map".']),
    ('Not on the floor yet', 'Tests with raised wheels not complete', ['Complete these tests first.']),
    ('Button stays PRESSED', 'Drive command still active', ['Keep the motor power off.', REPEAT]),
    ('come to rest', 'Wheel still moving', ['Check that the motor power is off.', 'Release the wheels and repeat the test.']),
    ('where the robot is', 'Position on the map lost', ['Repeat "Make map". Do not lift the robot.']),
    ('no map after', 'The map did not start', ['Check that the lidar spins. If not, check its USB cable.', REPEAT]),
    ('panel.py|deliver.py', 'Delivery software did not start', [REPEAT, 'If it fails again, restart the Pi and repeat "Make map".']),
    ('No webcam', 'Webcam not found', ['Check its USB cable at the Pi.', REPEAT]),
    ('still runs|from another window', 'Robot software already running', ['Close the other window, or restart the Pi.']),
    ('Stopped, nothing moved|Nothing changed', 'Test cancelled', []),
    ('Ctrl', 'Test stopped by the operator', [])]
