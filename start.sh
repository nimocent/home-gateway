#!/bin/sh
set -e
cd /app
python3 gen.py
mihomo -t -f config.yaml
mihomo -f config.yaml &
exec python3 server.py
