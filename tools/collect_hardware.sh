#!/usr/bin/env bash
# Prints this machine's facts for docs/HARDWARE_INVENTORY.md (T-001). macOS or Linux.
run() { echo "--- $*"; "$@" 2>&1 || echo "not available"; }
if [ "$(uname)" = "Darwin" ]; then
  run system_profiler SPHardwareDataType SPDisplaysDataType
  run sw_vers
else
  run lscpu
  run free -h
  run lsblk -d -o NAME,SIZE,ROTA,MODEL
  run cat /etc/os-release
  run nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
fi
run df -h
run docker version
run ollama --version
run ollama list
run python3 --version
run node --version
