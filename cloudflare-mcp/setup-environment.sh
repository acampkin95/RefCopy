#!/bin/bash

# Cloudflare MCP Environment Setup Script
# This script helps configure the required environment variables for Claude Desktop integration

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')]${NC} $1"
}

success() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')] SUCCESS:${NC} $1"
}

warning() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] WARNING:${NC} $1"
}

error() {
    echo -e "${RED}[$(date +'%Y-%m-%d %H:%M:%S')] ERROR:${NC} $1" >&2
}

log "🚀 Starting Cloudflare MCP Environment Setup..."

# Check if we're on macOS
if [[ $(uname) != "Darwin" ]]; then
    error "This script is designed for macOS. Please adapt for your platform."
    exit 1
fi

# Environment file for macOS (used by launchctl)
ENV_FILE="$HOME/.cloudflare-mcp-env"
LAUNCHD_PLIST="$HOME/Library/LaunchAgents/com.cloudflare.mcp.env.plist"

log "Environment variables will be stored in: $ENV_FILE"
log "Launch Agent will be created at: $LAUNCHD_PLIST"

# Create environment file
cat > "$ENV_FILE" << 'EOF'
# Cloudflare MCP Environment Variables
# Fill in your actual values below

# Cloudflare API credentials
export CLOUDFLARE_API_TOKEN="your_cloudflare_api_token_here"
export CLOUDFLARE_ACCOUNT_ID="your_cloudflare_account_id_here"
export CLOUDFLARE_ZONE_ID="your_cloudflare_zone_id_here"
export CLOUDFLARE_BASE_HOSTNAME="your_base_hostname_here"

# Database configuration
export CLOUDFLARE_MCP_DB_URL="postgresql://user:password@host:5432/database"

# Security tokens
export CLOUDFLARE_MCP_HEARTBEAT_SECRET="your_heartbeat_secret_here"
export CLOUDFLARE_MCP_LOG_INGEST_TOKEN="your_log_ingest_token_here"

# Optional: Additional configuration
export NODE_ENV="production"
export MCP_SERVER_NAME="cloudflare-mcp"
export MCP_SERVER_VERSION="1.1.0"
EOF

log "Created environment template file: $ENV_FILE"

# Create Launch Agent to set environment variables
cat > "$LAUNCHD_PLIST" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.cloudflare.mcp.env</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>-c</string>
        <string>source $HOME/.cloudflare-mcp-env</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <false/>
</dict>
</plist>
EOF

log "Created Launch Agent: $LAUNCHD_PLIST"

# Load the Launch Agent
launchctl load "$LAUNCHD_PLIST" 2>/dev/null || true

log "📝 NEXT STEPS - MANUAL CONFIGURATION REQUIRED:"
echo
warning "1. Edit the environment file with your actual values:"
echo "   nano $ENV_FILE"
echo
warning "2. Get your Cloudflare credentials:"
echo "   - API Token: https://dash.cloudflare.com/profile/api-tokens"
echo "   - Account ID: Found in Cloudflare dashboard right sidebar"
echo "   - Zone ID: Found in your domain's overview page"
echo
warning "3. Configure your database URL (PostgreSQL required)"
echo
warning "4. Set secure random values for secrets:"
echo "   - HEARTBEAT_SECRET: Use 'openssl rand -hex 32'"
echo "   - LOG_INGEST_TOKEN: Use 'openssl rand -hex 16'"
echo
warning "5. After editing, reload the environment:"
echo "   source ~/.cloudflare-mcp-env"
echo
warning "6. Restart Claude Desktop to pick up the new MCP server"
echo

# Test if Claude Desktop is running
if pgrep -f "Claude.app" > /dev/null; then
    warning "Claude Desktop is currently running. Please quit and restart it after configuring environment variables."
else
    success "Claude Desktop is not running - good! Start it after configuration."
fi

success "✅ Environment setup template created!"
log "Edit $ENV_FILE with your credentials, then restart Claude Desktop"

# Set proper permissions
chmod 600 "$ENV_FILE"
chmod 644 "$LAUNCHD_PLIST"

log "🔒 File permissions secured"