# standin.py LINK DELAY : a pretend ESP32, silent for DELAY s after the start, then 10 lines a second with all wheels at 2.00 rad/s
import fcntl, os, pty, sys, termios, time, tty
m, s = pty.openpty(); tty.setraw(s); os.set_blocking(m, False)
if os.path.islink(sys.argv[1]): os.unlink(sys.argv[1])
os.symlink(os.ttyname(s), sys.argv[1]); t0 = time.time(); line = ('<' + '\t'.join(['2.00'] * 4 + ['0', '0', '0', '1'] + ['0'] * 6) + '>\r\n').encode()
while True:
    fcntl.ioctl(s, termios.TIOCNXCL)  # a real port loses this lock when it is closed
    try:
        while os.read(m, 4096): pass
    except OSError: pass
    if time.time() - t0 > float(sys.argv[2]):
        try: os.write(m, line)
        except OSError: pass
    time.sleep(.1)
