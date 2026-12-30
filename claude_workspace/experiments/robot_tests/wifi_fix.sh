#!/bin/bash
# Keeps the Wi-Fi of the Pi alive (F101). Once:  bash wifi_fix.sh        Try it: bash wifi_fix.sh test        Take it away: bash wifi_fix.sh off
# On 30 Dec the laptop's hotspot dropped the Pi twice, and the Pi went on believing that it was connected.
#   1. The Wi-Fi chip no longer sleeps (power_save off).
#   2. Every 3 s: does the other side still answer? Four times no: connect again. The robot goes on driving, ROS here does not use the Wi-Fi.
I=${I:-wlan0}; KEEP=/usr/local/sbin/wifi_keep

keep() {      # runs as root in the background, `wifi_keep.service`
  local bad=0 gw
  # Forget after 5 s, not after 30 s, that the other side has answered
  [[ $EUID != 0 ]] || sysctl -qw "net.ipv4.neigh.$I.base_reachable_time_ms=5000" "net.ipv4.neigh.$I.delay_first_probe_time=1"
  while sleep 3; do
    [[ $EUID != 0 ]] || iw dev "$I" get power_save | grep -q off || iw dev "$I" set power_save off
    iw dev "$I" link | grep -q ^Connected || { bad=0; continue; }      # it knows that it is alone, and searches by itself
    gw=${GW:-$(ip -4 route show default dev "$I" | awk '{print $3; exit}')}; [[ -n $gw ]] || continue
    if ping -c 1 -W 1 -I "$I" "$gw" > /dev/null; then bad=0; continue; fi
    # Windows does not answer a ping, but it must answer "who has this address?"
    case $(ip neigh show "$gw" dev "$I") in *REACHABLE*|*STALE*|*DELAY*|*PROBE*) bad=0 ;; *) bad=$((bad + 1)); echo "no answer from the hotspot, $bad of 4" ;; esac
    if ((bad == 4)); then
      bad=0; echo "connecting again"; [[ -z $ONCE ]] || GW=
      if [[ -n $DRY ]]; then echo "(only a try, nothing done)"; return; fi
      systemctl restart "netplan-wpa-$I"; sleep 20      # 7 s on 29 Dec, more when the hotspot still knows the old connection
      iw dev "$I" link | grep -q ^Connected && echo "connected again" || echo "not connected yet"
      [[ -z $ONCE ]] || return
    fi
  done
}

case ${1:-on} in
  keep) keep ;;
  test) sudo systemctl stop wifi_keep; echo "Pretends that the hotspot is silent. In about 15 s the Wi-Fi goes away and must come back:"
        sudo env GW="$(ip -4 route show default dev "$I" | awk '{print $3; exit}' | sed 's/[0-9]*$/77/')" ONCE=1 "$KEEP" keep; sudo systemctl start wifi_keep ;;
  off)  sudo systemctl disable --now wifi_keep; sudo iw dev "$I" set power_save on; echo "off" ;;
  on)   sudo install -m 755 "$0" "$KEEP"
        printf '[Unit]\nDescription=Keep the Wi-Fi alive (F101)\nAfter=network.target\n[Service]\nExecStart=%s keep\nRestart=always\nRestartSec=5\n[Install]\nWantedBy=multi-user.target\n' "$KEEP" | sudo tee /etc/systemd/system/wifi_keep.service > /dev/null
        sudo systemctl daemon-reload; sudo systemctl enable wifi_keep 2> /dev/null; sudo systemctl restart wifi_keep; sleep 5
        iw dev "$I" get power_save; echo "wifi_keep: $(systemctl is-active wifi_keep)" ;;
esac
