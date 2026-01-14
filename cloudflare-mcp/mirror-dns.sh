#!/bin/bash

# Mirror DNS records from one hostname to another

set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m'

print_success() { echo -e "${GREEN}[✓]${NC} $1"; }
print_info() { echo -e "${BLUE}[i]${NC} $1"; }
print_error() { echo -e "${RED}[✗]${NC} $1"; }

ZONE_ID="737e447764c259bcd49bb1c9ee5e6131"
API_TOKEN="SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx"

echo ""
echo "========================================"
echo "Mirror DNS Records"
echo "========================================"
echo ""

# Get source and target hostnames
read -p "Source hostname (to mirror FROM): " SOURCE_HOST
read -p "Target hostname (to mirror TO): " TARGET_HOST

# Get TTL
read -p "TTL (default 300): " TTL_INPUT
TTL=${TTL_INPUT:-300}

# Get proxy setting
read -p "Proxied? (yes/no, default yes): " PROXY_INPUT
PROXIED="true"
if [[ $PROXY_INPUT =~ ^[Nn] ]]; then
    PROXIED="false"
fi

echo ""
print_info "Mirroring: $SOURCE_HOST → $TARGET_HOST"
echo "  TTL: $TTL"
echo "  Proxied: $PROXIED"
echo ""

# Get source records
print_info "Fetching source records..."
RESPONSE=$(curl -s -H "Authorization: Bearer $API_TOKEN" \
  "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records?name=$SOURCE_HOST")

if ! echo "$RESPONSE" | jq -e '.success' > /dev/null; then
    print_error "Failed to fetch source records"
    ERROR=$(echo "$RESPONSE" | jq -r '.errors[0].message // "Unknown error"')
    echo "Error: $ERROR"
    exit 1
fi

# Extract records
RECORD_COUNT=$(echo "$RESPONSE" | jq '.result | length')
print_success "Found $RECORD_COUNT record(s)"

if [ "$RECORD_COUNT" -eq 0 ]; then
    print_error "No records found for $SOURCE_HOST"
    exit 1
fi

# Display source records
echo ""
print_info "Source records:"
echo "$RESPONSE" | jq -r '.result[] | "  \(.type) \(.content) (TTL: \(.ttl), Proxied: \(.proxied))"'

# Create target records
echo ""
print_info "Creating target records..."
for i in $(seq 0 $((RECORD_COUNT - 1))); do
    TYPE=$(echo "$RESPONSE" | jq -r ".result[$i].type")
    CONTENT=$(echo "$RESPONSE" | jq -r ".result[$i].content")

    print_info "Creating: $TARGET_HOST → $CONTENT"

    CREATE_RESPONSE=$(curl -s -X POST "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records" \
        -H "Authorization: Bearer $API_TOKEN" \
        -H "Content-Type: application/json" \
        -d "{
            \"type\": \"$TYPE\",
            \"name\": \"$TARGET_HOST\",
            \"content\": \"$CONTENT\",
            \"ttl\": $TTL,
            \"proxied\": $PROXIED
        }")

    if echo "$CREATE_RESPONSE" | jq -e '.success' > /dev/null; then
        RECORD_ID=$(echo "$CREATE_RESPONSE" | jq -r '.result.id')
        print_success "Created (Record ID: $RECORD_ID)"
    else
        ERROR=$(echo "$CREATE_RESPONSE" | jq -r '.errors[0].message // "Unknown error"')
        print_error "Failed: $ERROR"
    fi
done

echo ""
echo "========================================"
print_success "Mirror Complete!"
echo "========================================"
echo ""
echo "Source: $SOURCE_HOST"
echo "Target: $TARGET_HOST"
echo ""
echo "DNS will resolve $TARGET_HOST to the same IPs as $SOURCE_HOST"
echo "with automatic round-robin rotation."
echo ""
