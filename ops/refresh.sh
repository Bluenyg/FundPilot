#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
umask 077
exec 9>data/refresh.lock
flock -n 9 || exit 0
.venv/bin/python -m ops.feeds "$@"
failed=0
HF_HUB_OFFLINE=1 timeout 3m .ml/bin/python -m research.news_tone || failed=1
if [ "${1:-}" != "--news" ]; then
  # Record risk controls even when a model process fails.
  timeout 15m .ml/bin/python -m research.live_models || failed=1
  OPENBLAS_NUM_THREADS=1 .venv/bin/python -m research.sector_model || failed=1
  OPENBLAS_NUM_THREADS=1 timeout 3m .ml/bin/python -m research.recovery || failed=1
  .venv/bin/python -m research.forward || failed=1
  .venv/bin/python -m backend.portfolio
fi
exit "$failed"
