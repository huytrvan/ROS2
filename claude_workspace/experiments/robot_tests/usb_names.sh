#!/usr/bin/env bash
# Gives the lidar and the lift ESP32 a fixed name on the Pi: /dev/rplidar and /dev/esp_lift. You only plug in and out.   bash usb_names.sh
# The name belongs to the USB SOCKET, because all three devices have the same chip. So mark the sockets with tape.
set -eo pipefail
RULES=${RULES:-/etc/udev/rules.d/99-serial-aliases.rules}; DEV=${DEV:-/dev}; SUDO=${SUDO-sudo}
ports() { find "$DEV" -maxdepth 1 \( -name 'ttyUSB*' -o -name 'ttyACM*' \) | sort; }
for pair in "rplidar:the LIDAR" "esp_lift:the LIFT ESP32"; do
  name=${pair%%:*}; what=${pair#*:}
  read -rp $'\n'"?? Name $what now? [y/n]: " a; [[ $a == [yY]* ]] || continue
  read -rp ">> UNPLUG $what. The others may stay. Then press Enter. "; sleep 1; before=$(ports)
  read -rp ">> PLUG IN $what, in the socket where it will stay. Then press Enter. "; sleep 2
  new=$(comm -13 <(echo "$before") <(ports) | sed '/^$/d')
  [[ $(wc -w <<< "$new") == 1 ]] || { echo "!! I see ${new:-no new device}, wanted exactly one. Nothing changed. Start again."; exit 1; }
  socket=$(udevadm info -a "$new" | sed -n 's/.*KERNELS=="\([0-9]*-[0-9.]*\)".*/\1/p' | sed -n 1p)      # sed reads to the end. head would stop early, and then pipefail ends this script
  [[ $socket ]] || { echo "!! No socket number found for $new. Nothing changed."; exit 1; }
  if other=$(grep -F "KERNELS==\"$socket\"" "$RULES" 2>/dev/null | grep -v "\"$name\""); then echo "!! This socket already belongs to: $other"; echo "   Use another socket and start again. Nothing changed."; exit 1; fi
  rest=$(grep -v "\"$name\"" "$RULES" 2>/dev/null || true)          # every other line stays
  printf '%s\n' "$rest" "SUBSYSTEM==\"tty\", KERNELS==\"$socket\", SYMLINK+=\"$name\"" | sed '/^$/d' | $SUDO tee "$RULES" > /dev/null
  $SUDO udevadm control --reload-rules; $SUDO udevadm trigger --subsystem-match=tty; $SUDO udevadm settle
  echo "   $what = socket $socket = /dev/$name. Put tape with \"$name\" on this socket."
done
echo; echo "The names now:"
for n in esp32 rplidar esp_lift; do [[ -e $DEV/$n ]] && echo "  ok   /dev/$n -> $(readlink "$DEV/$n")" || echo "  --   /dev/$n is not there"; done
