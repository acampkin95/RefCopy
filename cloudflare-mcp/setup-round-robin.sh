#!/bin/bash

# Setup dc.acdev.host Round-Robin Cluster

set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

print_success() { echo -e "${GREEN}[✓]${NC} $1"; }
print_info() { echo -e "${BLUE}[i]${NC} $1"; }

echo ""
echo "========================================"
echo "Setup dc.acdev.host Round-Robin Cluster"
echo "========================================"
echo ""

# Get inputs
read -p "Enter IP addresses (comma-separated): " IP_INPUT
read -p "TTL (default 300): " TTL_INPUT
read -p "Proxied? (yes/no, default yes): " PROXY_INPUT

# Parse inputs
TTL=${TTL_INPUT:-300}
PROXIED="true"
if [[ $PROXY_INPUT =~ ^[Nn] ]]; then
    PROXIED="false"
fi

# Parse IPs
IFS=',' read -ra IPS <<< "$IP_INPUT"

echo ""
print_info "Creating round-robin records for dc.acdev.host"
echo "  IPs: ${IPS[@]}"
echo "  TTL: $TTL"
echo "  Proxied: $PROXIED"
echo ""

# Create each DNS record
for IP in "${IPS[@]}"; do
    IP=$(echo $IP | tr -d ' ')  # Trim whitespace

    print_info "Creating record: dc.acdev.host → $IP"

    # Create DNS record
    RESPONSE=$(curl -s -X POST "https://api.cloudflare.com/client/v4/zones/737e447764c259bcd49bb1c9ee5e6131/dns_records" \
        -H "Authorization: Bearer SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx" \
        -H "Content-Type: application/json" \
        -d "{
            \"type\": \"A\",
            \"name\": \"dc.acdev.host\",
            \"content\": \"$IP\",
            \"ttl\": $TTL,
            \"proxied\": $PROXIED
        }")

    if echo "$RESPONSE" | jq -e '.success' > /dev/null; then
        RECORD_ID=$(echo "$RESPONSE" | jq -r '.result.id')
        print_success "Created: $IP (Record ID: $RECORD_ID)"
    else
        ERROR=$(echo "$RESPONSE" | jq -r '.errors[0].message // "Unknown error"')
        echo "❌ Failed to create $IP: $ERROR"
    fi
done

echo ""
echo "========================================"
print_success "Round-Robin Setup Complete!"
echo "========================================"
echo ""
echo "DNS Records Created:"
for IP in "${IPS[@]}"; do
    IP=$(echo $IP | tr -d ' ')
    echo "  dc.acdev.host → $IP"
done
echo ""
echo "Cloudflare will automatically rotate between these IPs."
echo ""
