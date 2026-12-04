#!/usr/bin/env bash
cd "$(dirname "$0")"
pip install -q -r requirements.txt
while true; do python3 main.py; sleep 5; done
