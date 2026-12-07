#!/bin/bash
# Install a reviewed copy outside the repository, owned by root.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
repo=/home/ubuntu/siteguard
exec 9>/run/lock/siteguard-deploy.lock
flock -n 9 || exit 0
as_user() { runuser -u ubuntu -- "$@"; }
git_user() { as_user git -C "$repo" "$@"; }
approved=$(as_user python3 - <<'PY'
import json, urllib.request, re
url = "https://api.github.com/repos/SiteGuardHQ/siteguard/actions/workflows/deploy-oracle.yml/runs?branch=main&event=workflow_dispatch&status=success&per_page=1"
with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent":"SiteGuard-deployer","Accept":"application/vnd.github+json"}), timeout=15) as r:
    runs = json.load(r)["workflow_runs"]
if runs:
    sha = runs[0]["head_sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Invalid approved SHA")
    print(sha)
PY
)
[[ -n "$approved" ]] || exit 0
old=$(git_user rev-parse HEAD)
[[ "$old" != "$approved" ]] || exit 0
[[ "$(git_user remote get-url origin)" == "https://github.com/SiteGuardHQ/siteguard.git" ]] || exit 1
[[ -z "$(git_user status --porcelain --untracked-files=no)" ]] || { echo "Tracked local changes; refusing deployment"; exit 1; }
git_user fetch --no-tags origin main
git_user merge-base --is-ancestor "$old" "$approved"
git_user merge-base --is-ancestor "$approved" origin/main
# Only routine code changes; dependency, config and migration changes need manual review.
while IFS= read -r path; do
    case "$path" in
        *.py|demo/*|dashboard/*|docs/*|README.md|.github/workflows/*|deploy/oracle-pull.sh) ;;
        *) echo "Manual deployment needed for $path"; exit 1 ;;
    esac
done < <(git_user diff --name-only "$old" "$approved")
# Keep database schema changes out of this initial automatic deployment path.
if ! git_user diff --quiet "$old" "$approved" -- database.py accounts.py sessions.py workspaces.py customer_sites.py rate_limits.py customer_worker.py; then
    echo "Manual review required for database or worker changes"; exit 1
fi
systemctl stop siteguard-monitor.timer
trap 'systemctl start siteguard-monitor.timer' EXIT
systemctl stop siteguard-monitor.service siteguard.service
rollback() {
    git_user checkout --detach "$old"
    systemctl start siteguard.service
}
if ! git_user checkout --detach "$approved" || ! systemctl start siteguard.service; then
    rollback
    exit 1
fi
for i in $(seq 1 15); do
    if as_user python3 -c 'import json,urllib.request; assert json.load(urllib.request.urlopen("http://127.0.0.1:8000/health",timeout=3)) == {"status":"ok"}' 2>/dev/null; then
        echo "Deployed $approved"
        exit 0
    fi
    sleep 2
done
echo "Health check failed; restoring $old"
systemctl stop siteguard.service
rollback
exit 1
