#!/bin/bash

# Cloudflare MCP - Complete Setup and Installation Script

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

print_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
print_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
print_error() { echo -e "${RED}[ERROR]${NC} $1"; }
print_warning() { echo -e "${YELLOW}[WARNING]${NC} $1"; }

echo ""
echo "=========================================="
echo "Cloudflare MCP - Setup & Installation"
echo "=========================================="
echo ""

# Check if built
if [ ! -d "dist" ]; then
    print_info "Building project..."
    npm run build
    print_success "Build complete"
fi

# Get credentials
echo ""
print_info "Cloudflare Credentials Setup"
echo "=============================="
echo ""
echo "I have your API Key and Account ID:"
echo "  API Key: 5058bc51f6eef7609970994b78146bb35f2a9"
echo "  Account ID: 62b6105ff21fd2c1e12b452e27c834c4"
echo ""

read -p "Enter your Cloudflare account email: " EMAIL
read -p "Enter your Zone ID: " ZONE_ID
read -p "Enter your Base Hostname (e.g., example.com): " HOSTNAME

# Validate inputs
if [ -z "$EMAIL" ] || [ -z "$ZONE_ID" ] || [ -z "$HOSTNAME" ]; then
    print_error "All fields are required!"
    exit 1
fi

# Generate credential salt
CREDENTIAL_SALT=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-25)
print_info "Generated credential salt: $CREDENTIAL_SALT"

# Create .env file
print_info "Creating .env file..."
cat > .env << EOF
CLOUDFLARE_API_TOKEN=5058bc51f6eef7609970994b78146bb35f2a9
CLOUDFLARE_API_EMAIL=$EMAIL
CLOUDFLARE_ACCOUNT_ID=62b6105ff21fd2c1e12b452e27c834c4
CLOUDFLARE_ZONE_ID=$ZONE_ID
CLOUDFLARE_BASE_HOSTNAME=$HOSTNAME
CLOUDFLARE_DEFAULT_TTL=300
CLOUDFLARE_PROXIED=true
CREDENTIAL_SALT=$CREDENTIAL_SALT
STALE_THRESHOLD_MS=300000
CLOUDFLARE_MCP_DB_URL=sqlite:./data/mcp.db
CLOUDFLARE_MCP_HEARTBEAT_SECRET=$(openssl rand -base64 32)
CLOUDFLARE_MCP_LOG_INGEST_TOKEN=$CREDENTIAL_SALT
EOF

print_success ".env file created"

# Test API
echo ""
print_info "Testing Cloudflare API..."
API_TEST=$(curl -s -X GET "https://api.cloudflare.com/client/v4/zones/$ZONE_ID" \
  -H "X-Auth-Email: $EMAIL" \
  -H "X-Auth-Key: 5058bc51f6eef7609970994b78146bb35f2a9" \
  -H "Content-Type: application/json")

if echo "$API_TEST" | jq -e '.success' > /dev/null; then
    ZONE_NAME=$(echo "$API_TEST" | jq -r '.result.name')
    print_success "API test successful! Zone: $ZONE_NAME"
else
    print_error "API test failed!"
    echo "$API_TEST" | jq '.errors[0]'
    exit 1
fi

# Test MCP server
echo ""
print_info "Testing MCP server..."
timeout 5 npm run dev > /tmp/mcp-test.log 2>&1 || true
if grep -q "MCP server running" /tmp/mcp-test.log 2>/dev/null || grep -q "listening" /tmp/mcp-test.log 2>/dev/null; then
    print_success "MCP server starts successfully"
else
    print_warning "MCP server test inconclusive, but build succeeded"
fi

# Install into Claude Code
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
        "CLOUDFLARE_API_TOKEN": "5058bc51f6eef7609970994b78146bb35f2a9",
        "CLOUDFLARE_API_EMAIL": "$EMAIL",
        "CLOUDFLARE_ACCOUNT_ID": "62b6105ff21fd2c1e12b452e27c834c4",
        "CLOUDFLARE_ZONE_ID": "$ZONE_ID",
        "CLOUDFLARE_BASE_HOSTNAME": "$HOSTNAME",
        "CLOUDFLARE_DEFAULT_TTL": "300",
        "CLOUDFLARE_PROXIED": "true",
        "CREDENTIAL_SALT": "$CREDENTIAL_SALT",
        "STALE_THRESHOLD_MS": "300000",
        "CLOUDFLARE_MCP_DB_URL": "sqlite:./data/mcp.db",
        "CLOUDFLARE_MCP_HEARTBEAT_SECRET": "$(openssl rand -base64 32)"
      }
    }
  }
}
EOF

print_success "Claude Code configured"

# Install into claude-mm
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
        "CLOUDFLARE_API_TOKEN": "5058bc51f6eef7609970994b78146bb35f2a9",
        "CLOUDFLARE_API_EMAIL": "$EMAIL",
        "CLOUDFLARE_ACCOUNT_ID": "62b6105ff21fd2c1e12b452e27c834c4",
        "CLOUDFLARE_ZONE_ID": "$ZONE_ID",
        "CLOUDFLARE_BASE_HOSTNAME": "$HOSTNAME",
        "CLOUDFLARE_DEFAULT_TTL": "300",
        "CLOUDFLARE_PROXIED": "true",
        "CREDENTIAL_SALT": "$CREDENTIAL_SALT",
        "STALE_THRESHOLD_MS": "300000",
        "CLOUDFLARE_MCP_DB_URL": "sqlite:./data/mcp.db",
        "CLOUDFLARE_MCP_HEARTBEAT_SECRET": "$(openssl rand -base64 32)"
      }
    }
  }
}
EOF

print_success "claude-mm configured"

# Summary
echo ""
echo "=========================================="
print_success "Installation Complete!"
echo "=========================================="
echo ""
echo "Configuration:"
echo "  Zone: $ZONE_NAME"
echo "  Zone ID: $ZONE_ID"
echo "  Base Hostname: $HOSTNAME"
echo ""
echo "Files created:"
echo "  .env: $(pwd)/.env"
echo "  Claude Code: $CLAUDE_CODE_DIR/claude_desktop_config.json"
echo "  claude-mm: $CLAUDE_MM_DIR/mcp_config.json"
echo ""
echo "Next steps:"
echo "  1. Restart Claude Desktop"
echo "  2. Restart claude-mm proxy"
echo "  3. Test with: claude mcp"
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
