#!/bin/bash
PIDFILE="/tmp/listener.pid"
LOCKFILE="/tmp/listener.lock"

# Already running?
if [ -f "$PIDFILE" ]; then
    OLD_PID=$(cat "$PIDFILE")
    if kill -0 "$OLD_PID" 2>/dev/null; then
        echo "Already running as PID $OLD_PID"
        exit 0
    fi
    rm -f "$PIDFILE"
fi

# Clean up on exit
trap "rm -f $PIDFILE $LOCKFILE; exit" EXIT INT TERM

echo $$ > "$PIDFILE"
cd "$(dirname "$0")"
python3 -c "
import os, sys
sys.path.insert(0, '$(pwd)')
import listener
listener.main()
"