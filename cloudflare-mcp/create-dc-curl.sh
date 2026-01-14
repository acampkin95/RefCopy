#!/bin/bash

# Manual curl-based DNS creation for dc.acdev.host
# Use if API authentication works better with curl

ZONE_ID="737e447764c259bcd49bb1c9ee5e6131"
API_TOKEN="SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx"

echo "Creating dc.acdev.host DNS records..."
echo ""

# IP addresses
IPS=("100.118.170.115" "100.86.129.15" "100.75.13.46")

for IP in "${IPS[@]}"; do
    echo "Creating record: dc.acdev.host → $IP"

    curl -X POST "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records" \
        -H "Authorization: Bearer $API_TOKEN" \
        -H "Content-Type: application/json" \
        -d "{
            \"type\": \"A\",
            \"name\": \"dc.acdev.host\",
            \"content\": \"$IP\",
            \"ttl\": 300,
            \"proxied\": true
        }" \
        2>/dev/null | jq -r 'if .success then "  ✅ Success (ID: \(.result.id))" else "  ❌ Failed: \(.errors[0].message)" end'

    echo ""
done

echo "Done!"
