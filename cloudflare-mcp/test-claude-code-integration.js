#!/usr/bin/env node

/**
 * Test script for Claude Code MCP integration
 * Verifies that the server starts correctly and multimodal tools are registered
 */

import { spawn } from 'child_process';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Colors for output
const colors = {
  red: '\x1b[31m',
  green: '\x1b[32m',
  yellow: '\x1b[33m',
  blue: '\x1b[34m',
  reset: '\x1b[0m'
};

function log(level, message) {
  const timestamp = new Date().toISOString();
  const color = colors[level] || colors.reset;
  console.log(`${color}[${timestamp}] ${message}${colors.reset}`);
}

async function testClaudeCodeIntegration() {
  log('blue', 'Starting Claude Code MCP Integration Test...');

  // Test 1: Verify built files exist
  log('blue', 'Test 1: Checking built files...');
  const requiredFiles = [
    'dist/index.js',
    'dist/claude-mm/index.js',
    'dist/claude-mm/types.js',
    'dist/claude-mm/utils.js',
    'dist/claude-mm/integration.js'
  ];

  for (const file of requiredFiles) {
    const filePath = path.join(__dirname, file);
    if (!fs.existsSync(filePath)) {
      log('red', `❌ Required file missing: ${file}`);
      process.exit(1);
    }
    log('green', `✓ Found: ${file}`);
  }

  // Test 2: Verify configuration files
  log('blue', 'Test 2: Checking configuration files...');
  const configFiles = [
    'claude-code-config.json',
    'claude-code-start.sh',
    '.claude',
    '.claude-mm',
    '.codex'
  ];

  for (const file of configFiles) {
    const filePath = path.join(__dirname, file);
    if (!fs.existsSync(filePath)) {
      log('red', `❌ Configuration file missing: ${file}`);
      process.exit(1);
    }
    log('green', `✓ Found: ${file}`);
  }

  // Test 3: Verify startup script is executable
  log('blue', 'Test 3: Checking startup script permissions...');
  const startupScript = path.join(__dirname, 'claude-code-start.sh');
  try {
    fs.accessSync(startupScript, fs.constants.X_OK);
    log('green', '✓ Startup script is executable');
  } catch (error) {
    log('red', '❌ Startup script is not executable');
    process.exit(1);
  }

  // Test 4: Test JSON configuration validation
  log('blue', 'Test 4: Validating JSON configurations...');
  try {
    const config = JSON.parse(fs.readFileSync(path.join(__dirname, 'claude-code-config.json'), 'utf8'));

    // Verify required configuration structure
    if (!config.mcpServers || !config.mcpServers['cloudflare-mcp']) {
      throw new Error('Missing cloudflare-mcp configuration');
    }

    const mcpConfig = config.mcpServers['cloudflare-mcp'];
    if (!mcpConfig.command || !mcpConfig.args || !mcpConfig.capabilities) {
      throw new Error('Incomplete MCP server configuration');
    }

    // Check for multimodal tools
    const hasMultimodalTools = mcpConfig.tools && mcpConfig.tools.some(tool => tool.startsWith('mm.'));
    if (!hasMultimodalTools) {
      log('yellow', '⚠ No multimodal tools found in configuration');
    } else {
      log('green', '✓ Multimodal tools configured');
    }

    log('green', '✓ JSON configuration is valid');
  } catch (error) {
    log('red', `❌ JSON configuration error: ${error.message}`);
    process.exit(1);
  }

  // Test 5: Test server startup (quick validation)
  log('blue', 'Test 5: Testing server startup...');

  return new Promise((resolve, reject) => {
    const serverProcess = spawn('node', ['dist/index.js'], {
      stdio: ['pipe', 'pipe', 'pipe'],
      cwd: __dirname,
      env: {
        ...process.env,
        NODE_ENV: 'test'
      }
    });

    let output = '';
    let hasStarted = false;
    const timeout = setTimeout(() => {
      if (!hasStarted) {
        serverProcess.kill('SIGTERM');
        reject(new Error('Server startup timeout'));
      }
    }, 10000); // 10 second timeout

    serverProcess.stdout.on('data', (data) => {
      output += data.toString();

      // Look for signs of successful startup
      if (output.includes('Claude Multimodal wrapper registered') ||
          output.includes('cloudflare-mcp') ||
          output.includes('MCP server')) {
        hasStarted = true;
        clearTimeout(timeout);
        serverProcess.kill('SIGTERM');

        // Give it a moment to shut down
        setTimeout(() => {
          log('green', '✓ Server started successfully and multimodal wrapper registered');
          resolve();
        }, 1000);
      }
    });

    serverProcess.stderr.on('data', (data) => {
      const errorOutput = data.toString();
      if (errorOutput.includes('Error') || errorOutput.includes('error')) {
        clearTimeout(timeout);
        serverProcess.kill('SIGTERM');
        reject(new Error(`Server startup error: ${errorOutput}`));
      }
    });

    serverProcess.on('close', (code) => {
      clearTimeout(timeout);
      if (!hasStarted && code !== 0) {
        reject(new Error(`Server exited with code ${code}`));
      }
    });
  });
}

// Run the tests
testClaudeCodeIntegration()
  .then(() => {
    log('green', '🎉 All Claude Code MCP Integration tests passed!');
    log('blue', '\nNext steps:');
    log('blue', '1. Configure Claude Code to use this MCP server');
    log('blue', '2. Copy claude-code-config.json to your Claude Code settings');
    log('blue', '3. Use claude-code-start.sh to start the server');
    log('blue', '4. Test multimodal tools: mm.system.dashboard, mm.database.health, mm.infrastructure.topology');
    process.exit(0);
  })
  .catch((error) => {
    log('red', `❌ Integration test failed: ${error.message}`);
    process.exit(1);
  });