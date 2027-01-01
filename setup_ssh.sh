#!/usr/bin/env bash
# For the PC or VM you log in FROM (not for the Pi): makes "ssh pi" work in every Wi-Fi.
#     bash setup_ssh.sh
# Once per computer. Running it again is safe, it only does what is missing.
# The Pi needs Tailscale too, signed in to the same account: setup_pi.sh installs it there.
# The login name is asked, not written here: this repo is public.
set -Eeuo pipefail
PI=${PI:-pi}; CONFIG=$HOME/.ssh/config         # PI = the name of the Pi in Tailscale
say() { printf '\n==> %s\n' "$*"; }

say "1. Tailscale: finds the Pi by its name, in every Wi-Fi"
command -v tailscale > /dev/null || curl -fsSL https://tailscale.com/install.sh | sh
tailscale status > /dev/null 2>&1 || { echo "Open the link below and sign in with the same account as the Pi."; sudo tailscale up; }
echo "signed in"

say "2. The short name: ssh $PI"
mkdir -p "$HOME/.ssh"; chmod 700 "$HOME/.ssh"
if grep -qsxE "Host +$PI" "$CONFIG"; then echo "already there, not changed: $CONFIG"
else
  read -rp "Login name on the Pi: " NAME
  [[ $NAME =~ ^[a-z_][a-z0-9_-]*$ ]] || { echo "[STOP] '$NAME' is not a login name. Nothing was saved."; exit 1; }
  printf '\nHost %s\n  User %s\n' "$PI" "$NAME" >> "$CONFIG"; chmod 600 "$CONFIG"; echo "saved in $CONFIG"
fi

say "3. Log in without a password (optional)"
if ssh -o BatchMode=yes -o ConnectTimeout=8 "$PI" true 2> /dev/null; then echo "works already"
else
  read -rp "Only on your OWN computer, never on a shared one. Do it? [y/N] " YES
  if [[ $YES == [yY]* ]]; then
    [[ -f $HOME/.ssh/id_ed25519 ]] || ssh-keygen -q -t ed25519 -N '' -f "$HOME/.ssh/id_ed25519"
    echo "Type yes if it asks about the Pi, then the password of the Pi, one last time."
    ssh-copy-id -i "$HOME/.ssh/id_ed25519.pub" "$PI"
  fi
fi
say "Ready. Log in with: ssh $PI"
