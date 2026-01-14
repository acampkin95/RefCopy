#!/bin/bash

# Complete fix for 404 errors and missing configs

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

print_success() { echo -e "${GREEN}[✓]${NC} $1"; }
print_info() { echo -e "${BLUE}[i]${NC} $1"; }
print_warning() { echo -e "${YELLOW}[!]${NC} $1"; }
print_error() { echo -e "${RED}[✗]${NC} $1"; }

echo ""
echo "=========================================="
echo "Cloudflare MCP - Fix 404 Errors"
echo "=========================================="
echo ""

# Check build
if [ ! -d "dist" ]; then
    print_warning "Building project..."
    npm run build
    print_success "Build complete"
fi

# Verify API token
print_info "Verifying API token..."
TOKEN_TEST=$(curl -s -H "Authorization: Bearer SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx" \
  "https://api.cloudflare.com/client/v4/zones?per_page=1")

if ! echo "$TOKEN_TEST" | jq -e '.success' > /dev/null; then
    print_error "API token verification failed!"
    exit 1
fi
print_success "API token verified"

# Get zones
print_info "Retrieving zones..."
ZONES=$(curl -s -H "Authorization: Bearer SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx" \
  "https://api.cloudflare.com/client/v4/zones")
print_success "Found $(echo "$ZONES" | jq '.result | length') zones"

# Display zones
echo ""
print_info "Available zones:"
echo ""
ZONE_COUNT=$(echo "$ZONES" | jq '.result | length')
for i in $(seq 0 $((ZONE_COUNT - 1))); do
    ZONE_NAME=$(echo "$ZONES" | jq -r ".result[$i].name")
    ZONE_ID=$(echo "$ZONES" | jq -r ".result[$i].id")
    echo "$((i + 1)). $ZONE_NAME"
    echo "   Zone ID: $ZONE_ID"
    echo ""
done

# Get user selection
read -p "Select zone (1-$ZONE_COUNT): " SELECTION

if [ -z "$SELECTION" ] || [ "$SELECTION" -lt 1 ] || [ "$SELECTION" -gt "$ZONE_COUNT" ]; then
    print_error "Invalid selection"
    exit 1
fi

# Extract selected zone
ZONE_ID=$(echo "$ZONES" | jq -r ".result[$((SELECTION - 1))].id")
ZONE_NAME=$(echo "$ZONES" | jq -r ".result[$((SELECTION - 1))].name")

print_success "Selected: $ZONE_NAME"

# Generate secrets
CREDENTIAL_SALT=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-25)
HEARTBEAT_SECRET=$(openssl rand -base64 32)
LOG_TOKEN=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-25)

# Create .env
print_info "Creating .env file..."
cat > .env << EOF
CLOUDFLARE_API_TOKEN=SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx
CLOUDFLARE_ACCOUNT_ID=62b6105ff21fd2c1e12b452e27c834c4
CLOUDFLARE_ZONE_ID=$ZONE_ID
CLOUDFLARE_BASE_HOSTNAME=$ZONE_NAME
CLOUDFLARE_DEFAULT_TTL=300
CLOUDFLARE_PROXIED=true
CREDENTIAL_SALT=$CREDENTIAL_SALT
STALE_THRESHOLD_MS=300000
CLOUDFLARE_MCP_DB_URL=sqlite:./data/mcp.db
CLOUDFLARE_MCP_HEARTBEAT_SECRET=$HEARTBEAT_SECRET
CLOUDFLARE_MCP_LOG_INGEST_TOKEN=$LOG_TOKEN
EOF

print_success ".env created"

# Create Claude Code config
print_info "Creating Claude Code configuration..."
CLAUDE_DIR="$HOME/Library/Application Support/Claude"
mkdir -p "$CLAUDE_DIR"

cat > "$CLAUDE_DIR/claude_desktop_config.json" << EOF
{
  "mcpServers": {
    "cloudflare-mcp": {
      "command": "node",
      "args": ["$(pwd)/dist/index.js"],
      "env": {
        "CLOUDFLARE_API_TOKEN": "SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx",
        "CLOUDFLARE_ACCOUNT_ID": "62b6105ff21fd2c1e12b452e27c834c4",
        "CLOUDFLARE_ZONE_ID": "$ZONE_ID",
        "CLOUDFLARE_BASE_HOSTNAME": "$ZONE_NAME",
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

# Create claude-mm config (even if not installed yet)
print_info "Creating claude-mm configuration..."
MM_DIR="$HOME/.config/claude-mm"
mkdir -p "$MM_DIR"

cat > "$MM_DIR/mcp_config.json" << EOF
{
  "mcpServers": {
    "cloudflare-mcp": {
      "command": "node",
      "args": ["$(pwd)/dist/index.js"],
      "env": {
        "CLOUDFLARE_API_TOKEN": "SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx",
        "CLOUDFLARE_ACCOUNT_ID": "62b6105ff21fd2c1e12b452e27c834c4",
        "CLOUDFLARE_ZONE_ID": "$ZONE_ID",
        "CLOUDFLARE_BASE_HOSTNAME": "$ZONE_NAME",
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

print_success "claude-mm configuration created"

# Test API with selected zone
print_info "Testing API with selected zone..."
API_TEST=$(curl -s -X GET "https://api.cloudflare.com/client/v4/zones/$ZONE_ID" \
  -H "Authorization: Bearer SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx" \
  -H "Content-Type: application/json")

if echo "$API_TEST" | jq -e '.success' > /dev/null; then
    print_success "API test successful for $ZONE_NAME"
else
    print_error "API test failed"
    exit 1
fi

# Success
echo ""
echo "=========================================="
print_success "All Configurations Created!"
echo "=========================================="
echo ""
echo "Configuration Summary:"
echo "  Zone: $ZONE_NAME"
echo "  Zone ID: $ZONE_ID"
echo "  API Token: ✅ Verified"
echo ""
echo "Files Created:"
echo "  ✓ .env: $(pwd)/.env"
echo "  ✓ Claude Code: $CLAUDE_DIR/claude_desktop_config.json"
echo "  ✓ claude-mm: $MM_DIR/mcp_config.json"
echo ""
echo "=========================================="
echo "NEXT STEPS"
echo "=========================================="
echo ""
echo "Option 1: Use Claude Code (Recommended)"
echo "----------------------------------------"
echo "1. Restart Claude Desktop"
echo "   - Close the app completely"
echo "   - Reopen Claude Desktop"
echo ""
echo "2. Test the installation:"
echo "   claude mcp"
echo ""
echo "3. Try a command:"
echo "   cloudflare.dns.list({})"
echo ""
echo "=========================================="
echo ""
echo "Option 2: Install claude-mm (If needed)"
echo "----------------------------------------"
echo "If you want to use claude-mm:"
echo ""
echo "1. Install claude-mm:"
echo "   git clone https://github.com/anthropics/claude-mm.git ~/.claude-mm"
echo "   cd ~/.claude-mm && npm install"
echo ""
echo "2. Start the proxy:"
echo "   npm start"
echo ""
echo "3. Test:"
echo "   curl http://localhost:8080/health"
echo ""
echo "=========================================="
print_success "Done! 🎉"
echo ""
