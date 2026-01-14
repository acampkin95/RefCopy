#!/bin/bash

# Cloudflare MCP - Final Installation with Verified Token

set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

print_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
print_info() { echo -e "${BLUE}[INFO]${NC} $1"; }

echo ""
echo "=========================================="
echo "Cloudflare MCP - Final Installation"
echo "=========================================="
echo ""

print_info "Using verified API Token: SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx"
echo ""

# Check if built
if [ ! -d "dist" ]; then
    print_info "Building project..."
    npm run build
    print_success "Build complete"
fi

# Select zone
echo "Available zones:"
echo ""
echo "1. acdev.host"
echo "   Zone ID: 737e447764c259bcd49bb1c9ee5e6131"
echo ""
echo "2. snufaus.com"
echo "   Zone ID: 598a804b8d88591f0e6a88b86a1bc84a"
echo ""
echo "3. thatgirlalexa.com"
echo "   Zone ID: affb910dca82537ae8b01b75e45c0cca"
echo ""
echo "4. velocitydigi.com"
echo "   Zone ID: bf1855afd80dd24704e74f5d1ad963e9"
echo ""

read -p "Select zone (1-4): " ZONE_CHOICE

case $ZONE_CHOICE in
    1)
        ZONE_ID="737e447764c259bcd49bb1c9ee5e6131"
        HOSTNAME="acdev.host"
        ;;
    2)
        ZONE_ID="598a804b8d88591f0e6a88b86a1bc84a"
        HOSTNAME="snufaus.com"
        ;;
    3)
        ZONE_ID="affb910dca82537ae8b01b75e45c0cca"
        HOSTNAME="thatgirlalexa.com"
        ;;
    4)
        ZONE_ID="bf1855afd80dd24704e74f5d1ad963e9"
        HOSTNAME="velocitydigi.com"
        ;;
    *)
        echo "Invalid choice"
        exit 1
        ;;
esac

echo ""
print_info "Selected: $HOSTNAME (Zone ID: $ZONE_ID)"
echo ""

# Generate salts
CREDENTIAL_SALT=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-25)
HEARTBEAT_SECRET=$(openssl rand -base64 32)
LOG_TOKEN=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-25)

# Create .env
print_info "Creating .env file..."
cat > .env << EOF
CLOUDFLARE_API_TOKEN=SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx
CLOUDFLARE_ACCOUNT_ID=62b6105ff21fd2c1e12b452e27c834c4
CLOUDFLARE_ZONE_ID=$ZONE_ID
CLOUDFLARE_BASE_HOSTNAME=$HOSTNAME
CLOUDFLARE_DEFAULT_TTL=300
CLOUDFLARE_PROXIED=true
CREDENTIAL_SALT=$CREDENTIAL_SALT
STALE_THRESHOLD_MS=300000
CLOUDFLARE_MCP_DB_URL=sqlite:./data/mcp.db
CLOUDFLARE_MCP_HEARTBEAT_SECRET=$HEARTBEAT_SECRET
CLOUDFLARE_MCP_LOG_INGEST_TOKEN=$LOG_TOKEN
EOF

print_success ".env created"

# Test API with selected zone
echo ""
print_info "Testing API with selected zone..."
API_TEST=$(curl -s -X GET "https://api.cloudflare.com/client/v4/zones/$ZONE_ID" \
  -H "Authorization: Bearer SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx" \
  -H "Content-Type: application/json")

if echo "$API_TEST" | jq -e '.success' > /dev/null; then
    print_success "API test successful!"
else
    echo "API test failed:"
    echo "$API_TEST" | jq '.errors[0]'
    exit 1
fi

# Install Claude Code
echo ""
print_info "Installing into Claude Code..."
CLAUDE_CODE_DIR="$HOME/Library/Application Support/Claude"
mkdir -p "$CLAUDE_CODE_DIR"

cat > "$CLAUDE_CODE_DIR/claude_desktop_config.json" << EOF
{
  "mcpServers": {
    "cloudflare-mcp": {
      "command": "node",
      "args": ["$(pwd)/dist/index.js"],
      "env": {
        "CLOUDFLARE_API_TOKEN": "SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx",
        "CLOUDFLARE_ACCOUNT_ID": "62b6105ff21fd2c1e12b452e27c834c4",
        "CLOUDFLARE_ZONE_ID": "$ZONE_ID",
        "CLOUDFLARE_BASE_HOSTNAME": "$HOSTNAME",
        "CLOUDFLARE_DEFAULT_TTL": "300",
        "CLOUDFLARE_PROXIED": "true",
        "CREDENTIAL_SALT": "$CREDENTIAL_SALT",
        "STALE_THRESHOLD_MS": "300000",
        "CLOUDFLARE_MCP_DB_URL": "sqlite:./data/mcp.db",
        "CLOUDFLARE_MCP_HEARTBEAT_SECRET": "$HEARTBEAT_SECRET",
        "CLOUDFLARE_MCP_LOG_INGEST_TOKEN": "$LOG_TOKEN"
      }
    }
  }
}
EOF

print_success "Claude Code configured"

# Install claude-mm
echo ""
print_info "Installing into claude-mm..."
CLAUDE_MM_DIR="$HOME/.config/claude-mm"
mkdir -p "$CLAUDE_MM_DIR"

cat > "$CLAUDE_MM_DIR/mcp_config.json" << EOF
{
  "mcpServers": {
    "cloudflare-mcp": {
      "command": "node",
      "args": ["$(pwd)/dist/index.js"],
      "env": {
        "CLOUDFLARE_API_TOKEN": "SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx",
        "CLOUDFLARE_ACCOUNT_ID": "62b6105ff21fd2c1e12b452e27c834c4",
        "CLOUDFLARE_ZONE_ID": "$ZONE_ID",
        "CLOUDFLARE_BASE_HOSTNAME": "$HOSTNAME",
        "CLOUDFLARE_DEFAULT_TTL": "300",
        "CLOUDFLARE_PROXIED": "true",
        "CREDENTIAL_SALT": "$CREDENTIAL_SALT",
        "STALE_THRESHOLD_MS": "300000",
        "CLOUDFLARE_MCP_DB_URL": "sqlite:./data/mcp.db",
        "CLOUDFLARE_MCP_HEARTBEAT_SECRET": "$HEARTBEAT_SECRET",
        "CLOUDFLARE_MCP_LOG_INGEST_TOKEN": "$LOG_TOKEN"
      }
    }
  }
}
EOF

print_success "claude-mm configured"

# Success
echo ""
echo "=========================================="
print_success "Installation Complete!"
echo "=========================================="
echo ""
echo "Configuration:"
echo "  Zone: $HOSTNAME"
echo "  Zone ID: $ZONE_ID"
echo "  API Token: ✅ Verified"
echo ""
echo "Files:"
echo "  .env: $(pwd)/.env"
echo "  Claude Code: $CLAUDE_CODE_DIR/claude_desktop_config.json"
echo "  claude-mm: $CLAUDE_MM_DIR/mcp_config.json"
echo ""
echo "Next steps:"
echo "  1. Restart Claude Desktop"
echo "  2. Restart claude-mm proxy"
echo "  3. Test: claude mcp"
echo ""
echo "Available tools:"
echo "  - cloudflare.dns.list"
echo "  - cloudflare.dns.upsert"
echo "  - cloudflare.dns.delete"
echo "  - mesh.registry.list"
echo "  - mesh.registry.get"
echo "  - mesh.registry.authorize-mac"
echo "  - panel.snapshot"
echo "  - panel.logs.query"
echo ""
print_success "Ready to use! 🎉"
echo ""
