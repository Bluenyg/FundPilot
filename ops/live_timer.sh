#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
dir="$HOME/.config/systemd/user"
for job in quotes news; do
  schedule='*-*-* 07,09,12,14,18,21,23:35:00 Asia/Shanghai'
  flags=''
  if [ "$job" = news ]; then schedule='*-*-* *:05:00 Asia/Shanghai'; flags='--news'; fi
  cat >"$dir/fundpilot-$job.service" <<EOF
[Unit]
Description=FundPilot $job
[Service]
Type=oneshot
UMask=0077
WorkingDirectory=$PWD
ExecStart=/bin/bash $PWD/ops/refresh.sh $flags
Nice=10
MemoryMax=8G
TimeoutStartSec=1200
NoNewPrivileges=true
EOF
  cat >"$dir/fundpilot-$job.timer" <<EOF
[Unit]
Description=FundPilot $job watch
[Timer]
OnCalendar=$schedule
Persistent=true
[Install]
WantedBy=timers.target
EOF
done
systemctl --user daemon-reload
systemctl --user enable --now fundpilot-quotes.timer fundpilot-news.timer
