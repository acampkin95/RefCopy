#!/bin/bash

# Create dc.acdev.host records mirroring db01.acdev.host

set -e

ZONE_ID="737e447764c259bcd49bb1c9ee5e6131"
API_TOKEN="SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx"
RECORD_NAME="dc.acdev.host"
TTL="300"
PROXIED="true"

echo ""
echo "========================================"
echo "Create dc.acdev.host Round-Robin Cluster"
echo "========================================"
echo ""

# Check if IPs provided
if [ $# -eq 0 ]; then
    echo "Usage: $0 <IP1> [IP2] [IP3] ..."
    echo ""
    echo "Example: $0 192.168.1.10 192.168.1.11 192.168.1.12"
    echo ""
    echo "This will create round-robin DNS records for dc.acdev.host"
    echo "pointing to the specified IP addresses."
    exit 1
fi

echo "Creating records for: $RECORD_NAME"
echo "IPs: $@"
echo "TTL: $TTL"
echo "Proxied: $PROXIED"
echo ""

# Create each record
for IP in "$@"; do
    echo -n "Creating: $RECORD_NAME → $IP ... "

    RESPONSE=$(curl -s -X POST "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records" \
        -H "Authorization: Bearer $API_TOKEN" \
        -H "Content-Type: application/json" \
        -d "{
            \"type\": \"A\",
            \"name\": \"$RECORD_NAME\",
            \"content\": \"$IP\",
            \"ttl\": $TTL,
            \"proxied\": $PROXIED
        }" 2>&1)

    if echo "$RESPONSE" | jq -e '.success' > /dev/null 2>&1; then
        RECORD_ID=$(echo "$RESPONSE" | jq -r '.result.id' 2>/dev/null)
        echo "✅ (ID: $RECORD_ID)"
    else
        ERROR=$(echo "$RESPONSE" | jq -r '.errors[0].message // "Unknown error"' 2>/dev/null || echo "API Error")
        echo "❌ ($ERROR)"
    fi
done

echo ""
echo "========================================"
echo "Round-Robin Setup Complete!"
echo "========================================"
echo ""
echo "Records created for: $RECORD_NAME"
for IP in "$@"; do
    echo "  $RECORD_NAME → $IP"
done
echo ""
echo "Cloudflare will automatically rotate between these IPs."
echo ""
