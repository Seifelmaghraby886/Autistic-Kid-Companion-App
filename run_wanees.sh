#!/usr/bin/env bash
# Launch Wanees on Linux / Raspberry Pi (counterpart of run_wanees.bat).
# Restarts the app if it exits abnormally, so a crash never leaves the robot
# showing a desktop. A normal exit (parent chose "Exit Wanees") ends the loop.
cd "$(dirname "$0")"
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python
tries=0
while true; do
    "$PY" main.py
    code=$?
    [ "$code" -eq 0 ] && exit 0
    tries=$((tries + 1))
    [ "$tries" -ge 5 ] && { echo "Wanees failed 5 times — giving up."; exit "$code"; }
    echo "Wanees exited with code $code — restarting in 3 s ($tries/5)"
    sleep 3
done
