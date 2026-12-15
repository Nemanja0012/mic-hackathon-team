#!/usr/bin/env bash
# Set up a shared team server for challenge 3.23 on a fresh Ubuntu 24.04 VM:
# GeminiSEM twins (EDMORE), one MCP server per twin, JupyterLab, all behind nginx with TLS and basic-auth.
#
#   scp infra/sem-server/setup.sh root@<server-ip>:
#   ssh root@<server-ip> 'TWINS=2 bash setup.sh'
#
# Safe to run again (for example with a larger TWINS): it keeps the password, the certificate and running services.
#
# Settings (environment variables):
#   TWINS        number of twins, 1 to 4                       (default 2)
#   PUBLIC_IP    the server's public IPv4                      (default: the address of the default route)
#   DOMAIN       base name; services get subdomains of it      (default <ip-with-dashes>.sslip.io)
#   EDMORE_REF   EDMORE commit or branch                       (default 82263a1, v0.4.2, tested)
#   MLM3_REF     MLM3_Challenges commit or branch              (default 7043f1d, tested)
#   SWAP_GB      swap file size if the VM has no swap file     (default 4)
#   AUTH_USER    basic-auth user name                          (default team)
#
# Layout: everything in /opt/mh3, services run as user mh3.
#   twin N:    EM API 127.0.0.1:(8200 + 100 N), page +10      -> https://twinN.<DOMAIN>
#   MCP N:     127.0.0.1:(8000 + N)/mcp                        -> https://mcpN.<DOMAIN>/mcp
#   Jupyter:   127.0.0.1:8888                                  -> https://jupyter.<DOMAIN>
# The basic-auth password is generated once and written to /root/mh3-credentials.txt (never printed).
set -euo pipefail

TWINS=${TWINS:-2}
EDMORE_REF=${EDMORE_REF:-82263a1}
MLM3_REF=${MLM3_REF:-7043f1d}
SWAP_GB=${SWAP_GB:-4}
AUTH_USER=${AUTH_USER:-team}
PUBLIC_IP=${PUBLIC_IP:-$(ip -4 route get 1.1.1.1 | awk '{for (i = 1; i < NF; i++) if ($i == "src") print $(i + 1)}')}
DOMAIN=${DOMAIN:-${PUBLIC_IP//./-}.sslip.io}
BASE=/opt/mh3
CREDS=/root/mh3-credentials.txt

say() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || die "run as root"
[[ "$TWINS" =~ ^[1-4]$ ]] || die "TWINS must be 1 to 4"
[ -n "$PUBLIC_IP" ] || die "could not find the public IP, set PUBLIC_IP"
grep -q 'VERSION_ID="24.04"' /etc/os-release || say "Warning: tested on Ubuntu 24.04 only"

say "Packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq nginx apache2-utils python3-venv python3-dev build-essential git \
  certbot python3-certbot-nginx ufw libgl1 libglib2.0-0 >/dev/null

say "User mh3 and swap"
id mh3 >/dev/null 2>&1 || useradd -m -s /bin/bash mh3
if ! swapon --show | grep -q /swapfile; then
  fallocate -l "${SWAP_GB}G" /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
mkdir -p "$BASE" && chown mh3:mh3 "$BASE"

say "Code: EDMORE $EDMORE_REF, MLM3_Challenges $MLM3_REF"
as_mh3() { sudo -u mh3 -H bash -c "$1"; }
as_mh3 "cd $BASE && { test -d EDMORE || git clone -q https://github.com/ben-mengz/EDMORE; } \
  && { test -d MLM3_Challenges || git clone -q https://github.com/christophys/MLM3_Challenges; } \
  && git -C EDMORE fetch -q origin && git -C EDMORE checkout -q $EDMORE_REF \
  && git -C MLM3_Challenges fetch -q origin && git -C MLM3_Challenges checkout -q $MLM3_REF"
test -f "$BASE/EDMORE/vendor/sem-twin/sem_twin/scene3d.py" || die "this EDMORE has no scene3d.py (needed for S3)"

say "Python environment"
as_mh3 "cd $BASE && { test -x .venv/bin/python || python3 -m venv .venv; } && . .venv/bin/activate \
  && pip install -q -U pip \
  && grep -v -E '^(playwright|opencv-python)' MLM3_Challenges/requirements.txt > /tmp/mh3-req.txt \
  && pip install -q -r /tmp/mh3-req.txt opencv-python-headless jupyterlab 'fastmcp==3.1.0'"
SITE=$("$BASE/.venv/bin/python" -c 'import site; print(site.getsitepackages()[0])')
echo "$BASE/MLM3_Challenges" > "$SITE/mlm3.pth"
echo "export EDMORE=$BASE/EDMORE" > /etc/profile.d/mh3.sh

say "Services"
cat > /etc/systemd/system/sem-twin@.service <<EOF
[Unit]
Description=GeminiSEM twin %i (EM API 8200+100*%i, page +10)
After=network.target

[Service]
User=mh3
WorkingDirectory=$BASE/EDMORE/vendor/sem-twin
Environment=EDMORE=$BASE/EDMORE
Environment=PYTHONUNBUFFERED=1
ExecStart=/bin/bash -c "P=\$\$((8200+100*%i)); exec $BASE/.venv/bin/python -m sem_twin --host 127.0.0.1 --api-port \$\$P --page-port \$\$((P+10)) --no-workbench --no-browser"
Restart=on-failure
RestartSec=5
MemoryMax=3G

[Install]
WantedBy=multi-user.target
EOF
cat > /etc/systemd/system/sem-mcp@.service <<EOF
[Unit]
Description=MCP server (streamable HTTP) for GeminiSEM twin %i: 127.0.0.1:8000+%i/mcp
After=sem-twin@%i.service
Requires=sem-twin@%i.service

[Service]
User=mh3
WorkingDirectory=$BASE/EDMORE/vendor/sem-twin
Environment=EDMORE=$BASE/EDMORE
Environment=PYTHONUNBUFFERED=1
ExecStart=/bin/bash -c "exec $BASE/.venv/bin/python -m sem_twin.mcp_server --transport http --http-host 127.0.0.1 --http-port \$\$((8000+%i)) --host 127.0.0.1 --port \$\$((8200+100*%i)) --start-twin no"
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
cat > /etc/systemd/system/mh3-jupyter.service <<EOF
[Unit]
Description=JupyterLab for the team (behind nginx basic-auth)
After=network.target

[Service]
User=mh3
WorkingDirectory=$BASE
Environment=EDMORE=$BASE/EDMORE
Environment=SHELL=/bin/bash
ExecStart=$BASE/.venv/bin/jupyter lab --no-browser --ip=127.0.0.1 --port=8888 --ServerApp.token= --ServerApp.password= --ServerApp.allow_remote_access=True --ServerApp.trust_xheaders=True --ServerApp.root_dir=$BASE
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
units="mh3-jupyter"
for i in $(seq 1 "$TWINS"); do units="$units sem-twin@$i sem-mcp@$i"; done
# shellcheck disable=SC2086
systemctl enable --now $units >/dev/null 2>&1

say "Firewall (ufw): 22, 80, 443"
ufw allow 22/tcp >/dev/null; ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null
ufw --force enable >/dev/null

say "Basic-auth"
if [ ! -f "$CREDS" ]; then
  pw=$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-20)
  htpasswd -bcB /etc/nginx/htpasswd-mh3 "$AUTH_USER" "$pw" 2>/dev/null
  printf 'user: %s\npassword: %s\n' "$AUTH_USER" "$pw" > "$CREDS"
  chmod 600 "$CREDS"
  unset pw
fi
chown root:www-data /etc/nginx/htpasswd-mh3 && chmod 640 /etc/nginx/htpasswd-mh3

say "TLS certificate for $DOMAIN (Let's Encrypt)"
names="$DOMAIN jupyter.$DOMAIN"
for i in $(seq 1 "$TWINS"); do names="$names twin$i.$DOMAIN mcp$i.$DOMAIN"; done
rm -f /etc/nginx/sites-enabled/default /etc/nginx/conf.d/mh3-mcp.conf
cat > /etc/nginx/conf.d/mh3.conf <<EOF
server {
    listen 80;
    server_name $names;
    location /.well-known/acme-challenge/ { root /var/www/html; }
    location / { return 301 https://\$host\$request_uri; }
}
EOF
nginx -t -q && systemctl reload nginx
domain_args=""
for n in $names; do domain_args="$domain_args -d $n"; done
# shellcheck disable=SC2086
certbot certonly --nginx --non-interactive --agree-tos --register-unsafely-without-email \
  --cert-name mh3 --expand --keep-until-expiring $domain_args >/dev/null
test -f /etc/letsencrypt/live/mh3/fullchain.pem || die "no certificate (is port 80 open in the provider's firewall?)"

say "nginx"
{
  echo "# Generated by infra/sem-server/setup.sh"
  echo 'map $host $mh3_upstream {'
  echo "    default 127.0.0.1:8888;"
  echo "    jupyter.$DOMAIN 127.0.0.1:8888;"
  for i in $(seq 1 "$TWINS"); do echo "    twin$i.$DOMAIN 127.0.0.1:$((8210 + 100 * i));"; done
  echo "    # MCP"
  for i in $(seq 1 "$TWINS"); do echo "    mcp$i.$DOMAIN 127.0.0.1:$((8000 + i));"; done
  echo "}"
  echo 'map $http_upgrade $connection_upgrade { default upgrade; "" close; }'
  echo 'map $host $mh3_proxy_host { default $host; ~^mcp 127.0.0.1; }   # FastMCP accepts only a local Host'
  cat <<EOF

server {
    listen 80;
    server_name $names;
    location /.well-known/acme-challenge/ { root /var/www/html; }
    location / { return 301 https://\$host\$request_uri; }
}

server {
    listen 443 ssl;
    server_name $names;
    ssl_certificate     /etc/letsencrypt/live/mh3/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/mh3/privkey.pem;

    auth_basic           "Microscopy Hackathon 3";
    auth_basic_user_file /etc/nginx/htpasswd-mh3;
    client_max_body_size 200m;

    location / {
        proxy_pass http://\$mh3_upstream;
        proxy_http_version 1.1;
        proxy_set_header Host \$mh3_proxy_host;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection \$connection_upgrade;
        proxy_set_header Authorization "";
        proxy_set_header X-Forwarded-For \$remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_buffering off;
        proxy_read_timeout 3600s;
    }
}
EOF
} > /etc/nginx/conf.d/mh3.conf
nginx -t -q && systemctl reload nginx

say "Check"
sleep 5
failed=0
for u in $units nginx; do
  if systemctl is-active -q "$u"; then echo "  ok      $u"; else echo "  FAILED  $u (journalctl -u $u)"; failed=1; fi
done

cat <<EOF

Done. Addresses (user and password: $CREDS, send them to the team in chat, never commit them):
  JupyterLab   https://jupyter.$DOMAIN
EOF
for i in $(seq 1 "$TWINS"); do
  echo "  twin $i       https://twin$i.$DOMAIN    MCP https://mcp$i.$DOMAIN/mcp    script: open_session(task, seed, port=$((8200 + 100 * i)))"
done
exit "$failed"
