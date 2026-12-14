#!/bin/sh
# Hosts such as Render mount the data disk owned by root. Start as root only long enough to give /data to the
# unprivileged user, then drop to it. Started as a non-root user (docker-compose, `docker run --user`), it just runs.
set -e
if [ "$(id -u)" = "0" ]; then
  chown -R sparse:sparse /data 2>/dev/null || true
  export HOME=/home/sparse
  exec setpriv --reuid=sparse --regid=sparse --clear-groups sparse "$@"
fi
exec sparse "$@"
