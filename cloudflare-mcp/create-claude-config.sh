#!/bin/bash

echo "=========================================="
echo "Creating Claude Code Configuration"
echo "=========================================="
echo ""

# Create directory
mkdir -p ~/Library/Application\ Support/Claude

# Create config file
cat > ~/Library/Application\ Support/Claude/claude_desktop_config.json << 'EOF'
{
  "mcpServers": {
    "cloudflare-mcp": {
      "command": "node",
      "args": ["/Users/alex/Projects/Dev/Projects/Modules/RefCopy/cloudflare-mcp/dist/index.js"],
      "env": {
        "CLOUDFLARE_API_TOKEN": "SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx",
        "CLOUDFLARE_ACCOUNT_ID": "62b6105ff21fd2c1e12b452e27c834c4",
        "CLOUDFLARE_ZONE_ID": "SELECT_YOUR_ZONE",
        "CLOUDFLARE_BASE_HOSTNAME": "your-domain.com",
        "CLOUDFLARE_DEFAULT_TTL": "300",
        "CLOUDFLARE_PROXIED": "true",
        "CREDENTIAL_SALT": "CHANGE_THIS",
        "STALE_THRESHOLD_MS": "300000",
        "CLOUDFLARE_MCP_DB_URL": "sqlite:./data/mcp.db",
        "CLOUDFLARE_MCP_HEARTBEAT_SECRET": "CHANGE_THIS",
        "CLOUDFLARE_MCP_LOG_INGEST_TOKEN": "CHANGE_THIS"
      }
    }
  }
}
EOF

echo "✅ Claude Code configuration created!"
echo ""
echo "Location: ~/Library/Application Support/Claude/claude_desktop_config.json"
echo ""
echo "Next steps:"
echo "1. Edit the Zone ID and Base Hostname"
echo "2. Restart Claude Desktop"
echo "3. Test: claude mcp"
echo ""
