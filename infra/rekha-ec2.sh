#!/usr/bin/env bash
set -euo pipefail

if [[ ${1:-} == --help ]]; then
  cat <<'EOF'
Usage: sudo bash rekha-ec2.sh

Start and verify the existing Rekha services on Ubuntu EC2, then enable
automatic deployment from origin/main. Run on the instance, or pass the
script to sudo bash -s over SSH.

Requires the existing /home/ubuntu/rekha checkout, web build, Python
environment, Neon .env.local, and rekha-web, rekha-api and rekha-worker units.

Check deployments with: sudo journalctl -u rekha-deploy.service -n 100 --no-pager
Retry a failed revision with: sudo /usr/local/sbin/rekha-deploy --retry
EOF
  exit 0
fi
if (( $# != 0 )); then
  echo "Usage: sudo bash rekha-ec2.sh [--help]" >&2
  exit 2
fi

if [[ $EUID != 0 ]]; then
  echo "Run this installer with sudo on the Rekha EC2 instance." >&2
  exit 1
fi

checkout=/home/ubuntu/rekha
state=/var/lib/rekha-deploy
services=(rekha-web.service rekha-api.service rekha-worker.service)
for required in "$checkout/.git" "$checkout/.env.local" \
  "$checkout/apps/web/.next/BUILD_ID" "$checkout/services/api/.venv/bin/python" \
  /usr/local/bin/node /usr/local/bin/npm /home/ubuntu/.local/bin/uv; do
  if [[ ! -e $required ]]; then
    echo "Existing deployment prerequisite missing: $required" >&2
    exit 1
  fi
done
for service in "${services[@]}"; do
  if [[ $(systemctl show -p LoadState --value "$service") != loaded ]]; then
    echo "Existing service unit missing: $service" >&2
    exit 1
  fi
done

install -d -m 755 "$state"
install -d -m 755 -o ubuntu -g ubuntu "$state/releases"
if [[ ! -e $state/current ]]; then
  ln -s "$checkout" "$state/current"
fi

cat >/usr/local/sbin/rekha-deploy <<'DEPLOY'
#!/usr/bin/env bash
set -euo pipefail

checkout=/home/ubuntu/rekha
state=/var/lib/rekha-deploy
environment_file="$checkout/.env.local"
services=(rekha-web.service rekha-api.service rekha-worker.service)
app_path=/usr/local/bin:/usr/bin:/bin:/home/ubuntu/.local/bin
ssh_command='ssh -o BatchMode=yes'
if [[ -f /home/ubuntu/.ssh/rekha_github ]]; then
  ssh_command+=' -i /home/ubuntu/.ssh/rekha_github -o IdentitiesOnly=yes'
fi

as_app() {
  runuser -u ubuntu -- env HOME=/home/ubuntu PATH="$app_path" \
    GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="$ssh_command" "$@"
}

if [[ ${1:-} == --preflight ]]; then
  as_app git -C "$checkout" ls-remote --exit-code origin refs/heads/main >/dev/null
  exit
fi

exec 9>"$state/deploy.lock"
flock -n 9 || exit 0
if [[ ${1:-} == --retry && -f $state/failed-revision ]]; then
  truncate -s 0 "$state/failed-revision"
fi
as_app git -C "$checkout" fetch --no-tags origin refs/heads/main
revision=$(as_app git -C "$checkout" rev-parse --verify 'FETCH_HEAD^{commit}')
previous=$(readlink -f "$state/current")
deployed=$(as_app git -C "$previous" rev-parse HEAD)
if [[ $revision == "$deployed" ]]; then
  exit
fi
if [[ -f $state/failed-revision && $(<"$state/failed-revision") == "$revision" ]]; then
  exit
fi
if ! as_app git -C "$checkout" merge-base --is-ancestor "$deployed" "$revision"; then
  echo "Refusing to deploy $revision because main does not descend from $deployed." >&2
  exit 1
fi

release="$state/releases/$revision"
cutover_started=false
migration_applied=false

switch_release() {
  ln -sfnT "$1" "$state/current.next"
  mv -Tf "$state/current.next" "$state/current"
}

recover() {
  local result=$?
  trap - EXIT
  if (( result == 0 )); then
    return
  fi
  if [[ $cutover_started == true ]]; then
    printf '%s\n' "$revision" >"$state/failed-revision"
    systemctl stop "${services[@]}" || true
    if switch_release "$previous" && systemctl start "${services[@]}"; then
      echo "Restored previous application release $deployed." >&2
    else
      echo "Restoring previous services failed. Inspect systemctl status." >&2
    fi
    if [[ $migration_applied == true ]]; then
      echo "Database migrations remain applied. Check compatibility before retrying." >&2
    fi
  fi
  exit "$result"
}

trap recover EXIT
echo "Building $revision while $deployed serves traffic."
if [[ -d $release ]]; then
  as_app git -C "$checkout" worktree remove --force "$release"
fi
as_app git -C "$checkout" worktree add --detach "$release" "$revision"
as_app npm --prefix "$release/apps/web" ci
as_app npm --prefix "$release/apps/web" run build
as_app uv sync --locked --python 3.12 --directory "$release/services/api"

cutover_started=true
systemctl stop "${services[@]}"
as_app uv run --no-sync --directory "$release/services/api" \
  --env-file "$environment_file" sh -c '
    export DATABASE_URL="${DATABASE_URL_UNPOOLED:?DATABASE_URL_UNPOOLED is required}"
    exec python -m p03.db
  '
migration_applied=true
# Only change the live symlink once dependencies and migrations have succeeded.
switch_release "$release"
systemctl start "${services[@]}"

curl -fsS --max-time 3 --retry 8 --retry-connrefused --retry-delay 2 \
  -o /dev/null http://127.0.0.1:8000/openapi.json
curl -fsS --max-time 3 --retry 8 --retry-connrefused --retry-delay 2 \
  -o /dev/null http://127.0.0.1:3000/
for service in "${services[@]}"; do
  systemctl is-active --quiet "$service"
done

trap - EXIT
echo "Deployed $revision."
for old_release in "$state"/releases/*; do
  [[ -d $old_release && $old_release != "$release" && $old_release != "$previous" ]] || continue
  as_app git -C "$checkout" worktree remove --force "$old_release" ||
    echo "Could not remove old build $old_release." >&2
done
DEPLOY
chmod 755 /usr/local/sbin/rekha-deploy
/usr/local/sbin/rekha-deploy --preflight

for service in "${services[@]}"; do
  install -d -m 755 "/etc/systemd/system/$service.d"
done

cat >/etc/systemd/system/rekha-api.service.d/90-deploy.conf <<'EOF'
[Service]
WorkingDirectory=/var/lib/rekha-deploy/current/services/api
ExecStart=
ExecStart=/var/lib/rekha-deploy/current/services/api/.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000
EOF
cat >/etc/systemd/system/rekha-worker.service.d/90-deploy.conf <<'EOF'
[Service]
WorkingDirectory=/var/lib/rekha-deploy/current/services/api
ExecStart=
ExecStart=/var/lib/rekha-deploy/current/services/api/.venv/bin/python -m p03.worker
EOF
cat >/etc/systemd/system/rekha-web.service.d/90-deploy.conf <<'EOF'
[Service]
WorkingDirectory=/var/lib/rekha-deploy/current/apps/web
ExecStart=
ExecStart=/usr/local/bin/node /var/lib/rekha-deploy/current/apps/web/node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3000
EOF
cat >/etc/systemd/system/rekha-deploy.service <<'EOF'
[Unit]
Description=Deploy Rekha from GitHub main
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/rekha-deploy
TimeoutStartSec=30min
EOF
cat >/etc/systemd/system/rekha-deploy.timer <<'EOF'
[Unit]
Description=Check for Rekha deployments

[Timer]
OnBootSec=2min
OnUnitInactiveSec=2min
AccuracySec=10s

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now "${services[@]}"
curl -fsS --max-time 3 --retry 8 --retry-connrefused --retry-delay 2 \
  -o /dev/null http://127.0.0.1:8000/openapi.json
curl -fsS --max-time 3 --retry 8 --retry-connrefused --retry-delay 2 \
  -o /dev/null http://127.0.0.1:3000/
for service in "${services[@]}"; do
  systemctl is-active --quiet "$service"
done
systemctl enable --now rekha-deploy.timer
systemctl list-timers --all rekha-deploy.timer
