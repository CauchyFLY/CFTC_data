#!/bin/bash

set -euo pipefail

PROJECT_DIR="/data/quant/projects/CFTC_data"
VENV_PYTHON="${PROJECT_DIR}/.venv/bin/python"
LOG_DIR="${PROJECT_DIR}/logs"
LOG_FILE="${LOG_DIR}/backfill_from_2015.log"

mkdir -p "${LOG_DIR}"

START_YEAR=2015
END_YEAR="$(date +%Y)"

for YEAR in $(seq "${START_YEAR}" "${END_YEAR}"); do
  START_DATE="${YEAR}-01-01"
  END_DATE="${YEAR}-12-31"
  if [ "${YEAR}" = "${END_YEAR}" ]; then
    END_DATE="$(date +%F)"
  fi

  echo "$(date '+%F %T') backfill year=${YEAR} start=${START_DATE} end=${END_DATE}" >> "${LOG_FILE}"

  if "${VENV_PYTHON}" "${PROJECT_DIR}/update_database.py" \
    --dataset all \
    --start-date "${START_DATE}" \
    --end-date "${END_DATE}" \
    >> "${LOG_FILE}" 2>&1; then
    echo "$(date '+%F %T') backfill year=${YEAR} done" >> "${LOG_FILE}"
  else
    status=$?
    echo "$(date '+%F %T') backfill year=${YEAR} failed exit=${status}" >> "${LOG_FILE}"
    exit "${status}"
  fi
done
