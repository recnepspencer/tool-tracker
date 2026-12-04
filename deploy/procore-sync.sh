#!/usr/bin/env bash
# Runs every 30 minutes from nelson-procore-sync.timer. Without Procore credentials it does nothing.
set -euo pipefail
cd /srv/nelson
compose=(docker compose --env-file shared/app.env --env-file shared/release.env -f current/deploy/compose.yaml)
"${compose[@]}" exec -T api python manage.py sync_procore_projects
