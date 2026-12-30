#!/bin/bash
set -eu
umask 077
cd "$(dirname "$0")/.."
export FP_REV=$(git rev-parse --short HEAD)
exec .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 18670 --no-access-log --no-proxy-headers --limit-concurrency 32
