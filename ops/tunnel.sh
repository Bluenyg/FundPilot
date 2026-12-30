#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
exec ssh -C -tt -i .private/tunl -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=.private/known_hosts -o ExitOnForwardFailure=yes -o ConnectTimeout=15 -o ServerAliveInterval=25 -o ServerAliveCountMax=3 -R 80:127.0.0.1:18670 stable@proxy.tunnl.gg
