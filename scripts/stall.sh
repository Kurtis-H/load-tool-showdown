#!/usr/bin/env bash
# Freeze the API process for STALL_SECONDS (default 3), STALL_AT seconds into a
# run (default 20): a garbage-collection pause, a VM migration, a noisy
# neighbour. The process accepts connections but answers nothing until it thaws.
#   API_PID=1234 scripts/stall.sh &
set -euo pipefail
sleep "${STALL_AT:-20}"
kill -STOP "${API_PID:?API_PID}"
sleep "${STALL_SECONDS:-3}"
kill -CONT "$API_PID"
echo "stalled the API for ${STALL_SECONDS:-3}s at ${STALL_AT:-20}s" >&2
