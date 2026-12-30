#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p ~/.config/systemd/user
for task in web tunnel; do
cat > "$HOME/.config/systemd/user/fundpilot-$task.service" <<EOF
[Unit]
Description=FundPilot $task
[Service]
WorkingDirectory=$PWD
ExecStart=/bin/bash $PWD/ops/$task.sh
Restart=always
RestartSec=12
UMask=0077
NoNewPrivileges=true
[Install]
WantedBy=default.target
EOF
done
systemctl --user daemon-reload
systemctl --user enable --now fundpilot-web fundpilot-tunnel
