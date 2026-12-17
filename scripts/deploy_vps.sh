#!/bin/bash
# ============================================
# VPS Deployment Script for Toku Webhook Server
# Run on fresh Ubuntu 22.04/24.04 VPS
# ============================================

set -euo pipefail

# ========== CONFIGURATION ==========
# EDIT THESE BEFORE RUNNING
DOMAIN="api.yourdomain.com"           # Your domain (A record → VPS IP)
EMAIL="your-email@domain.com"         # For Let's Encrypt
WEBHOOK_SECRET=$(openssl rand -hex 32) # Auto-generated
TOKU_API_KEY=""                       # Will be prompted
REPO_URL="https://github.com/yourusername/android-automation.git" # Your repo

# ========== COLORS ==========
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# ========== CHECK ROOT ==========
if [[ $EUID -ne 0 ]]; then
  log_error "Run as root: sudo bash deploy_vps.sh"
  exit 1
fi

# ========== GET INPUTS ==========
if [[ -z "$TOKU_API_KEY" ]]; then
  read -p "Enter TOKU_API_KEY (from .env.toku): " TOKU_API_KEY
fi

if [[ "$DOMAIN" == "api.yourdomain.com" ]]; then
  read -p "Enter your domain (e.g., api.example.com): " DOMAIN
fi

if [[ "$EMAIL" == "your-email@domain.com" ]]; then
  read -p "Enter email for Let's Encrypt: " EMAIL
fi

log_info "Deploying toku webhook server for $DOMAIN"

# ========== SYSTEM SETUP ==========
log_info "Updating system..."
apt-get update && apt-get upgrade -y

log_info "Installing dependencies..."
apt-get install -y \
  curl git nginx certbot python3-certbot-nginx \
  nodejs npm \
  ufw fail2ban \
  htop vim tmux

# Verify Node.js version
NODE_VERSION=$(node --version | cut -d'v' -f2 | cut -d'.' -f1)
if [[ $NODE_VERSION -lt 18 ]]; then
  log_warn "Node.js version < 18, installing Node 20 via NodeSource..."
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
  apt-get install -y nodejs
fi

log_success "Node.js $(node --version), npm $(npm --version)"

# ========== CREATE USER ==========
log_info "Creating service user..."
if ! id "android-agent" &>/dev/null; then
  useradd -r -m -s /bin/bash android-agent
  usermod -aG sudo android-agent
  log_success "User 'android-agent' created"
else
  log_info "User 'android-agent' already exists"
fi

# ========== CLONE REPO ==========
log_info "Cloning repository..."
APP_DIR="/opt/android-agent"
if [[ -d "$APP_DIR" ]]; then
  log_info "Directory exists, pulling latest..."
  cd "$APP_DIR"
  sudo -u android-agent git pull
else
  sudo -u android-agent git clone "$REPO_URL" "$APP_DIR"
  cd "$APP_DIR"
fi

# ========== INSTALL NODE DEPS ==========
log_info "Installing Node.js dependencies..."
cd "$APP_DIR"
sudo -u android-agent npm ci --production

# ========== CREATE ENV FILE ==========
log_info "Creating .env.toku..."
cat > "$APP_DIR/.env.toku" <<EOF
# toku.agency credentials
TOKU_API_KEY=$TOKU_API_KEY
TOKU_BASE_URL=https://www.toku.agency
WEBHOOK_SECRET=$WEBHOOK_SECRET
WEBHOOK_PORT=3456
EOF
chown android-agent:android-agent "$APP_DIR/.env.toku"
chmod 600 "$APP_DIR/.env.toku"
log_success "Environment file created"

# ========== CREATE SYSTEMD SERVICE ==========
log_info "Creating systemd service..."
cat > /etc/systemd/system/toku-webhook.service <<EOF
[Unit]
Description=Toku.agency Webhook Server for OpenCode Android Automation
After=network.target
Wants=network.target

[Service]
Type=simple
User=android-agent
Group=android-agent
WorkingDirectory=$APP_DIR
ExecStart=/usr/bin/node $APP_DIR/webhook_server.js
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal
Environment=NODE_ENV=production

# Security
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=$APP_DIR

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable toku-webhook
log_success "Systemd service created and enabled"

# ========== CONFIGURE NGINX ==========
log_info "Configuring Nginx..."
cat > /etc/nginx/sites-available/toku-webhook <<EOF
server {
    listen 80;
    server_name $DOMAIN;

    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Referrer-Policy strict-origin-when-cross-origin;

    # Webhook endpoint
    location /webhook {
        proxy_pass http://localhost:3456;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_cache_bypass \$http_upgrade;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }

    # Health check
    location /health {
        proxy_pass http://localhost:3456;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        access_log off;
    }

    # Block everything else
    location / {
        return 404;
    }
}
EOF

ln -sf /etc/nginx/sites-available/toku-webhook /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

nginx -t && systemctl reload nginx
log_success "Nginx configured"

# ========== SSL CERTIFICATE ==========
log_info "Obtaining SSL certificate..."
certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --email "$EMAIL" --redirect
log_success "SSL certificate obtained and auto-renewal configured"

# ========== FIREWALL ==========
log_info "Configuring firewall..."
ufw --force enable
ufw allow 22/tcp    # SSH
ufw allow 80/tcp    # HTTP
ufw allow 443/tcp   # HTTPS
ufw allow 3456/tcp  # Webhook (internal only, but allow for debugging)
log_success "Firewall configured"

# ========== FAIL2BAN ==========
log_info "Configuring fail2ban..."
cat > /etc/fail2ban/jail.local <<EOF
[DEFAULT]
bantime = 3600
findtime = 600
maxretry = 5

[sshd]
enabled = true
port = ssh
filter = sshd
logpath = /var/log/auth.log
maxretry = 3

[nginx-http-auth]
enabled = true
filter = nginx-http-auth
port = http,https
logpath = /var/log/nginx/error.log
EOF

systemctl enable fail2ban
systemctl restart fail2ban
log_success "Fail2ban configured"

# ========== START SERVICE ==========
log_info "Starting toku-webhook service..."
systemctl start toku-webhook
sleep 3

# Verify
if systemctl is-active --quiet toku-webhook; then
  log_success "Service started successfully"
else
  log_error "Service failed to start"
  journalctl -u toku-webhook -n 50 --no-pager
  exit 1
fi

# ========== TEST HEALTH ENDPOINT ==========
log_info "Testing health endpoint..."
sleep 2
if curl -sf "http://localhost:3456/health" > /dev/null; then
  log_success "Local health check passed"
else
  log_error "Local health check failed"
  exit 1
fi

if curl -sf "https://$DOMAIN/health" > /dev/null; then
  log_success "External health check passed"
else
  log_warn "External health check failed (DNS may need time to propagate)"
fi

# ========== DISPLAY SUMMARY ==========
echo
echo "============================================"
echo -e "${GREEN}✅ DEPLOYMENT COMPLETE!${NC}"
echo "============================================"
echo
echo "📋 Summary:"
echo "  Domain:        https://$DOMAIN"
echo "  Webhook URL:   https://$DOMAIN/webhook"
echo "  Health Check:  https://$DOMAIN/health"
echo "  Service:       toku-webhook (systemd)"
echo "  User:          android-agent"
echo "  App Dir:       $APP_DIR"
echo "  Webhook Secret: $WEBHOOK_SECRET"
echo
echo "🔧 Next Steps:"
echo "  1. Add webhook URL to Toku Dashboard:"
echo "     https://www.toku.agency/settings/webhooks"
echo "     URL: https://$DOMAIN/webhook"
echo "     Events: job.created, job.updated, dm.received"
echo "  2. Test webhook:"
echo "     curl -X POST https://$DOMAIN/webhook -H 'Content-Type: application/json' -d '{\"event\":\"test\"}'"
echo "  3. Monitor logs:"
echo "     journalctl -u toku-webhook -f"
echo "  4. Update DNS if needed (A record → $(curl -s ifconfig.me))"
echo
echo "🔐 Security Notes:"
echo "  - Webhook secret saved in $APP_DIR/.env.toku"
echo "  - Firewall: only 22, 80, 443, 3456 open"
echo "  - Fail2ban active for SSH/nginx"
echo "  - SSL auto-renewal via certbot timer"
echo
log_info "Deployment complete! 🚀"