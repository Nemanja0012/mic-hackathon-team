#!/usr/bin/env bash
# Copy the web app code (the committed state of this repository) to the team server and restart it.
# Run it on your own computer, from anywhere inside a clone of the repository:
#
#   infra/sem-server/deploy-app.sh root@<server-ip>
#
# First time: the server needs `WEBAPP=1 bash setup.sh` once (see README.md, "Web app"). After that, run this
# script whenever the app changes. It uses `git archive`, so it sends what is committed, not unsaved edits.
# The repository is private, so the server never needs access to GitHub.
set -euo pipefail

target=${1:?usage: deploy-app.sh root@<server-ip>}
APP_DIR=/opt/mh3/app
cd "$(git rev-parse --show-toplevel)"

if ! git diff --quiet HEAD; then
  echo "Note: you have uncommitted changes. They are not sent (git archive sends the last commit)."
fi
echo "Sending commit $(git rev-parse --short HEAD) to $target"
git archive HEAD | ssh "$target" "mkdir -p $APP_DIR && tar -x -C $APP_DIR && chown -R mh3:mh3 $APP_DIR"

ssh "$target" bash -s <<REMOTE
set -euo pipefail
if ! systemctl cat mh3-webapp >/dev/null 2>&1; then
  echo "Code copied. The service mh3-webapp does not exist yet: run  TWINS=2 WEBAPP=1 bash setup.sh  on the server."
  exit 0
fi
sudo -u mh3 -H bash -c "/opt/mh3/app-venv/bin/pip install -q -r $APP_DIR/server/requirements.txt \
  && cd $APP_DIR/client && npm ci --no-audit --no-fund --silent && npm run build --silent"
systemctl restart mh3-webapp
sleep 2
curl -fsS http://127.0.0.1:8600/api/health && echo " (web app is up)"
REMOTE
