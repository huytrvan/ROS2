#!/usr/bin/env python3
"""sudo python3 replug_helper.py : for 15 min, reconnects the USB socket 2-1 by software each time /tmp/claude/go appears. Does nothing else. Ends when /tmp/claude/stop appears."""
import os, time
DEV, GO, STOP = '/sys/bus/usb/devices/2-1/authorized', '/tmp/claude/go', '/tmp/claude/stop'
for f in (GO, STOP):
    if os.path.lexists(f): os.unlink(f)
end, n = time.time() + 900, 0; print('waiting for Claude, leave this open', flush=True)
while time.time() < end and not os.path.lexists(STOP):
    if os.path.lexists(GO):
        for v in '01':
            open(DEV, 'w').write(v); time.sleep(1)
        n += 1; os.unlink(GO); print(time.strftime('%H:%M:%S'), 'reconnected', n, flush=True)
    time.sleep(.2)
print('finished,', n, 'reconnects')
