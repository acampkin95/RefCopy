#!/bin/bash

echo "=============================================="
echo "Cloudflare API Key Test"
echo "=============================================="
echo ""
echo "Testing with API Key: 5058bc51f6eef7609970994b78146bb35f2a9"
echo "Account ID: 62b6105ff21fd2c1e12b452e27c834c4"
echo ""

# Prompt for email
read -p "Enter your Cloudflare account email: " EMAIL

if [ -z "$EMAIL" ]; then
    echo "❌ Email is required for API Key authentication"
    exit 1
fi

echo ""
echo "Testing API access with email: $EMAIL"
echo "--------------------------------------------"

# Test with API key format
curl -s -X GET "https://api.cloudflare.com/client/v4/zones?per_page=5" \
  -H "X-Auth-Email: $EMAIL" \
  -H "X-Auth-Key: 5058bc51f6eef7609970994b78146bb35f2a9" \
  -H "Content-Type: application/json" | jq -r '
if .success then
  "✅ SUCCESS! API Key is valid"
  else
  "❌ FAILED: " + (.errors[0].message // "Unknown error")
end'

echo ""
echo "--------------------------------------------"

# Test listing zones
echo "Testing zone listing..."
ZONES=$(curl -s -X GET "https://api.cloudflare.com/client/v4/zones?per_page=5" \
  -H "X-Auth-Email: $EMAIL" \
  -H "X-Auth-Key: 5058bc51f6eef7609970994b78146bb35f2a9" \
  -H "Content-Type: application/json")

if echo "$ZONES" | jq -e '.success' > /dev/null; then
  echo "✅ Zone listing successful!"
  echo ""
  echo "Your zones:"
  echo "$ZONES" | jq -r '.result[] | "  - \(.name) (Zone ID: \(.id))"'
  echo ""
  echo "Copy the Zone ID and Domain name for the next step."
else
  echo "❌ Zone listing failed"
  echo "$ZONES" | jq '.errors[0]'
fi

echo ""
echo "=============================================="
