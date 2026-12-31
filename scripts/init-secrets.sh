#!/usr/bin/env bash
set -euo pipefail

SECRET_DIR="secrets"
SECRET_FILE="${SECRET_DIR}/db_password.txt"

mkdir -p "${SECRET_DIR}"

if [[ -s "${SECRET_FILE}" ]]; then
  echo "Secret file already exists at ${SECRET_FILE}; keeping existing value."
  exit 0
fi

if command -v openssl >/dev/null 2>&1; then
  openssl rand -hex 24 >"${SECRET_FILE}"
else
  head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' >"${SECRET_FILE}"
  echo >>"${SECRET_FILE}"
fi

chmod 0600 "${SECRET_FILE}"
echo "Generated local secret at ${SECRET_FILE} (ignored by Git)."
