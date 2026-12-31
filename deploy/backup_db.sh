#!/usr/bin/env bash

set -euo pipefail

umask 077

BACKUP_DIR="/home/yichaohuang/backups/financial-app"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/financial_app_$TIMESTAMP.dump"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

echo "Starting PostgreSQL backup..."

# Remove incomplete backup if the script fails
trap 'rm -f "$BACKUP_FILE.tmp"' EXIT

pg_dump -h 127.0.0.1 \
    -U financial_app_user \
    -d financial_app \
    -w \
    -Fc \
    -f "$BACKUP_FILE.tmp"

# Verify the backup archive
pg_restore -l "$BACKUP_FILE.tmp" > /dev/null

mv "$BACKUP_FILE.tmp" "$BACKUP_FILE"

echo "Backup completed: $BACKUP_FILE"