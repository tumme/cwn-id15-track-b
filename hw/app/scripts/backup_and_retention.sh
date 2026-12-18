#!/usr/bin/env bash
# Production PostgreSQL backup + PDPA retention cleanup (default: 90 days)
set -euo pipefail
DB_CONTAINER="${DB_CONTAINER:-cwn-db}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
RETENTION_DAYS="${RETENTION_DAYS:-90}"
mkdir -p "$BACKUP_DIR"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$BACKUP_DIR/hw_${STAMP}.sql.gz"
echo "[backup] Dumping PostgreSQL from $DB_CONTAINER -> $OUT"
docker exec "$DB_CONTAINER" pg_dump -U postgres hw | gzip > "$OUT"

echo "[retention] Pruning items older than ${RETENTION_DAYS} days (PDPA)..."
docker exec "$DB_CONTAINER" psql -U postgres -d hw -c   "DELETE FROM items WHERE created_at < NOW() - INTERVAL '${RETENTION_DAYS} days';"

echo "[backup] Keeping latest 14 backups..."
ls -1t "$BACKUP_DIR"/hw_*.sql.gz 2>/dev/null | tail -n +15 | xargs -r rm -f
echo "[OK] Backup & PDPA retention completed: $OUT"
