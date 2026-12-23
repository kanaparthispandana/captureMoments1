#!/bin/bash
# EC2 Ubuntu 22.04/24.04 Production Bootstrap for CaptureMoments
set -euo pipefail

APP_DIR="/opt/capturemoments"

sudo apt-get -o DPkg::Lock::Timeout=60 update -y
sudo apt-get -o DPkg::Lock::Timeout=60 install -y python3-venv python3-pip nginx git

# Assuming repository is cloned or synced to /opt/capturemoments
cd "$APP_DIR"
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Seed demo data or bootstrap Admin account before launching multi-worker Gunicorn
if [ -f .env ] && grep -qi '^AUTO_SEED_DEMO=true' .env; then
    .venv/bin/python seed.py || true
else
    .venv/bin/python seed.py --admin-only || true
fi
sudo chown -R ubuntu:www-data "$APP_DIR"

# Systemd service for Gunicorn
sudo tee /etc/systemd/system/capturemoments.service > /dev/null <<'EOF'
[Unit]
Description=CaptureMoments Gunicorn Service
After=network.target

[Service]
User=ubuntu
Group=www-data
WorkingDirectory=/opt/capturemoments
EnvironmentFile=/opt/capturemoments/.env
ExecStart=/opt/capturemoments/.venv/bin/gunicorn --workers 3 --bind 127.0.0.1:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
EOF

# Nginx reverse proxy
sudo tee /etc/nginx/sites-available/capturemoments > /dev/null <<'EOF'
server {
    listen 80;
    server_name _;
    client_max_body_size 10M;

    location /static/ {
        alias /opt/capturemoments/static/;
        expires 7d;
    }

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

sudo ln -sf /etc/nginx/sites-available/capturemoments /etc/nginx/sites-enabled/capturemoments
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl daemon-reload
sudo systemctl enable capturemoments
sudo systemctl restart capturemoments
sudo systemctl restart nginx
