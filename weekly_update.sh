#!/bin/bash

set -euo pipefail

PROJECT_DIR="/data/quant/projects/CFTC_data"
VENV_PYTHON="${PROJECT_DIR}/.venv/bin/python"
LOG_DIR="${PROJECT_DIR}/logs"
LOG_FILE="${LOG_DIR}/weekly_update.log"

mkdir -p "${LOG_DIR}"

echo "$(date '+%F %T') start cftc weekly update" >> "${LOG_FILE}"

if "${VENV_PYTHON}" "${PROJECT_DIR}/update_database.py" \
  --dataset all \
  --incremental-lookback-days 21 \
  >> "${LOG_FILE}" 2>&1; then
  echo "$(date '+%F %T') cftc weekly update done" >> "${LOG_FILE}"
else
  status=$?
  echo "$(date '+%F %T') cftc weekly update failed exit=${status}" >> "${LOG_FILE}"
  exit "${status}"
fi
