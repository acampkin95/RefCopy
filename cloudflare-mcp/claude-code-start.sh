#!/bin/bash

# Cloudflare MCP Server Startup Script for Claude Code
# This script starts the Cloudflare MCP server for integration with Claude Code

set -e

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$SCRIPT_DIR"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')]${NC} $1"
}

error() {
    echo -e "${RED}[$(date +'%Y-%m-%d %H:%M:%S')] ERROR:${NC} $1" >&2
}

success() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')] SUCCESS:${NC} $1"
}

warning() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] WARNING:${NC} $1"
}

# Check if we're in the correct directory
if [ ! -f "$PROJECT_DIR/package.json" ]; then
    error "package.json not found. Please run this script from the cloudflare-mcp directory."
    exit 1
fi

# Check if Node.js is installed
if ! command -v node &> /dev/null; then
    error "Node.js is not installed. Please install Node.js 18.18.0 or later."
    exit 1
fi

# Check Node.js version
NODE_VERSION=$(node --version | sed 's/v//')
REQUIRED_VERSION="18.18.0"

if ! node -pe "require('semver').gte('$NODE_VERSION', '$REQUIRED_VERSION')" 2>/dev/null; then
    error "Node.js version $NODE_VERSION is too old. Required: $REQUIRED_VERSION or later."
    exit 1
fi

log "Starting Cloudflare MCP Server for Claude Code..."

# Change to project directory
cd "$PROJECT_DIR"

# Check if built files exist
if [ ! -d "dist" ] || [ ! -f "dist/index.js" ]; then
    log "Building TypeScript project..."
    npm run build
    if [ $? -ne 0 ]; then
        error "Build failed. Please check the TypeScript compilation errors."
        exit 1
    fi
fi

# Check if .env file exists
if [ ! -f ".env" ]; then
    warning ".env file not found. Creating from .env.example..."
    if [ -f ".env.example" ]; then
        cp .env.example .env
        warning "Please edit .env file with your configuration before starting the server."
    else
        error "No .env.example file found. Please create a .env file with your configuration."
        exit 1
    fi
fi

# Set environment for Claude Code integration
export NODE_ENV=production
export MCP_SERVER_NAME=cloudflare-mcp
export MCP_SERVER_VERSION=1.1.0

log "Environment: $NODE_ENV"
log "MCP Server: $MCP_SERVER_NAME v$MCP_SERVER_VERSION"
log "Project Directory: $PROJECT_DIR"

# Start the MCP server
success "Cloudflare MCP Server starting..."
exec node dist/index.js