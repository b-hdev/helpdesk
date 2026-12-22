#!/bin/bash
# Build a clean Frappe bench pinned to specific commits (frappe v16.65.0 / 314dec4,
# helpdesk 0503116, telephony 99c0c3b) and create a single site, val.localhost,
# with a stock install and no extra configuration: the baseline the tests start from.
set -ex
printf '[client]\nssl=0\nssl-verify-server-cert=0\n' > /home/frappe/.my.cnf
if [ -f /home/frappe/frappe-bench/.init_done ]; then cd /home/frappe/frappe-bench; exec bench start; fi
[ -d /home/frappe/frappe-bench/apps/frappe ] || bench init --skip-redis-config-generation --frappe-branch v16.65.0 frappe-bench
cd /home/frappe/frappe-bench
bench set-mariadb-host mariadb
bench set-redis-cache-host redis://redis:6379
bench set-redis-queue-host redis://redis:6379
bench set-redis-socketio-host redis://redis:6379
sed -i '/redis/d;/watch/d' ./Procfile
pin() { [ -d apps/$1 ] || bench get-app "https://github.com/frappe/$1" --skip-assets
        git -C apps/$1 fetch --unshallow upstream || true
        git -C apps/$1 fetch upstream "+refs/heads/*:refs/remotes/upstream/*"
        git -C apps/$1 checkout -f "$2"; }
pin telephony 99c0c3b
pin helpdesk 0503116
bench setup requirements
bench build
bench new-site val.localhost --force --mariadb-root-password 123 --admin-password admin --no-mariadb-socket
bench --site val.localhost install-app telephony
bench --site val.localhost install-app helpdesk
bench use val.localhost
for a in frappe helpdesk telephony; do echo "PIN $a $(git -C apps/$a rev-parse --short HEAD)"; done
touch .init_done
echo INIT_DONE
exec bench start
