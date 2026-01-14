#!/bin/bash

echo "Testing Cloudflare API Credentials"
echo "=================================="
echo ""

API_KEY="5058bc51f6eef7609970994b78146bb35f2a9"
ACCOUNT_ID="62b6105ff21fd2c1e12b452e27c834c4"

echo "Test 1: API Token with Bearer (most common)"
echo "--------------------------------------------"
curl -s -H "Authorization: Bearer $API_KEY" \
  "https://api.cloudflare.com/client/v4/zones?per_page=1" | jq '{success: .success, error: (.errors[0].message // "none")}'

echo ""
echo "Test 2: API Token without Bearer"
echo "--------------------------------"
curl -s -H "Authorization: $API_KEY" \
  "https://api.cloudflare.com/client/v4/zones?per_page=1" | jq '{success: .success, error: (.errors[0].message // "none")}'

echo ""
echo "Test 3: API Key format (requires email)"
echo "---------------------------------------"
echo "This test requires your Cloudflare account email."
echo "If you want to test this, set CLOUDFLARE_EMAIL environment variable."

echo ""
echo "Test 4: Verify token format"
echo "---------------------------"
echo "Token length: ${#API_KEY} characters"
echo "Expected length for API Token: 40+ characters"
echo "Expected length for API Key: 37 characters"

if [ ${#API_KEY} -eq 37 ]; then
  echo "⚠️  This looks like an API Key (37 chars), not an API Token"
elif [ ${#API_KEY} -ge 40 ]; then
  echo "✅ This looks like an API Token"
else
  echo "⚠️  Unusual token length"
fi

echo ""
echo "=================================="
echo "Next steps:"
echo "1. Check which test succeeded above"
echo "2. If Test 1 succeeded, you have a valid API Token"
echo "3. If none succeeded, please regenerate your credentials"
echo "=================================="
