"""Every sentence on the test page. Change the words here, the programs stay as they are.
Style: a printed test procedure. Only what a person needs for the step. Titles are nouns, steps are commands, one action each. No reasons, no chat, no codes.
Fixed terms: robot, start position, goal, motor power, wheels raised, robot software.

A card:  title   what it is about, short
         do      the steps, one action per line
         look    the expected result (optional)
         yes, no the two buttons. Each says what it does
         pic     the picture, a name from pictures in screen.html
{words in brackets} are filled in by day.py. {hand}, {off}, {safe}, {on} and {cut} come from STOP below."""

# How the robot loses its power: one main switch (2 Jan 2027, no red button and no relay any more). The switch can turn the Pi off too, so no test may ask for it in the middle: `tray` and `estop` are off the page
STOP = dict(hand='Keep one hand on the switch.', off='Keep hands clear of the wheels.', safe='Keep hands clear until the motors are off.', on='Turn on the motor power BEFORE you continue.', cut='TURN THE SWITCH OFF')

PLAN = [        # the list on the left of the page, in this order. The first one that is not passed is next
    ('Safety', ['check', 'start', 'order', 'directions', 'link', 'kill', 'lift', 'tray', 'moves', 'estop']),
    ('Accuracy', ['forward', 'side', 'turn']),
    ('Map and deliveries', ['lidar', 'map', 'load', 'empty', 'box', 'people']),
    ('AprilTags and demo', ['camera', 'demo']),
    ('After wheel change', []),          # `moves` stands here as long as a delivery has passed since the last reset
    ('Optional', ['drive', 'keys', 'nobadge', 'blocked', 'power_floor'])]
EXTRA = ('After wheel change', 'Optional')       # never suggested as the next test
# Not on the page since 1 Jan (repeat what others show), still there in a terminal, for example ~/t square: hand, slow, square, still, power, early

NEEDS = {'lift': 'lift', 'tray': 'button', 'early': 'lift', 'estop': 'button', 'camera': 'camera', 'demo': 'camera'}       # left out when the robot does not have it today

RAISED, AT_START, TAPE = 'Raise the robot. All four wheels must be clear of the floor.', 'Place the robot at the start position.', 'Prepare tape and a tape measure.'
TESTS = {       # name: title, purpose, picture, preparation
    'check': ('System check', 'Checks cables, devices and software.', 'usb', ['Connect the wheel ESP32 and the lidar.', 'Keep the wheels raised while connecting the battery.']),
    'start': ('Robot software start', 'Checks communication with the wheel ESP32.', 'air', [RAISED]),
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
    'people': ('Delivery, people walking', 'Checks that the robot gives way to people.', 'trip_people', [AT_START, 'Have one or more people ready to cross the path and step aside.']),
    'nobadge': ('Delivery, no collection', 'Checks the return with the item.', 'trip', [AT_START]),
    'blocked': ('Delivery, path blocked', 'Checks waiting, retry and return.', 'trip_box', [AT_START, 'Have a door or a wide box ready to block the path.']),
    'drive': ('Manual driving', 'All data is recorded.', 'drive', ['Place the robot on the floor.', 'Clear 2 m on every side.', 'Use the buttons on the page or the keyboard.']),
    'keys': ('Manual driving and lift', 'Slow control of wheels and lift.', 'drive', ['Clear 2 m on every side.', 'Keep the wheels raised if "Connection loss" is not passed.']),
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

TO_GOAL = 'Distance from the mark at the goal, and from the tape outline after the return.'
MEASURE = {     # what a person measures in this test. Shown before "Run"
    'map': 'Distance from the tape outline, after the drive back.', 'empty': TO_GOAL, 'box': TO_GOAL, 'people': TO_GOAL, 'demo': TO_GOAL, 'early': TO_GOAL,
    'nobadge': 'Distance from the tape outline after the return.', 'blocked': 'Distance from the tape outline after the return.',
    'drive': 'Stopping distance (optional).', 'forward': 'Distance driven and drift to the side.', 'side': 'Distance driven and drift forward or backward.',
    'turn': 'Angle between the robot and the tape.', 'square': 'Distance from the tape outline.', 'power': 'Lowest and highest voltage (optional).', 'power_floor': 'Lowest and highest voltage (optional).',
    'lift': 'Load and total travel of the tray.', 'tray': 'Largest drop of the tray after a stop.', 'camera': 'Distance from the camera to the AprilTag.'}

WHERE = {       # the first line of the card before the motors move
    'air': 'Keep the wheels raised. Keep hands away.',
    'floor': 'Clear {free} around the robot. Keep hands away.',
    'map': 'Clear the room. Walk beside the robot, not behind it.',
    'home': 'Mark the robot position with tape: this is the goal. Keep hands away.',
    'dock': 'Walk beside the robot, 1 m away.',
    'forward': 'The robot drives 30 cm forward. Clear 1 m around it.',
    'slide': 'The robot moves 30 cm to the left. Clear 1 m around it.',
    'turn': 'The robot turns 90 degrees to the left. Clear 1 m around it.',
    'square': 'Clear {free}. Keep hands away.',
    'tray': 'Keep hands away from the tray.',
    'tray_first': 'Place 1 kg in the tray. Keep hands away from the tray.',
    'tray_down': 'The tray moves down. Keep hands away from the tray.'}

CARDS = {
    'power': dict(title='Motor power', do=['{where}', '{hand}'], yes='Start motors', no='Cancel', pic='{pic}'),
    'ros': dict(title='Robot software start', do=['{off}'], yes='Start', pic='air'),
    'no_webcam': dict(title='{found}', do=['Check the webcam cable at the Pi. Without a webcam, the robot uses only the map, no AprilTags.'], yes='Check again', no='Continue without webcam', pic=''),
    'map_lost': dict(title='Map will be deleted', do=[], yes='Delete map', no='Keep map', pic='map'),

    'order': dict(title='Turn the {wheel} wheel forward', do=['Turn the wheel by hand, one full turn.', 'Release it and wait 2 seconds.'], pic='wheel_{n}'),
    'dir_go': dict(title='{move}', do=['Watch the direction of each wheel.'], yes='Start wheels', pic='{pic}'),
    'dir_saw': dict(title='Did all wheels turn as shown?', do=[], buttons=[('y', 'Yes'), ('again', 'Repeat'), ('n', 'No')], pic='{pic}'),
    'link_start': dict(title='Connection loss, four runs', do=['{off}'], yes='Continue', pic='link'),
    'link_watch': dict(title='Connection loss, run {n} of 4', do=['If the wheels do NOT stop: {cut}.'], pic='link'),
    'kill_saw': dict(title='Did all four wheels brake together?', do=[], yes='Yes', no='No', pic='link'),
    'lift_finger': dict(title='Can you press the {where} switch by hand?', do=['{safe}', 'Skip it if the tray already presses this switch.'], yes='Can press', no='Skip', pic='lift'),
    'lift_press': dict(title='Press the {where} switch now', do=['Time limit: 20 seconds.'], pic='lift'),
    'lift_untested': dict(title='{where} switch not tested', do=['If the tray reaches this end and the motor still runs: {cut}.'], yes='Continue', pic='lift'),

    'moves_way': dict(title='Which way did the robot move sideways?', do=['Seen from behind the robot.'], buttons=[('y', 'Left'), ('n', 'Right'), ('x', 'Not straight, or no movement')], pic='dir_slide'),
    'moves_rollers': dict(title='Wheels mounted on the wrong side', do=['{safe}', 'Swap front-left with front-right, and rear-left with rear-right. Do not move motors or cables.', 'Seen from above, the rollers must form an X.'], yes='Close', pic='rollers'),

    'lidar_box': dict(title='Hold the box {side} of the robot', do=['Distance: 50 cm.', 'Stand behind the box. Keep everything else 1 m away.'], yes='Box in position', pic='box_{pic}'),
    'lidar_wait': dict(title='Lidar scan rate, 20 seconds', do=['Remove the box and wait.'], pic='lidar'),

    'map_dock': dict(title='Start position', do=['Place the robot with its side 25 cm from the wall.', 'Mark its outline with tape.', 'Do NOT lift or push the robot after this step.'], yes='Robot in position', pic='dock'),
    'map_tight': dict(title='Start position too close', do=['From the robot centre to the nearest object: {cm} cm. Required: 42 cm.', 'Move the robot and mark the tape outline again.'], yes='Moved, check again', no='Use anyway', pic='dock'),
    'map_drive': dict(title='Drive to make the map', do=['Hold a direction button to drive. Release it to stop.', 'Drive slowly past every wall. Stop at the goal.'], end='Save goal', pic='map'),
    'goal_near': dict(title='Goal is only {cm} cm from the start position', do=['Recommended: at least 1.5 m.'], yes='Continue driving', no='Keep goal', pic='map'),
    'map_home': dict(title='Drive back to the start position', do=['Stop inside the tape outline, facing the original direction.', 'The robot reverses 40 cm at most.'], end='At start position', pic='dock'),
    'dock_front': dict(title='Forward offset', do=['Measure from the tape outline to the front of the robot.', 'Too far forward: +. Too far back: -.'], unit='cm', pic='measure_front'),
    'dock_left': dict(title='Left offset', do=['Measure from the tape outline to the left side of the robot.', 'Too far left: +. Too far right: -.'], unit='cm', pic='measure_left'),
    'map_again': dict(title='Map and tape differ', do=['Map: {map}. Tape: {tape}.', 'Check the entered value and the angle of the robot.'], yes='Correct and measure again', no='Reject map', pic='measure_front'),

    'load_dock': dict(title='Start position', do=['{safe}', 'Place the robot exactly at the start position.'], yes='Load map', pic='dock'),
    'goal': dict(title='Delivery goal', do=['The star shows the goal. Tap the map to change it.'], yes='Confirm goal', pic='trip', tap=1),
    'goal_bad': dict(title='Goal cannot be reached', do=['The goal needs more free space around it.'], yes='Select another goal', pic='trip'),
    'box_put': dict(title='Box in the path', do=['Place the box in the path. Leave 1 m free beside it.'], yes='Box in position', pic='trip_box'),
    'people_many': dict(title='Number of people walking', do=['They cross the path 2 m in front of the robot during the run.'], unit='people', pic='trip_people'),
    'blocked_how': dict(title='Blocking the path', do=['Block the path after the robot has started, not before.', 'Block it completely.'], yes='Continue', pic='trip_box'),
    'nobadge_how': dict(title='No collection at the goal', do=['Do not touch the robot. It returns after 2 minutes.'], yes='Continue', pic='trip'),
    'goal_off': dict(title='Distance from the mark at the goal', do=['Measured while the robot was at the goal, from the mark to the same point on the robot.', 'Leave empty if not measured.'], unit='cm', pic='measure_mark'),
    'home_off': dict(title='Distance from the tape outline', do=['Measure now, from a corner of the outline to the same corner of the robot.', 'Leave empty if not measured.'], unit='cm', pic='measure_mark'),
    'touched': dict(title='Did the robot touch an object or a person?', do=[], yes='Yes', no='No', pic='trip'),
    'helped': dict(title='Did anyone have to help the robot?', do=[], yes='Yes', no='No', pic='trip'),

    'slow_start': dict(title='First 30 cm, slowly', do=['{safe}', 'Clear 1 m in front of the robot.'], yes='Continue', pic='dir_forward'),
    'metre_start': dict(title='Start mark', do=['{safe}', 'The robot drives 1 m {side}. Clear 2 m there. Move the robot if it needs more space.', 'Mark the position of the robot on the floor.'], yes='Position marked', pic='dir_forward'),
    'metre_far': dict(title='Distance driven', do=['{off}', 'Measure from the start mark to the same point on the robot. Example: 0.98.'], unit='m', pic='far_{pic}'),
    'metre_off': dict(title='Drift from the straight line', do=['Measure from the straight line to the same point on the robot.', '{way}'], unit='cm', pic='off_{pic}'),
    'gyro_mark': dict(title='Direction of the robot', do=['{safe}', 'Mark on the floor which way the front points.'], yes='Direction marked', pic='dir_turn'),
    'gyro_turn': dict(title='Turn the robot by hand', do=['Lift the robot.', 'Turn it 90 degrees to the left.', 'Put it down.'], yes='Robot turned', pic='dir_turn'),
    'turn_start': dict(title='Full turn to the left', do=['{safe}', 'Put tape on the floor along one side of the robot.'], yes='Tape in place', pic='dir_turn'),
    'turn_off': dict(title='Angle between the robot and the tape', do=['{off}', 'Measure between the side of the robot and the tape.', 'Turned too far: +. Not far enough: -.'], unit='degrees', pic='angle'),
    'square_start': dict(title='Square, 2 m, to the {side}', do=['{safe}', 'Mark the outline of the robot with tape.'], yes='Outline marked', pic='trip'),
    'square_front': dict(title='Forward offset', do=['{off}', 'Measure from the tape outline to the front of the robot.', 'Too far forward: +. Too far back: -.'], unit='cm', pic='measure_front'),
    'square_more': dict(title='{n} of 5 pairs complete', do=['One pair is a square to the left and a square to the right.'], yes='Next pair', no='Finish', pic='trip'),
    'still_start': dict(title='Standstill, 2 minutes', do=['{safe}', 'Place the robot on the floor.', 'Do not touch it until the result appears.'], yes='Start measurement', pic='air'),
    'volts_low': dict(title='Lowest voltage on the multimeter', do=['Leave empty if not measured.'], unit='V', pic='power'),
    'volts_high': dict(title='Highest voltage on the multimeter', do=['Leave empty if not measured.'], unit='V', pic='power'),
    'goal_mark': dict(title='Goal position', do=['{safe}', 'Mark the position of the robot on the floor.'], yes='Position marked', pic='dock'),

    'estop_go': dict(title='Red button, stop {n} of 5', do=['The robot drives {way}.', 'Press the red button about 2 seconds after it starts.', 'Leave it pressed and take your hand away.'], yes='Start robot', pic='power'),
    'estop_missed': dict(title='The robot finished the distance. Did you press the red button?', do=[], yes='Yes', no='No', pic='power'),
    'estop_still': dict(title='Is the motor LED off and the robot standing still?', do=['Stopping distance: {cm} cm.'], yes='Yes', no='No', pic='power'),

    'lift_start': dict(title='Limit switches', do=['{safe}', 'Keep the motor power off while your hand is in the lift.'], yes='Continue', pic='lift'),
    'lift_load': dict(title='Load in the tray', do=['{safe}', 'Place 1 kg in the tray.', 'Enter the exact load.'], unit='kg', pic='lift'),
    'lift_way': dict(title='Total travel of the tray', do=['Measure from the lowest to the highest position of the tray.'], unit='cm', pic='lift_way'),
    'lift_connect': dict(title='Connect to the lift', do=['{safe}', 'Keep hands away from the tray.'], yes='Connect', pic='lift'),
    'tray_go': dict(title='Tray, stop {n} of 5', do=['The tray moves {way}.', 'Press the red button {when}. Leave it pressed.', 'Wait for the next question, up to 12 seconds.'], yes='Start tray', pic='lift'),
    'tray_end': dict(title='The tray reached the end. Did you press the red button before that?', do=[], yes='Yes', no='No', pic='lift'),
    'tray_stop': dict(title='Did the tray stop immediately?', do=[], yes='Yes', no='No', pic='lift'),
    'tray_sank': dict(title='Largest drop of the tray after a stop', do=['Enter 0 if it did not move.'], unit='cm', pic='lift_drop'),
    'tray_up': dict(title='Lock closed, tray up', do=['{safe}', 'Start the table "Tray up" on the sheet: lock and cards.'], yes='Open lock', pic='lift'),
    'tray_open': dict(title='Lock open, tray up', do=['Complete the rest of the table.', 'Place the 1 kg load back in the tray and close the lid.'], yes='Close lock', pic='lift'),

    'early_more': dict(title='Optional: early lift, delivery {n} of 3', do=[], yes='Start delivery', no='Finish', pic='lift'),
    'early_start': dict(title='Start position', do=['{safe}', 'Place the robot at the start position, facing the original direction.', 'Place the 1 kg load in the tray.'], yes='Robot in position', pic='dock'),
    'early_go': dict(title='Tray rises while driving', do=['The tray starts to rise 1 m before the goal.', 'Keep everybody out of the path.', 'Keep hands away until the robot and the tray stop.'], yes='Continue', pic='lift'),
    'people_more': dict(title='{n} of 10 deliveries complete', do=[], yes='Next delivery', no='Finish', pic='trip_people'),

    'tag_dock': dict(title='AprilTag 0 at the start position', do=['{safe}', 'Place the robot at the start position.', 'Attach AprilTag 0 at camera height, 1.5 to 2 m in front of the robot, at most 40 cm left or right.', 'Keep the path and the camera view clear.'], yes='Tag in position', pic='dock'),
    'tag_goal': dict(title='AprilTag 16 at the goal', do=['Attach AprilTag 16 at the goal, at camera height.', 'When you make the map, stop straight in front of the tag, 1 m from the camera to the tag.'], yes='Tag in position', pic='map'),
    'tag_unknown': dict(title='Position of AprilTag 0 unknown', do=[], yes='Measure now', no='Skip', pic='dock'),
    'tag_far': dict(title='Distance from the camera to AprilTag 16', do=['Hold the tag straight in front of the camera.', 'Measure from the lens to the tag.'], unit='m', pic='tag'),
    'tag_still': dict(title='Hold the tag still, 5 seconds', do=['Hold it at the measured distance until the result appears.'], yes='Start measurement', pic='usb'),

    'hand_drive': dict(title='Manual driving', do=['Hold a direction button to drive. Release it to stop.'], end='Finish', pic='drive'),
    'stop_far': dict(title='Stopping distance', do=['Measure from the point where you released the button to the same point on the robot.', 'Leave empty if not measured.'], unit='cm', pic='far_front'),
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
    'Badge': dict(title='Collection at the goal', do=['Measure from the mark to the same point on the robot.', 'Remove the item.'], mast=['Measure from the mark to the same point on the robot.', 'Show the card to the robot.'], note='goal_off', tap='Return', send='b', keys=[('b', 'Card shown')]),
    'Pick up': dict(title='Collection', do=['Open the lid, remove the item, close the lid.'], send='oc', keys=[('o', 'Lid is open'), ('c', 'Lid is closed')]),
    'Close the lid': dict(title='Close the lid', do=[], send='c', keys=[('c', 'Lid is closed')]),
    'Return': dict(title='Returning', do=['Keep everybody 1 m away from the start position.']),
    'Fault: .*needs help': dict(title='Sensor fault: {what}', do=['{safe}', 'Check the cable of this sensor.', '{on}'], tap='Continue', send='b', keys=[('b', 'Continue')]),
    'Fault: ': dict(title='Fault: {what}', do=['If the robot does not return, use "Manual driving".']),
    'Stop: ': dict(title='Waiting: {what}', do=[]),
    'Way blocked': dict(title='Path blocked, waiting 10 s', do=[]),
    'Blocked: wait 60 s': dict(title='Path blocked, waiting 60 s', do=[]),
    'Try again': dict(title='Trying again', do=[]),
    'Cannot reach the dock: trying again': dict(title='No path to the start position', do=['Clear the start position.', 'If it is clear, press STOP and use "Manual driving".']),
    'Delivered': dict(title='Delivery complete', do=[]), 'Not delivered': dict(title='Returned without delivery', do=[]), 'Stopped by hand': dict(title='Stopped', do=[])}

MENU = dict(title='ExcelBot 2026C', about=['A student-built robot that brings medicine to hospital nurses.',        # the box under the title. Move a word out of the last line when the real robot has shown it
    ('Why', 'The tray rises to 1 m, so the nurse does not bend.'), ('Driving', 'By itself, with a laser scanner and a map it made.'), ('Wheels', 'Move it sideways without turning.'),
    ('Safety', 'It goes around obstacles, and brakes if its computer fails.'), ('Still testing', 'Tray lift, card lock, AprilTags, giving way to people.')], tests='Robot tests', map='Make map', stops='Locations', demo='Demo')       # the first page
STAGES = ['Start', 'Goal', 'Back at start']       # the three stops of the line on the demo page
DEMO = [        # the demo page: step of the robot, stage (None = stays), what the audience reads, at most four words. The first that fits counts
    ('Load', 0, 'Waiting for item'), ('Lower tray', None, 'Lowering tray'), ('Drive to ward', 1, 'Driving to {stop}'), ('Approach', None, 'Approaching'),
    ('Raise tray', 2, 'Location reached'), ('Badge', 2, 'Waiting for collection'), ('Pick up', 2, 'Waiting for collection'), ('Close the lid', None, 'Close the lid'),
    ('Return', 3, 'Returning to start'), ('Fault: lift', None, 'Lift fault'), ('Fault', None, 'Needs help'), ('Stop: ', None, 'Waiting for sensor'), ('Way blocked', None, 'Path blocked, waiting'), ('Blocked', None, 'Path blocked'),
    ('Try again', None, 'Trying again'), ('Cannot reach', None, 'Return path blocked'), ('Delivered', 4, 'Delivery complete'), ('Not delivered', 4, 'Returned with item'), ('Stopped', None, 'Stopped')]
SIGN = {0: 'Loading', 1: 'To goal', 2: 'At goal', 3: 'Returning', 4: 'Delivered', 'person': 'Giving way', 'wait': 'Waiting', 'home': 'Returned', 'bad': 'Stopped'}       # the phone on the robot, at most two words
STOPPED = 'Motor power is still on. Keep hands clear of the wheels and the tray. Drive it back with "Manual driving" in "Robot tests".'
STATS = {       # the drop-down at the end of the demo
    'done': 'Delivered and returned', 'total': 'Total time', 'way': 'Time to the location', 'speed': 'Top speed', 'near': 'Closest obstacle to the robot centre',
    'goal': 'Distance from the exact location, by its own map', 'home': 'Distance from the exact start, by its own map', 'tag': 'AprilTag seen at the location', 'tag0': 'AprilTag used at the start position',
    'pauses': 'Pauses by the operator', 'gave': 'Times it gave way', 'load': 'Pi processor load', 'max': 'at most '}
GIVES_WAY = {'wait': 'Waiting', 'slow': 'Slowing down', 'move left': 'Moving left', 'move right': 'Moving right', 'make way': 'Reversing'}       # what decide.py does, below PERSON
PERSON = 'Giving way'       # instead, while decide.py makes way

# What the robot says on the page /face. One is taken by chance, never the same twice in a row. After a change here: make_voice.py records it again.
# Rules: short, no idioms, no promise that the robot could break. Safety lines keep the same key words, only the order changes. Sides are those of the person who walks towards the robot.
VOICE = {
    'load': ['Hello! I am ready. Please load the item.', 'Hi! Please place the item in my tray.', 'Ready for the next delivery. Please load the item.', 'I am ready. Please load the item, thank you.'],
    'tray': ['My tray is moving. Please keep your hands away.', 'Please keep your hands away. My tray is moving.', 'Careful, my tray is moving. Please keep your hands away.'],
    'go': ['Thank you. I am on my way.', 'All set. I am starting now.', 'Thank you. I am starting the delivery.', 'The delivery is starting. Thank you.'],
    'collect': ['Hello! Your delivery is here. Please take it.', 'Hi! I have a delivery for you. Please take it.', 'Your item has arrived. Please take it.', 'Hello! Here is your item. Please take it.', 'A delivery for you! Please take the item.'],
    'card': ['Hello! Please hold your card to the reader.', 'Your delivery is here. Please hold your card to the reader.', 'To open the lid, please hold your card to the reader.'],
    'return': ['Thank you. I am going back now.', 'I am going back now. Goodbye!', 'I am on my way back. Thank you!', 'Goodbye! I am going back now.'],
    'done': ['I am back. Delivery complete!', 'Delivery complete. Thank you!', 'I am back, and the delivery is done.', 'The delivery is complete. I am back.'],
    'notdone': ['I am back. The item was not collected.', 'The item was not collected. Please take it back.', 'Nobody took the item. Please take it back.'],
    'wait': ['Please go first. I am waiting.', 'Please walk past. I am waiting here.', 'I am waiting for you. Please go first.', 'You can go first. I am waiting.', 'Please go first. Take your time.'],
    'aside': ['Excuse me. I am moving aside for you.', 'I am making some space for you.', 'Hello! I am moving to the side.', 'Excuse me. I am making some space.'],
    'keepright': ['Keep walking on your right. I will go on your left. Thank you.', 'Please keep to your right. I will pass on your left.', 'On your right, please. I will go on your left. Thank you.'],
    'keepleft': ['Keep walking on your left. I will go on your right. Thank you.', 'Please keep to your left. I will pass on your right.', 'On your left, please. I will go on your right. Thank you.'],
    'back': ['I am moving backwards. Please keep your distance.', 'Please keep your distance. I am moving backwards.', 'Careful, I am moving backwards. Please keep your distance.'],
    'thanks': ['Thank you!', 'Thank you very much!', 'Thanks for your help!', 'That was kind. Thank you!'],
    'blocked': ['My path is blocked. Could you please make some space?', 'Excuse me, I cannot pass. Please make some space.', 'Something is in my way. Please move it aside. Thank you.', 'My path is blocked. Please make some space. Thank you.'],
    'fault': ['I need help. Please call the staff.', 'Something is wrong. Please call the staff.', 'I have a problem. Please call the staff.'],
    'stopped': ['I have stopped. Please keep your distance.', 'I have stopped. Please do not touch me.', 'Please keep your distance. I have stopped.']}

HINTS = {       # shown for a few seconds
    'further': 'Turn the yellow wheel one full turn without a pause.',
    'back': 'Reverse limit reached. Drive forward or turn.',
    'blocked': 'Obstacle too close. Drive in another direction.',
    'carried': 'Robot was lifted or turned by hand. Stop and repeat "Make map".'}

DONE = {'PASS': 'Passed', 'LOOK': 'Passed with remarks', 'FAIL': 'Not passed', 'STOPPED': 'Stopped'}

AGAIN = ['If the robot is not at the start position, drive it there with "Manual driving".', 'Repeat the test.']
FAILED = {      # after "Not passed": what to do, per test
    'load': ['Place the robot exactly at the start position. Then load the map again.', 'If furniture was moved, repeat "Make map".'],
    'start': ['Repeat the test.', 'If it fails again, check the USB cable of the wheel ESP32.'],
    'order': ['Repeat the test. Turn only the yellow wheel, forward.', 'If it fails again, two motor cables are swapped.'],
    'directions': ['Turn off the motor power.', 'Check the motor and sensor cable of the wheel that differed.', 'Repeat the test.'],
    'link': ['Do NOT drive on the floor.', 'Check the software of the wheel ESP32, then repeat the test.'],
    'kill': ['Do NOT drive on the floor.', 'Repeat "Connection loss", then this test.'],
    'moves': ['Seen from above, the rollers must form an X.', 'Repeat the test.'],
    'lidar': ['Hold the box still. Keep everybody else 1 m away. Repeat the test.', 'Scan rate too low: check the lidar USB cable.', 'Wrong side again: the lidar is mounted facing the wrong way. Do NOT drive.'],
    'map': ['Repeat the test. Drive more slowly past the walls. Do not lift the robot.'],
    'lift': ['Check that the tray presses the top and bottom limit switches.'],
    'empty': AGAIN, 'box': ['Leave 1 m free beside the box.'] + AGAIN,
    'people': AGAIN + ['Keep everybody 1 m away while the robot returns.'], 'nobadge': AGAIN, 'blocked': AGAIN + ['Block the path completely after the robot has started, not before.']}

REPEAT = 'Repeat the test.'
PROBLEMS = [    # a part of the message of the program: what it means, what to do. The first that fits counts
    ('no wheel speeds any more', 'No wheel speed data', ['Turn the switch off.', 'Check the USB cable of the wheel ESP32.', REPEAT]),
    ('look at the lift', 'Lift problem', ['Turn the switch off.', 'Check the tray and the lift cables.', REPEAT]),
    ('map did not pass', 'Map not passed', ['Repeat "Make map".']),
    ('swapped', 'USB cables swapped', ['Swap the lidar cable and the lift cable at the Pi.', 'Do not move the cable of the wheel ESP32.']),
    ('Nothing arrives from:.*scan', 'No lidar data', ['Check that the lidar spins. If not, check its USB cable.', REPEAT]),
    ('Nothing arrives from', 'No data from the robot software', [REPEAT, 'If it fails again, check the USB cable of the wheel ESP32.']),
    ('No readable data|port of the ESP32', 'No data from the wheel ESP32', ['Check its USB cable at the Pi and at the ESP32.', REPEAT]),
    ('wheel does not turn', 'Wheel does not turn correctly', ['Check the motor power and the battery.', 'Turn off the motor power. Then turn the wheel by hand: it must move freely.']),
    ('wheel races', 'Wheel too fast', ['Turn off the motor power.', 'Check the sensor cable of this wheel. Then repeat "Wheel identification".']),
    ('No saved map', 'No saved map', ['Run "Make map" first.']),
    ('No map in this ROS', 'No map available', ['Run "Make map" first.']),
    ('not on its dock', 'Robot not at the start position', ['Return the robot with "Manual driving".', 'If the robot was lifted, repeat "Make map".']),
    ('No way home', 'No path back to the start position', ['Move the start position. Required: 42 cm from the robot centre to the wall.', 'Repeat "Make map".']),
    ('Not on the floor yet', 'Safety tests first', ['Complete "Wheel identification", "Wheel directions" and "Connection loss" first.']),
    ('Button stays PRESSED', 'Drive command still active', ['Keep the motor power off.', REPEAT]),
    ('come to rest', 'Wheel still moving', ['Check that the motor power is off.', 'Release the wheels and repeat the test.']),
    ('where the robot is', 'Position on the map lost', ['Repeat "Make map". Do not lift the robot.']),
    ('no map after', 'The map did not start', ['Check that the lidar spins. If not, check its USB cable.', REPEAT]),
    ('panel.py|deliver.py', 'Delivery software did not start', [REPEAT, 'If it fails again, switch the Pi off and on. Then repeat "Make map".']),
    ('No webcam', 'Webcam not found', ['Check its USB cable at the Pi.', REPEAT]),
    ('still runs|from another window', 'Robot software already running', ['Close the other window, or switch the Pi off and on.']),
    ('Stopped, nothing moved|Nothing changed', 'Test cancelled', []),
    ('Ctrl', 'Test stopped by the operator', [])]
