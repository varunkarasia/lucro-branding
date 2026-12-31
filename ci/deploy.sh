#!/usr/bin/env bash
#
# Rebuild the ERPNext image with this app baked in, and roll the stack — from a
# developer machine. Same guarantee as the other Lucro ci/ scripts:
#
# THE GUARANTEE: what runs on the server is exactly what is on GitHub's master.
# Three checks enforce it, and all three abort before touching the server:
#
#   1. you are on master
#   2. your working tree is clean
#   3. your HEAD equals origin/master, after a fetch
#
# The image build on the server clones this repo FROM GITHUB (apps.json), so a
# commit that is not pushed simply is not in the image. The checks make that
# loud instead of silent.
#
# What it does on the server, in order:
#   1. docker build erpnext-india:v16 from /opt/frappe_docker/apps.json
#      (frappe + erpnext + india_compliance + lucro_branding@master)
#   2. recreate the stack with every override INCLUDING overrides/compose.lucro.yaml
#      (restart: unless-stopped — without it a recreate loses the restart policy
#      and the next host reboot takes the site down silently)
#   3. clear Frappe caches, then curl-verify the site answers and serves the
#      asset versions this commit's hooks.py names
#
# A build failure leaves the running containers untouched (the old image keeps
# running until `up -d` swaps them).
#
# NOTE: a recreate wipes any docker-cp hot patches — that is the point. After
# this script, containers == image == GitHub master. Hot-patch only to iterate,
# then run this to make it permanent.
#
#   bash ci/deploy.sh              rebuild + roll
#   bash ci/deploy.sh --status     what is live, in the server's own words
#
# ── to reuse this for another bench, change only this block ──────────────────
SERVER="deploy@5.223.58.155"
SSH_KEY="$HOME/.ssh/id_ed25519_lucro_erp"
BENCH_DIR="/opt/frappe_docker"
SITE="https://erp.lucro.co.in"
COMPOSE="docker compose -f compose.yaml -f overrides/compose.mariadb.yaml -f overrides/compose.redis.yaml -f overrides/compose.https.yaml -f overrides/compose.lucro.yaml"
# ──────────────────────────────────────────────────────────────────────────────
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
step() { printf '\n\033[1;36m== %s\033[0m\n' "$*"; }
die()  { printf '\n\033[1;31mFAILED: %s\033[0m\n' "$*" >&2; exit 1; }
cd "$ROOT"

# The server's sshd rate-limits rapid reconnects (~75-90s cooldown). Everything
# below runs in ONE ssh connection per step, and retries the connection itself.
run_ssh() {
  local n=0
  until ssh -i "$SSH_KEY" -o ConnectTimeout=15 -o BatchMode=yes \
            -o ServerAliveInterval=30 -o ServerAliveCountMax=10 "$SERVER" "$@"; do
    local rc=$?
    [ $rc -eq 255 ] || return $rc            # real remote failure: do not retry
    n=$((n+1)); [ $n -ge 8 ] && die "ssh kept being refused after $n attempts"
    echo "  ssh refused (rate limit?) — retrying in 90s ($n/8)" >&2
    sleep 90
  done
}

if [ "${1:-}" = "--status" ]; then
  run_ssh "cat $BENCH_DIR/DEPLOYED 2>/dev/null || echo 'nothing recorded — deployed before this script existed'"
  exit 0
fi

# ── the three checks that make the guarantee true ─────────────────────────────
step "checks"
branch="$(git rev-parse --abbrev-ref HEAD)"
[ "$branch" = "master" ] || die "on branch '$branch'. Deploy from master."
[ -z "$(git status --porcelain)" ] || die "working tree is dirty. Commit and push first — the image is built from GitHub, not from this directory."
git fetch -q origin master || die "could not reach GitHub to verify. Refusing to deploy something unverified."
local_sha="$(git rev-parse HEAD)"
remote_sha="$(git rev-parse origin/master)"
[ "$local_sha" = "$remote_sha" ] || die "HEAD ($local_sha) != origin/master ($remote_sha). Push (or pull) first."
echo "deploying $local_sha"

# asset versions this commit expects, read from hooks.py — verified live later
want_css="$(grep -o 'lucro\.css?v=[0-9]*' lucro_branding/hooks.py | head -1)"
want_js="$(grep -o 'lucro\.js?v=[0-9]*' lucro_branding/hooks.py | head -1)"

# ── build on the server (old containers keep running throughout) ──────────────
step "build image on server (10-30 min)"
run_ssh "set -e; cd $BENCH_DIR; bash build.sh" || die "image build failed — nothing was swapped, the site is untouched"

# ── swap + verify ─────────────────────────────────────────────────────────────
step "roll the stack"
run_ssh "set -e; cd $BENCH_DIR
  $COMPOSE up -d
  sleep 20
  # the rebuilt image tracks the apps' version-16 branches, so the schema can
  # move — migrate before anything touches the sites, or inserts hit missing
  # tables (bit us 2027-01-01: tabSidebar Item)
  docker exec frappe_docker-backend-1 bash -c 'cd /home/frappe/frappe-bench && bench --site all migrate' >/dev/null
  docker exec frappe_docker-backend-1 bash -c 'cd /home/frappe/frappe-bench && bench --site all clear-cache && bench --site all clear-website-cache' >/dev/null
  code=\$(curl -s -o /dev/null -w '%{http_code}' $SITE/api/method/ping)
  [ \"\$code\" = 200 ] || { echo \"ping returned \$code\"; exit 1; }
  served=\$(curl -s $SITE/login | grep -o 'lucro\.\(css\|js\)?v=[0-9]*' | sort -u | tr '\n' ' ')
  echo \"serving: \$served\"
  case \"\$served\" in *'$want_css'*'$want_js'*) ;; *) echo \"expected $want_css + $want_js\"; exit 1;; esac
  printf 'commit %s  deployed %s  by %s\n' '$local_sha' \"\$(date -u +%FT%TZ)\" \"\$(whoami)\" > $BENCH_DIR/DEPLOYED
  cat $BENCH_DIR/DEPLOYED" || die "stack rolled but verification failed — check $SITE and container logs"

step "done"
echo "The server is running exactly $local_sha."
