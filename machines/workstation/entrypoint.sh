#!/bin/sh
# Copy the setting's seed home into the (tmpfs) home folder, then idle.
# The agent, or a person, works in here with `docker compose exec workstation bash`.
set -eu
# The seed mirrors real paths: /seed/home/<user>/... lands in /home/<user>/...
SEED_HOME="/seed/home/$(whoami)"
if [ -d "$SEED_HOME" ]; then
  cp -a "$SEED_HOME"/. "$HOME"/
  chmod -R u+rwX "$HOME"
  chmod 0700 "$HOME"
fi
touch /tmp/.ready   # healthcheck: the seed is in place
echo "workstation ready: $(whoami) at $HOME"
exec sleep infinity
