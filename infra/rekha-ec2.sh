#!/usr/bin/env bash
set -euo pipefail

checkout=/home/ubuntu/rekha
state=/var/lib/rekha-deploy
api_env="$checkout/.env.local"
web_env=/etc/rekha/production-web.env
smoke_env=/etc/rekha/production-smoke.env
node=/usr/local/bin/node
uv=/home/ubuntu/.local/bin/uv
services=(rekha-api.service rekha-worker.service rekha-web.service)
app_path=/usr/local/bin:/usr/bin:/bin:/home/ubuntu/.local/bin

die() { echo "$*" >&2; exit 1; }

as_app() {
  local ssh_command='ssh -o BatchMode=yes'
  if [[ -f /home/ubuntu/.ssh/rekha_production_ci ]]; then
    ssh_command+=' -i /home/ubuntu/.ssh/rekha_production_ci -o IdentitiesOnly=yes'
  fi
  runuser -u ubuntu -- env HOME=/home/ubuntu PATH="$app_path" \
    GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="$ssh_command" "$@"
}

usage() {
  cat <<'HELP'
Usage: rekha-ec2.sh --ssm-document
       sudo bash rekha-ec2.sh --install
       sudo rekha-deploy --check SHA
       sudo rekha-deploy --deploy SHA
       sudo rekha-deploy --rollback

Install the production deployer, build the current main revision without
cutover, deploy it, or restore the previous application release.
HELP
}

ssm_document() {
  cat <<'JSON'
{
  "schemaVersion": "2.2",
  "description": "Deploy the checked Rekha commit on the production instance",
  "parameters": {
    "Revision": {
      "type": "String",
      "allowedPattern": "^[a-f0-9]{40}$",
      "interpolationType": "ENV_VAR"
    }
  },
  "mainSteps": [{
    "action": "aws:runShellScript",
    "name": "deployRekha",
    "precondition": {"StringEquals": ["platformType", "Linux"]},
    "inputs": {
      "timeoutSeconds": "1800",
      "runCommand": [
        "exec /usr/local/sbin/rekha-deploy --deploy \"${SSM_Revision:?SSM agent did not provide Revision}\""
      ]
    }
  }]
}
JSON
}

install_deployer() {
  if systemctl is-active --quiet rekha-deploy.timer; then
    die "Stop the legacy polling timer before installing the gated deployer."
  fi
  require_runtime
  as_app git -C "$checkout" ls-remote --exit-code origin refs/heads/main >/dev/null
  install -d -m 755 "$state"
  install -d -m 755 -o ubuntu -g ubuntu "$state/releases"
  install -m 755 "$0" /usr/local/sbin/rekha-deploy
  echo "Installed Rekha deployer. Existing services continue serving."
}

require_runtime() {
  for path in "$checkout/.git" "$api_env" "$web_env" "$smoke_env" "$node" /usr/local/bin/npm "$uv"; do
    [[ -e $path ]] || die "Deployment prerequisite is missing: $path"
  done
  for file in "$web_env" "$smoke_env"; do
    [[ $(stat -c '%u:%a' "$file") == 0:600 ]] || die "$file must be owned by root with mode 600"
  done
  "$node" --env-file="$web_env" --env-file="$smoke_env" --input-type=module <<'JS'
const env = process.env;
for (const key of [
  "NEON_AUTH_BASE_URL", "NEON_AUTH_COOKIE_SECRET", "AIGNITE_NEON_USER_CREDENTIALS",
  "REKHA_PUBLIC_ORIGIN", "REKHA_SMOKE_EMAIL", "REKHA_SMOKE_PASSWORD",
]) {
  if (!env[key]) throw new Error(`Missing production setting ${key}`);
}
const canonicalOrigin = /^https:\/\/[a-zA-Z0-9.-]+$/;
if (env.NEON_AUTH_COOKIE_SECRET.length < 32 || env.AIGNITE_MODE !== "live"
  || !canonicalOrigin.test(env.REKHA_PUBLIC_ORIGIN)) {
  throw new Error("Invalid production web settings");
}
try {
  const grants = JSON.parse(env.AIGNITE_NEON_USER_CREDENTIALS);
  if (!grants || typeof grants !== "object" || Array.isArray(grants) || !Object.keys(grants).length) {
    throw new Error();
  }
} catch {
  throw new Error("No valid production source grant map");
}
JS
  for service in "${services[@]}"; do
    [[ $(systemctl show -p LoadState --value "$service") == loaded ]] ||
      die "Service is not loaded: $service"
  done
}

check_main() {
  as_app git -C "$checkout" fetch --no-tags origin refs/heads/main
  local target
  target=$(as_app git -C "$checkout" rev-parse --verify 'FETCH_HEAD^{commit}')
  [[ $target == "$revision" ]] || die "Requested revision is no longer GitHub main: $revision"
}

build_release() {
  if [[ -e $release ]] &&
    [[ $(as_app git -C "$release" rev-parse --show-toplevel) != "$release" ||
      $(as_app git -C "$release" rev-parse HEAD) != "$revision" ]]; then
    die "Release directory does not belong to the requested commit."
  fi
  if [[ ! -e $release ]]; then
    as_app git -C "$checkout" worktree add --detach "$release" "$revision"
  fi
  as_app npm --prefix "$release/apps/web" ci
  as_app npm --prefix "$release/apps/web" run build
  as_app "$uv" sync --locked --python 3.12 --directory "$release/services/api"
}

write_overrides() {
  local service directory command
  for service in "${services[@]}"; do
    directory=$state/current/services/api
    case "$service" in
      rekha-api.service)
        command="$directory/.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000" ;;
      rekha-worker.service)
        command="$directory/.venv/bin/python -m p03.worker" ;;
      rekha-web.service)
        directory=$state/current/apps/web
        command="$node $directory/node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3000" ;;
    esac
    local dropin="/etc/systemd/system/$service.d"
    install -d -m 755 "$dropin" || return
    {
      printf '[Service]\nWorkingDirectory=%s\nExecStart=\nExecStart=%s\n' "$directory" "$command"
      if [[ $service == rekha-web.service ]]; then
        printf 'EnvironmentFile=%s\n' "$web_env"
      fi
    } > "$dropin/99-rekha-production.conf" || return
  done
}

switch_release() {
  local target=$1 service
  if [[ $target == manual ]]; then
    for service in "${services[@]}"; do
      rm -f "/etc/systemd/system/$service.d/99-rekha-production.conf" || return
    done
    rm -f "$state/current" || return
  else
    ln -sfnT "$target" "$state/current.next" || return
    mv -Tf "$state/current.next" "$state/current" || return
    write_overrides || return
  fi
  systemctl daemon-reload
}

health() {
  curl -fsS --retry 8 --retry-connrefused --retry-delay 2 --max-time 10 \
    -o /dev/null http://127.0.0.1:8000/openapi.json || return
  curl -fsS --retry 8 --retry-connrefused --retry-delay 2 --max-time 10 \
    -o /dev/null http://127.0.0.1:3000/login || return
  local service
  for service in "${services[@]}"; do systemctl is-active --quiet "$service" || return; done
}

auth_smoke() {
  local origin host
  origin=$("$node" --env-file="$web_env" -p 'process.env.REKHA_PUBLIC_ORIGIN')
  host=${origin#https://}
  curl -fsS --max-time 15 --connect-to "$host:443:127.0.0.1:443" "$origin/login" -o /dev/null
  "$node" --env-file="$web_env" --env-file="$smoke_env" --input-type=module <<'JS'
const origin = process.env.REKHA_PUBLIC_ORIGIN;
const session = new Map();
const request = async (path, { body, signedIn = false } = {}) => {
  const headers = new Headers({ Origin: origin, Referer: `${origin}/login` });
  if (signedIn) {
    headers.set("Cookie", [...session].map(([name, value]) => `${name}=${value}`).join("; "));
  }
  if (body) headers.set("Content-Type", "application/json");
  return fetch(`http://127.0.0.1:3000${path}`, {
    method: body ? "POST" : "GET", headers, redirect: "manual",
    body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(25000),
  });
};
const endpoint = "/api/workspace/entities";
const anonymous = await request(endpoint);
if (anonymous.status !== 401) throw new Error(`Signed-out source access returned HTTP ${anonymous.status}`);
const login = await request("/api/auth/sign-in/email", { body: {
  email: process.env.REKHA_SMOKE_EMAIL, password: process.env.REKHA_SMOKE_PASSWORD,
} });
if (!login.ok) throw new Error(`Production smoke sign-in returned HTTP ${login.status}`);
for (const cookie of login.headers.getSetCookie()) {
  const entry = cookie.split(";", 1)[0];
  const separator = entry.indexOf("=");
  if (separator > 0) session.set(entry.slice(0, separator), entry.slice(separator + 1));
}
if (!session.size) throw new Error("Production smoke sign-in returned no session cookie");
try {
  const result = await request(endpoint, { signedIn: true });
  if (!result.ok) throw new Error(`Authorized source lookup returned HTTP ${result.status}`);
} finally {
  const result = await request("/api/auth/sign-out", { body: {}, signedIn: true });
  if (!result.ok) throw new Error(`Production smoke sign-out returned HTTP ${result.status}`);
}
console.log("Production source access and account checks passed.");
JS
}

case "${1:-}" in
  --help|-h) usage; exit ;;
  --ssm-document) [[ $# == 1 ]] || exit 2; ssm_document; exit ;;
  --install|--rollback) [[ $# == 1 ]] || exit 2 ;;
  --check|--deploy) [[ $# == 2 && $2 =~ ^[a-f0-9]{40}$ ]] || die "Supply a full lowercase Git commit SHA." ;;
  *) usage >&2; exit 2 ;;
esac
(( EUID == 0 )) || die "Run the deployer as root."
if [[ $1 == --install ]]; then
  install_deployer
  exit
fi

exec 9>"$state/deploy.lock"
flock -n 9 || die "Another production operation holds the deployment lock."
current=$(readlink -f "$state/current") || die "Cannot resolve the production release."
if [[ ! -L $state/current ]]; then current=manual; fi

if [[ $1 == --rollback ]]; then
  [[ -s $state/previous ]] || die "There is no recorded rollback target."
  target=$(<"$state/previous")
  [[ $target == manual || ( $target == "$state/releases/"* && -d $target ) ]] ||
    die "The recorded rollback target is unavailable."
  systemctl stop "${services[@]}"
  switch_release "$target"
  systemctl start "${services[@]}"
  health
  printf '%s\n' "$current" > "$state/previous"
  echo "Restored $target. Applied database migrations remain in place."
  exit
fi

require_runtime
revision=$2
release=$state/releases/$revision
check_main
if [[ $current == "$release" ]]; then
  health
  auth_smoke
  echo "REKHA_DEPLOYED_SHA=$revision"
  exit
fi
if [[ $current != manual ]]; then
  deployed=$(as_app git -C "$current" rev-parse HEAD)
  as_app git -C "$checkout" merge-base --is-ancestor "$deployed" "$revision" ||
    die "Requested revision does not descend from the active Git release."
fi
build_release
if [[ $1 == --check ]]; then
  echo "Built $revision. Production services continue serving."
  exit
fi

check_main
cutover_started=false
recover() {
  local result=$?
  trap - EXIT INT TERM
  if (( result != 0 )) && [[ $cutover_started == true ]]; then
    echo "Deployment failed. Restoring the previous application release." >&2
    systemctl stop "${services[@]}" || true
    if switch_release "$current" && systemctl start "${services[@]}" && health; then
      echo "Previous application is serving. Any applied database migrations remain in place." >&2
    else
      echo "Application recovery failed. Inspect the systemd units immediately." >&2
    fi
  fi
  exit "$result"
}
trap recover EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cutover_started=true
systemctl stop "${services[@]}"
as_app "$uv" run --no-sync --directory "$release/services/api" --env-file "$api_env" sh -c '
  export DATABASE_URL="${DATABASE_URL_UNPOOLED:?Missing direct Neon migration connection}"
  exec python -m p03.db
'
switch_release "$release"
systemctl start "${services[@]}"
health
auth_smoke
printf '%s\n' "$current" > "$state/previous.next"
mv -Tf "$state/previous.next" "$state/previous"
trap - EXIT INT TERM
echo "REKHA_DEPLOYED_SHA=$revision"
