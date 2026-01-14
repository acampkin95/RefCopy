#!/bin/bash

# Cloudflare MCP Server - Automated Installation Script
# This script installs the Cloudflare MCP server into Claude Code and claude-mm

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running from correct directory
if [ ! -f "package.json" ] || [ ! -f "dist/index.js" ]; then
    print_error "Please run this script from the cloudflare-mcp project root directory"
    exit 1
fi

print_info "Cloudflare MCP Server Installation"
echo "===================================="
echo ""

# Check Node.js
print_info "Checking Node.js installation..."
if ! command -v node &> /dev/null; then
    print_error "Node.js is not installed. Please install Node.js 18.18+ first."
    exit 1
fi

NODE_VERSION=$(node --version | cut -d'v' -f2)
REQUIRED_VERSION="18.18.0"

if ! node -e "process.exit(require('semver').gte('$NODE_VERSION', '$REQUIRED_VERSION'))" 2>/dev/null; then
    print_warning "Node.js version $NODE_VERSION detected. Version 18.18.0+ required."
fi

print_success "Node.js $NODE_VERSION detected"

# Check if project is built
if [ ! -d "dist" ]; then
    print_info "Building project..."
    npm run build
    print_success "Project built successfully"
fi

# Prompt for configuration
echo ""
print_info "Configuration Setup"
echo "===================="
echo ""
echo "You'll need to provide the following information:"
echo ""

read -p "Cloudflare API Token: " CF_TOKEN
read -p "Cloudflare Account ID: " CF_ACCOUNT
read -p "Cloudflare Zone ID: " CF_ZONE
read -p "Base Hostname (e.g., example.com): " CF_HOSTNAME
read -p "Credential Salt (random string, press Enter to generate): " CREDENTIAL_SALT

# Generate random salt if not provided
if [ -z "$CREDENTIAL_SALT" ]; then
    CREDENTIAL_SALT=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-25)
    print_info "Generated credential salt: $CREDENTIAL_SALT"
fi

# Create .env file
print_info "Creating .env file..."
cat > .env << EOF
CLOUDFLARE_API_TOKEN=$CF_TOKEN
CLOUDFLARE_ACCOUNT_ID=$CF_ACCOUNT
CLOUDFLARE_ZONE_ID=$CF_ZONE
CLOUDFLARE_BASE_HOSTNAME=$CF_HOSTNAME
CLOUDFLARE_DEFAULT_TTL=300
CLOUDFLARE_PROXIED=true
CREDENTIAL_SALT=$CREDENTIAL_SALT
STALE_THRESHOLD_MS=300000
EOF

print_success ".env file created"

# Create Claude Code configuration
print_info "Creating Claude Code configuration..."

CLAUDE_CODE_CONFIG_DIR="$HOME/Library/Application Support/Claude"
CLAUDE_CODE_CONFIG_FILE="$CLAUDE_CODE_CONFIG_DIR/claude_desktop_config.json"

mkdir -p "$CLAUDE_CODE_CONFIG_DIR"

# Check if config exists and merge
if [ -f "$CLAUDE_CODE_CONFIG_FILE" ]; then
    print_warning "Existing Claude Code config found. Backing up..."
    cp "$CLAUDE_CODE_CONFIG_FILE" "$CLAUDE_CODE_CONFIG_FILE.backup.$(date +%Y%m%d_%H%M%S)"
fi

cat > "$CLAUDE_CODE_CONFIG_FILE" << EOF
{
  "mcpServers": {
    "cloudflare-mcp": {
      "command": "node",
      "args": [
        "$(pwd)/dist/index.js"
      ],
      "env": {
        "CLOUDFLARE_API_TOKEN": "$CF_TOKEN",
        "CLOUDFLARE_ACCOUNT_ID": "$CF_ACCOUNT",
        "CLOUDFLARE_ZONE_ID": "$CF_ZONE",
        "CLOUDFLARE_BASE_HOSTNAME": "$CF_HOSTNAME",
        "CLOUDFLARE_DEFAULT_TTL": "300",
        "CLOUDFLARE_PROXIED": "true",
        "CREDENTIAL_SALT": "$CREDENTIAL_SALT",
        "STALE_THRESHOLD_MS": "300000"
      }
    }
  }
}
EOF

print_success "Claude Code configuration created at: $CLAUDE_CODE_CONFIG_FILE"

# Create claude-mm configuration
print_info "Creating claude-mm configuration..."

CLAUDE_MM_CONFIG_DIR="$HOME/.config/claude-mm"
CLAUDE_MM_CONFIG_FILE="$CLAUDE_MM_CONFIG_DIR/mcp_config.json"

mkdir -p "$CLAUDE_MM_CONFIG_DIR"

if [ -f "$CLAUDE_MM_CONFIG_FILE" ]; then
    print_warning "Existing claude-mm config found. Backing up..."
    cp "$CLAUDE_MM_CONFIG_FILE" "$CLAUDE_MM_CONFIG_FILE.backup.$(date +%Y%m%d_%H%M%S)"
fi

cat > "$CLAUDE_MM_CONFIG_FILE" << EOF
{
  "mcpServers": {
    "cloudflare-mcp": {
      "command": "node",
      "args": [
        "$(pwd)/dist/index.js"
      ],
      "env": {
        "CLOUDFLARE_API_TOKEN": "$CF_TOKEN",
        "CLOUDFLARE_ACCOUNT_ID": "$CF_ACCOUNT",
        "CLOUDFLARE_ZONE_ID": "$CF_ZONE",
        "CLOUDFLARE_BASE_HOSTNAME": "$CF_HOSTNAME",
        "CLOUDFLARE_DEFAULT_TTL": "300",
        "CLOUDFLARE_PROXIED": "true",
        "CREDENTIAL_SALT": "$CREDENTIAL_SALT",
        "STALE_THRESHOLD_MS": "300000"
      }
    }
  }
}
EOF

print_success "claude-mm configuration created at: $CLAUDE_MM_CONFIG_FILE"

# Make installation script executable
chmod +x "$CLAUDE_MM_CONFIG_FILE"
chmod +x "$CLAUDE_CODE_CONFIG_FILE"

echo ""
print_success "Installation Complete!"
echo "======================="
echo ""
echo "Next steps:"
echo ""
echo "1. Restart Claude Desktop application"
echo "2. Restart claude-mm proxy"
echo ""
echo "To test the installation:"
echo "  claude mcp"
echo ""
echo "Configuration files:"
echo "  Claude Code: $CLAUDE_CODE_CONFIG_FILE"
echo "  claude-mm:   $CLAUDE_MM_CONFIG_FILE"
echo "  .env:        $(pwd)/.env"
echo ""
print_info "Available tools:"
echo "  - cloudflare.dns.list"
echo "  - cloudflare.dns.upsert"
echo "  - cloudflare.dns.delete"
echo "  - mesh.registry.list"
echo "  - mesh.registry.get"
echo "  - mesh.registry.authorize-mac"
echo "  - panel.snapshot"
echo "  - panel.logs.query"
echo ""
print_warning "Make sure to:"
echo "  1. Verify your Cloudflare API token has the correct permissions"
echo "  2. Test with a simple command before production use"
echo ""
