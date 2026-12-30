#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
dir="$HOME/.config/systemd/user"
mkdir -p "$dir"
cat > "$dir/fundpilot-daily.service" <<EOF
[Unit]
Description=FundPilot market snapshots and forward cohorts
[Service]
Type=oneshot
WorkingDirectory=$PWD
ExecStart=$PWD/.venv/bin/python -m ops.daily
UMask=0077
NoNewPrivileges=true
EOF
cat > "$dir/fundpilot-daily.timer" <<EOF
[Unit]
Description=FundPilot daily research
[Timer]
OnCalendar=*-*-* 07:15:00 Asia/Shanghai
Persistent=true
[Install]
WantedBy=timers.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now fundpilot-daily.timer
