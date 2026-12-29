#!/bin/sh
# Start as root only long enough to make the data directory writable by the requested uid/gid, then drop
# privileges. PUID/PGID is how a NAS or CasaOS install writes to a host bind mount owned by another user.
set -eu

PUID="${PUID:-1000}"
PGID="${PGID:-1000}"

if [ "$(id -u)" = "0" ]; then
    if [ "$(id -g goodfood)" != "$PGID" ]; then groupmod -o -g "$PGID" goodfood; fi
    if [ "$(id -u goodfood)" != "$PUID" ]; then usermod -o -u "$PUID" goodfood; fi
    mkdir -p "${GOODFOOD_DATA_DIR:-/data}"
    # Only the data directory changes hands: /app is world-readable and never written to.
    chown -R "$PUID:$PGID" "${GOODFOOD_DATA_DIR:-/data}"
    exec setpriv --reuid="$PUID" --regid="$PGID" --init-groups "$@"
fi

exec "$@"
