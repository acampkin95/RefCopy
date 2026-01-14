#!/usr/bin/env node

// Create DNS records using the MCP server

import { spawn } from 'child_process';
import { readFileSync } from 'fs';

const ZONE_ID = '737e447764c259bcd49bb1c9ee5e6131';
const API_TOKEN = 'SaoOT3SXGC-VSyIddkFgtQL_lZa5R-cyDh3sZywx';

async function createDnsRecord(name, ip, ttl = 300, proxied = true) {
    const response = await fetch(`https://api.cloudflare.com/client/v4/zones/${ZONE_ID}/dns_records`, {
        method: 'POST',
        headers: {
            'Authorization': `Bearer ${API_TOKEN}`,
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            type: 'A',
            name: name,
            content: ip,
            ttl: ttl,
            proxied: proxied
        })
    });

    const data = await response.json();
    return data;
}

async function main() {
    // Configuration
    const RECORD_NAME = 'dc.acdev.host';
    const IPS = process.argv.slice(2);

    if (IPS.length === 0) {
        console.error('Usage: node create-dns-via-mcp.js <IP1> [IP2] [IP3] ...');
        console.error('Example: node create-dns-via-mcp.js 192.168.1.10 192.168.1.11 192.168.1.12');
        process.exit(1);
    }

    console.log('\n========================================');
    console.log('Creating Round-Robin DNS Records');
    console.log('========================================\n');
    console.log(`Name: ${RECORD_NAME}`);
    console.log(`IPs: ${IPS.join(', ')}`);
    console.log('');

    for (const ip of IPS) {
        console.log(`Creating: ${RECORD_NAME} → ${ip}`);
        try {
            const result = await createDnsRecord(RECORD_NAME, ip.trim());
            if (result.success) {
                console.log(`  ✅ Success (Record ID: ${result.result.id})\n`);
            } else {
                console.log(`  ❌ Failed: ${result.errors[0].message}\n`);
            }
        } catch (error) {
            console.log(`  ❌ Error: ${error.message}\n`);
        }
    }

    console.log('========================================');
    console.log('Round-Robin Setup Complete!');
    console.log('========================================\n');
}

main();
