#!/bin/bash
cd "$(dirname "$0")"
python3 -c "
import os, sys
sys.path.insert(0, '$(pwd)')
import listener
listener.main()
"