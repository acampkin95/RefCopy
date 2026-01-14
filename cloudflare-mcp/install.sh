#!/bin/bash

# =============================================================================
# Cloudflare MCP - Standalone Installation Script
# =============================================================================
# This script provides multiple installation options:
# 1. Quick Setup (with minimal prompts)
# 2. Full Setup (with all configuration options)
# 3. Docker Setup (containerized deployment)
# 4. Development Setup (for testing)
#
# Usage: curl -fsSL https://raw.githubusercontent.com/yourusername/cloudflare-mcp/main/install.sh | bash
#        OR: bash install.sh
# =============================================================================

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Configuration
APP_NAME="cloudflare-mcp"
INSTALL_DIR="/opt/cloudflare-mcp"
SERVICE_USER="mcp-agent"
DEFAULT_PORT=3003
LOG_DIR="/var/log/cloudflare-mcp"
DATA_DIR="/var/lib/cloudflare-mcp"

# =============================================================================
# Utility Functions
# =============================================================================

print_banner() {
    echo -e "${CYAN}"
    cat <<'EOF'
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║       ____        _                 ____ _                 ║
║      / ___|__ _ _| | ___  ___ _ __ / ___| | __ _ ___ ___   ║
║     | |  _/ _` | | |/ _ \/ __| '_ \\___ \| |/ _` / __/ __|  ║
║     | |_| | (_| | | |  __/\__ \ | | |___) | | (_| \__ \__ \ ║
║      \____|\__, |_|_|\___||___/_| |_|____/|_|\__,_|___/___/ ║
║             |_|                                             ║
║                                                              ║
║              Mesh Heartbeat & DNS Relay Agent               ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
EOF
    echo -e "${NC}"
    echo ""
}

print_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
print_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
print_error() { echo -e "${RED}[ERROR]${NC} $1"; }
print_warning() { echo -e "${YELLOW}[WARNING]${NC} $1"; }
print_step() { echo -e "${PURPLE}[STEP]${NC} $1"; }

# Check if running as root
check_root() {
    if [ "$EUID" -ne 0 ]; then
        print_error "This script must be run as root"
        echo "Please run: sudo $0"
        exit 1
    fi
}

# Detect operating system
detect_os() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        OS=$NAME
        VER=$VERSION_ID
    else
        print_error "Cannot detect operating system"
        exit 1
    fi
}

# Check system requirements
check_requirements() {
    print_step "Checking system requirements..."

    # Check Node.js
    if ! command -v node &> /dev/null; then
        print_error "Node.js is not installed"
        echo "Please install Node.js 18+ first:"
        echo "  curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -"
        echo "  sudo apt-get install -y nodejs"
        exit 1
    fi

    NODE_VERSION=$(node -v | cut -d'v' -f2 | cut -d'.' -f1)
    if [ "$NODE_VERSION" -lt 18 ]; then
        print_error "Node.js version must be 18 or higher. Current: $(node -v)"
        exit 1
    fi

    # Check npm
    if ! command -v npm &> /dev/null; then
        print_error "npm is not installed"
        exit 1
    fi

    # Check PM2
    if ! command -v pm2 &> /dev/null; then
        print_warning "PM2 not found. Installing PM2..."
        npm install -g pm2
    fi

    print_success "All requirements satisfied"
}

# Create service user
create_service_user() {
    print_step "Creating service user: $SERVICE_USER"

    if id "$SERVICE_USER" &>/dev/null; then
        print_warning "User $SERVICE_USER already exists"
    else
        useradd --system --home-dir "$INSTALL_DIR" --shell /bin/false "$SERVICE_USER"
        print_success "User $SERVICE_USER created"
    fi
}

# Create necessary directories
create_directories() {
    print_step "Creating directory structure..."

    mkdir -p "$INSTALL_DIR"
    mkdir -p "$LOG_DIR"
    mkdir -p "$DATA_DIR"
    mkdir -p "/etc/cloudflare-mcp"

    print_success "Directories created"
}

# Build the application
build_application() {
    print_step "Building application..."

    if [ ! -f "package.json" ]; then
        print_error "package.json not found. Are you in the correct directory?"
        exit 1
    fi

    # Install dependencies
    npm ci --only=production

    # Build TypeScript
    npm run build

    print_success "Application built successfully"
}

# Configure the application
configure_application() {
    print_step "Configuring application..."

    # Create environment file if it doesn't exist
    if [ ! -f "/etc/cloudflare-mcp/cloudflare-mcp.env" ]; then
        cp .env.example "/etc/cloudflare-mcp/cloudflare-mcp.env"
        print_success "Created environment file: /etc/cloudflare-mcp/cloudflare-mcp.env"
        print_warning "Please edit the environment file with your configuration"
        echo ""
    fi

    # Set proper permissions
    chown -R "$SERVICE_USER:$SERVICE_USER" "$INSTALL_DIR"
    chown -R "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR"
    chown -R "$SERVICE_USER:$SERVICE_USER" "$LOG_DIR"
    chown "$SERVICE_USER:$SERVICE_USER" "/etc/cloudflare-mcp"

    chmod 750 "$INSTALL_DIR"
    chmod 750 "$DATA_DIR"
    chmod 750 "$LOG_DIR"
    chmod 640 "/etc/cloudflare-mcp/cloudflare-mcp.env"

    print_success "Configuration complete"
}

# Install systemd service
install_systemd_service() {
    print_step "Installing systemd service..."

    if [ -f "systemd/cloudflare-mcp.service" ]; then
        cp systemd/cloudflare-mcp.service /etc/systemd/system/
        systemctl daemon-reload
        systemctl enable cloudflare-mcp.service
        print_success "Systemd service installed"
    else
        print_warning "Systemd service file not found"
    fi
}

# Install PM2 ecosystem
install_pm2_ecosystem() {
    print_step "Installing PM2 ecosystem configuration..."

    if [ -f "ecosystem.config.js" ]; then
        cp ecosystem.config.js "$INSTALL_DIR/"
        chown "$SERVICE_USER:$SERVICE_USER" "$INSTALL_DIR/ecosystem.config.js"
        print_success "PM2 ecosystem configuration installed"
    else
        print_warning "PM2 ecosystem config not found"
    fi
}

# Interactive configuration
interactive_config() {
    echo ""
    print_step "Interactive Configuration"
    echo ""

    # Cloudflare credentials
    echo -e "${YELLOW}Cloudflare API Configuration${NC}"
    echo "You need your Cloudflare API credentials"
    echo ""

    read -p "Enter your Cloudflare API Token: " API_TOKEN
    read -p "Enter your Cloudflare Account ID: " ACCOUNT_ID
    read -p "Enter your Cloudflare Zone ID: " ZONE_ID
    read -p "Enter your Base Hostname (e.g., example.com): " BASE_HOSTNAME

    if [ -z "$API_TOKEN" ] || [ -z "$ACCOUNT_ID" ] || [ -z "$ZONE_ID" ] || [ -z "$BASE_HOSTNAME" ]; then
        print_error "All fields are required!"
        exit 1
    fi

    # Generate random secrets
    HEARTBEAT_SECRET=$(openssl rand -base64 32)
    ADMIN_TOKEN=$(openssl rand -base64 32)

    # Update environment file
    print_info "Updating configuration file..."

    cat > "/etc/cloudflare-mcp/cloudflare-mcp.env" <<EOF
# =============================================================================
# Cloudflare MCP Configuration
# =============================================================================

# Cloudflare API
CLOUDFLARE_API_TOKEN=$API_TOKEN
CLOUDFLARE_ACCOUNT_ID=$ACCOUNT_ID
CLOUDFLARE_ZONE_ID=$ZONE_ID
CLOUDFLARE_BASE_HOSTNAME=$BASE_HOSTNAME

# Database
CLOUDFLARE_MCP_DB_URL=postgresql://cloudflare_mcp:secure_password@localhost:5432/cloudflare_mcp
CLOUDFLARE_MCP_DB_SSL_MODE=allow

# Security
CLOUDFLARE_MCP_HEARTBEAT_SECRET=$HEARTBEAT_SECRET
CLOUDFLARE_MCP_ADMIN_TOKEN=$ADMIN_TOKEN

# Server
CLOUDFLARE_MCP_HOST=0.0.0.0
CLOUDFLARE_MCP_PORT=$DEFAULT_PORT

# Heartbeat
CLOUDFLARE_MCP_HEARTBEAT_MS=60000
CLOUDFLARE_MCP_STALE_MS=300000

# Logging
CLOUDFLARE_MCP_LOG_INGEST_TOKEN=$ADMIN_TOKEN
CLOUDFLARE_MCP_LOG_DB=$DATA_DIR/panel-logs.db
CLOUDFLARE_MCP_LOG_RETENTION_DAYS=14
EOF

    chown "$SERVICE_USER:$SERVICE_USER" "/etc/cloudflare-mcp/cloudflare-mcp.env"
    chmod 640 "/etc/cloudflare-mcp/cloudflare-mcp.env"

    print_success "Configuration updated"
}

# Start services
start_services() {
    print_step "Starting services..."

    # Start with PM2 (recommended for production)
    if command -v pm2 &> /dev/null; then
        cd "$INSTALL_DIR"
        sudo -u "$SERVICE_USER" pm2 start ecosystem.config.js
        sudo -u "$SERVICE_USER" pm2 save
        sudo -u "$SERVICE_USER" pm2 startup systemd -u "$SERVICE_USER" --hp /opt/cloudflare-mcp
        print_success "PM2 service started"
    fi

    # Alternative: Start with systemd
    # systemctl start cloudflare-mcp.service
    # systemctl status cloudflare-mcp.service
}

# Display status
show_status() {
    echo ""
    echo "=========================================="
    print_success "Installation Complete!"
    echo "=========================================="
    echo ""
    echo -e "${GREEN}Service Information:${NC}"
    echo "  Name: $APP_NAME"
    echo "  Install Directory: $INSTALL_DIR"
    echo "  Configuration: /etc/cloudflare-mcp/cloudflare-mcp.env"
    echo "  Log Directory: $LOG_DIR"
    echo "  Data Directory: $DATA_DIR"
    echo ""

    if command -v pm2 &> /dev/null; then
        echo -e "${GREEN}PM2 Commands:${NC}"
        echo "  Status: sudo -u $SERVICE_USER pm2 status"
        echo "  Logs: sudo -u $SERVICE_USER pm2 logs"
        echo "  Restart: sudo -u $SERVICE_USER pm2 restart $APP_NAME"
        echo "  Stop: sudo -u $SERVICE_USER pm2 stop $APP_NAME"
        echo ""
    fi

    if command -v systemctl &> /dev/null; then
        echo -e "${GREEN}Systemd Commands:${NC}"
        echo "  Status: systemctl status cloudflare-mcp.service"
        echo "  Logs: journalctl -u cloudflare-mcp.service -f"
        echo "  Restart: systemctl restart cloudflare-mcp.service"
        echo ""
    fi

    echo -e "${YELLOW}Next Steps:${NC}"
    echo "  1. Review and update configuration in /etc/cloudflare-mcp/cloudflare-mcp.env"
    echo "  2. Test the service: curl http://localhost:$DEFAULT_PORT/healthz"
    echo "  3. Check logs for any errors"
    echo "  4. Configure your Cloudflare DNS settings"
    echo ""

    # Show service status if running
    if command -v pm2 &> /dev/null; then
        sudo -u "$SERVICE_USER" pm2 list | grep -E "(cloudflare-mcp|online|idle)"
    fi
}

# =============================================================================
# Installation Options
# =============================================================================

install_quick() {
    print_info "Quick Installation Mode"
    echo ""
    echo "This will install with basic configuration."
    echo "You can configure it later by editing /etc/cloudflare-mcp/cloudflare-mcp.env"
    echo ""

    check_root
    detect_os
    check_requirements
    create_service_user
    create_directories

    # Copy files
    cp -r . "$INSTALL_DIR/"
    cd "$INSTALL_DIR"

    build_application
    configure_application

    # Don't run interactive config, just use example
    print_warning "Using default configuration. Please update /etc/cloudflare-mcp/cloudflare-mcp.env"

    start_services
    show_status
}

install_full() {
    print_info "Full Installation Mode"
    echo ""
    echo "This will install with interactive configuration."
    echo ""

    check_root
    detect_os
    check_requirements
    create_service_user
    create_directories

    # Copy files
    cp -r . "$INSTALL_DIR/"
    cd "$INSTALL_DIR"

    build_application
    configure_application
    interactive_config
    install_systemd_service
    install_pm2_ecosystem

    start_services
    show_status
}

install_docker() {
    print_info "Docker Installation Mode"
    echo ""
    echo "This will build and run Cloudflare MCP in a Docker container."
    echo ""

    if ! command -v docker &> /dev/null; then
        print_error "Docker is not installed"
        echo "Please install Docker first: https://docs.docker.com/get-docker/"
        exit 1
    fi

    # Check if Dockerfile exists
    if [ ! -f "Dockerfile" ]; then
        print_error "Dockerfile not found"
        exit 1
    fi

    # Build image
    docker build -t cloudflare-mcp:latest .

    # Run container
    print_info "Starting container..."
    docker run -d \
        --name cloudflare-mcp \
        --restart unless-stopped \
        -p 3003:3003 \
        -v /etc/cloudflare-mcp:/etc/cloudflare-mcp \
        -v /var/log/cloudflare-mcp:/var/log/cloudflare-mcp \
        -v /var/lib/cloudflare-mcp:/var/lib/cloudflare-mcp \
        cloudflare-mcp:latest

    print_success "Docker container started"
    echo ""
    echo "Docker Commands:"
    echo "  Logs: docker logs -f cloudflare-mcp"
    echo "  Stop: docker stop cloudflare-mcp"
    echo "  Remove: docker rm -f cloudflare-mcp"
    echo ""
}

install_dev() {
    print_info "Development Installation Mode"
    echo ""
    echo "This will install in development mode (no service setup)."
    echo ""

    if [ ! -d ".git" ]; then
        print_error "Not a git repository. Cannot install in development mode."
        exit 1
    fi

    npm install
    npm run build

    print_success "Development installation complete"
    echo ""
    echo "Commands:"
    echo "  Run: npm start"
    echo "  Test: npm test"
    echo "  Dev: npm run dev"
    echo ""
}

# =============================================================================
# Main Menu
# =============================================================================

show_menu() {
    echo "Please select an installation option:"
    echo ""
    echo "  1) Quick Install (basic configuration)"
    echo "  2) Full Install (with interactive configuration)"
    echo "  3) Docker Install (containerized)"
    echo "  4) Development Install (for testing)"
    echo "  5) Exit"
    echo ""
    read -p "Enter your choice [1-5]: " choice

    case $choice in
        1) install_quick ;;
        2) install_full ;;
        3) install_docker ;;
        4) install_dev ;;
        5) exit 0 ;;
        *) print_error "Invalid choice"; show_menu ;;
    esac
}

# =============================================================================
# Main Execution
# =============================================================================

main() {
    print_banner

    # Check for command-line arguments
    if [ "$1" == "--quick" ] || [ "$1" == "-q" ]; then
        install_quick
    elif [ "$1" == "--full" ] || [ "$1" == "-f" ]; then
        install_full
    elif [ "$1" == "--docker" ] || [ "$1" == "-d" ]; then
        install_docker
    elif [ "$1" == "--dev" ]; then
        install_dev
    else
        # Interactive mode
        show_menu
    fi
}

# Run main function
main "$@"
