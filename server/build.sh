#!/usr/bin/env bash
# Build a custom ERPNext image that includes the India Compliance app.
# Run on the VPS from inside a clone of https://github.com/frappe/frappe_docker
# with this directory's apps.json copied alongside.
# NOTE: current frappe_docker layered Containerfile takes apps.json as a BuildKit
# secret (id=apps_json), not the old APPS_JSON_BASE64 build-arg.
set -euo pipefail

DOCKER_BUILDKIT=1 docker build \
  --build-arg FRAPPE_PATH=https://github.com/frappe/frappe \
  --build-arg FRAPPE_BRANCH=version-16 \
  --build-arg CACHE_BUST="$(date +%s)" \
  --secret id=apps_json,src=apps.json \
  --tag erpnext-india:v16 \
  --file images/layered/Containerfile .

echo "Built erpnext-india:v16"
