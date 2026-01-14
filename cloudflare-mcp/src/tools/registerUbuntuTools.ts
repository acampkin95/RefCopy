/**
 * Ubuntu Systems Administration MCP Tools
 * Comprehensive Ubuntu server management through SSH infrastructure
 */

import { z } from 'zod';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import type { UbuntuSystemsAdminService } from '../services/ubuntuSystemsAdminService.js';
import { logger } from '../utils/logger.js';

// Node name validation schema for Tailscale mesh infrastructure
const nodeNameSchema = z.enum(['acdev-vmi01', 'acdev-vmi02d', 'acdev-vmi03', 'acdev-vmi04', 'acdev-node01', 'acdev-node02']);

// Common schemas for Ubuntu administration
const serviceActionSchema = z.enum(['start', 'stop', 'restart', 'reload', 'enable', 'disable']);
const userActionSchema = z.enum(['create', 'delete', 'modify', 'lock', 'unlock']);
const packageActionSchema = z.enum(['install', 'remove', 'update', 'upgrade']);
const firewallActionSchema = z.enum(['enable', 'disable', 'allow', 'deny', 'delete']);

// Dependencies interface
export interface UbuntuToolDependencies {
  readonly ubuntuAdmin: UbuntuSystemsAdminService;
}

// Formatters for consistent output display
function formatSystemInfo(info: any): string {
  return `🖥️  **System Information: ${info.hostname}**

**Operating System**
• OS Version: ${info.osVersion}
• Kernel: ${info.kernelVersion}
• Architecture: ${info.architecture}
• Uptime: ${info.uptime}

**Hardware**
• CPU: ${info.cpuInfo.model} (${info.cpuInfo.cores} cores, ${info.cpuInfo.threads} threads)
• Frequency: ${info.cpuInfo.frequency}
• Memory: ${info.totalMemoryMb}MB total, ${info.availableMemoryMb}MB available (${info.memoryUsagePercent}% used)

**Load Average**
• 1min: ${info.loadAverage[0]}, 5min: ${info.loadAverage[1]}, 15min: ${info.loadAverage[2]}

**Disk Usage**
${info.diskUsage.map((disk: any) =>
  `• ${disk.filesystem}: ${disk.used}/${disk.size} (${disk.usePercent}) - ${disk.mountPoint}`
).join('\n')}

**Network Interfaces**
${info.networkInterfaces.map((iface: any) =>
  `• ${iface.interface}: ${iface.ip}/${iface.netmask} (${iface.state})${iface.mac ? ` - MAC: ${iface.mac}` : ''}`
).join('\n')}`;
}

function formatServiceStatus(services: any[]): string {
  const running = services.filter(s => s.status === 'active').length;
  const failed = services.filter(s => s.status === 'failed').length;
  const total = services.length;

  let output = `🔧 **Service Status Summary**
• Total Services: ${total}
• Running: ${running}
• Failed: ${failed}
• Other: ${total - running - failed}

`;

  if (failed > 0) {
    output += '**❌ Failed Services:**\n';
    output += services
      .filter(s => s.status === 'failed')
      .map(s => `• ${s.name}: ${s.description || 'No description'}`)
      .join('\n') + '\n\n';
  }

  output += '**🔧 All Services:**\n';
  output += services.map(service => {
    const statusIcon = service.status === 'active' ? '✅' :
                      service.status === 'failed' ? '❌' : '⚪';
    const enabledIcon = service.enabled ? '📋' : '📄';
    const runningIcon = service.running ? '▶️' : '⏹️';

    return `${statusIcon} ${enabledIcon} ${runningIcon} **${service.name}** - ${service.status}${service.pid ? ` (PID: ${service.pid})` : ''}`;
  }).join('\n');

  return output;
}

function formatProcesses(processes: any[]): string {
  let output = `⚙️  **Process Information** (Top ${processes.length} by CPU usage)

| PID | User | CPU% | Mem% | Memory | Status | Command |
|-----|------|------|------|--------|--------|---------|
`;

  processes.forEach(proc => {
    const memMB = proc.memoryMb.toFixed(1);
    const command = proc.command.length > 40 ? proc.command.substring(0, 40) + '...' : proc.command;
    output += `| ${proc.pid} | ${proc.user} | ${proc.cpuPercent.toFixed(1)}% | ${proc.memoryPercent.toFixed(1)}% | ${memMB}MB | ${proc.status} | ${command} |\n`;
  });

  return output;
}

function formatNetworkConnections(connections: any[]): string {
  let output = `🌐 **Network Connections** (${connections.length} total)

**Listening Ports:**
`;

  const listening = connections.filter(c => c.state === 'LISTEN');
  const tcpPorts = listening.filter(c => c.protocol.includes('tcp'));
  const udpPorts = listening.filter(c => c.protocol.includes('udp'));

  output += `TCP: ${tcpPorts.map(c => c.localPort).join(', ')}\n`;
  output += `UDP: ${udpPorts.map(c => c.localPort).join(', ')}\n\n`;

  output += '**Active Connections:**\n';
  output += '| Protocol | Local | Remote | State |\n|----------|-------|-----------|-------|\n';

  connections.slice(0, 20).forEach(conn => {
    const local = `${conn.localAddress}:${conn.localPort}`;
    const remote = conn.remoteAddress ? `${conn.remoteAddress}:${conn.remotePort}` : '*';
    output += `| ${conn.protocol.toUpperCase()} | ${local} | ${remote} | ${conn.state} |\n`;
  });

  return output;
}

function formatUserAccounts(users: any[]): string {
  let output = `👥 **User Accounts** (${users.length} accounts)

`;

  const regularUsers = users.filter(u => u.uid >= 1000);
  const systemUsers = users.filter(u => u.uid < 1000);

  if (regularUsers.length > 0) {
    output += '**Regular Users:**\n';
    regularUsers.forEach(user => {
      const lockIcon = user.locked ? '🔒' : '🔓';
      const sudoIcon = user.sudoAccess ? '👑' : '👤';
      output += `${lockIcon} ${sudoIcon} **${user.username}** (UID: ${user.uid}) - ${user.shell}\n`;
      output += `   Home: ${user.home}\n\n`;
    });
  }

  if (systemUsers.length > 0 && systemUsers.some(u => u.username === 'root')) {
    output += '**System Accounts:**\n';
    systemUsers.filter(u => u.username === 'root').forEach(user => {
      const lockIcon = user.locked ? '🔒' : '🔓';
      output += `${lockIcon} 👑 **${user.username}** (UID: ${user.uid}) - System Administrator\n`;
    });
  }

  return output;
}

function formatPackages(packages: any[], filter?: string): string {
  let output = `📦 **Package Information**`;
  if (filter) {
    output += ` (filtered: "${filter}")`;
  }
  output += ` (${packages.length} packages)

`;

  const installed = packages.filter(p => p.status === 'installed').length;
  const upgradable = packages.filter(p => p.status === 'upgradable').length;

  output += `• Installed: ${installed}\n`;
  if (upgradable > 0) {
    output += `• Upgradable: ${upgradable}\n`;
  }
  output += '\n**Packages:**\n';

  packages.slice(0, 50).forEach(pkg => {
    const statusIcon = pkg.status === 'installed' ? '✅' :
                       pkg.status === 'upgradable' ? '🔄' : '📦';
    output += `${statusIcon} **${pkg.name}** v${pkg.version}\n`;
    if (pkg.description) {
      output += `   ${pkg.description.substring(0, 80)}${pkg.description.length > 80 ? '...' : ''}\n`;
    }
    output += '\n';
  });

  return output;
}

function formatFirewallRules(rules: any[]): string {
  let output = `🛡️  **Firewall Rules** (${rules.length} rules)

| Rule | Action | Protocol | Target | Details |
|------|--------|----------|---------|---------|
`;

  rules.forEach(rule => {
    const actionIcon = rule.action === 'ALLOW' ? '✅' :
                       rule.action === 'DENY' ? '❌' : '🚫';
    output += `| [${rule.num}] | ${actionIcon} ${rule.action} | ${rule.protocol} | ${rule.target} | ${rule.port || 'Any'} |\n`;
  });

  return output;
}

function formatSystemMetrics(metrics: any): string {
  return `📊 **System Metrics: ${metrics.hostname}**
*Collected: ${metrics.timestamp.toISOString()}*

**CPU Performance**
• Usage: ${metrics.cpu.usage.toFixed(1)}%
• Load Average: ${metrics.cpu.loadAverage1.toFixed(2)} (1m), ${metrics.cpu.loadAverage5.toFixed(2)} (5m), ${metrics.cpu.loadAverage15.toFixed(2)} (15m)

**Memory Usage**
• Total: ${(metrics.memory.total / 1024).toFixed(1)}GB
• Used: ${(metrics.memory.used / 1024).toFixed(1)}GB (${metrics.memory.usage}%)
• Available: ${(metrics.memory.available / 1024).toFixed(1)}GB
• Swap: ${(metrics.memory.swap.used / 1024).toFixed(1)}GB/${(metrics.memory.swap.total / 1024).toFixed(1)}GB (${metrics.memory.swap.usage}%)`;
}

function formatSystemLogs(logs: string[], service?: string, lines?: number): string {
  let output = `📋 **System Logs**`;
  if (service) {
    output += ` (Service: ${service})`;
  }
  output += ` (${lines || logs.length} lines)

`;

  logs.forEach(log => {
    output += `${log}\n`;
  });

  return output;
}

function formatSecurityAudit(audit: any): string {
  let output = `🛡️  **Security Audit Report: ${audit.hostname}**
*Completed: ${audit.timestamp.toISOString()}*

## Summary
• Total Findings: ${audit.summary.total}
• Critical: ${audit.summary.critical} 🔴
• High: ${audit.summary.high} 🟠
• Medium: ${audit.summary.medium} 🟡
• Low: ${audit.summary.low} 🟢

## Security Scores
• Overall Security: ${audit.scores.overall}/100
• Services: ${audit.scores.services}/100
• Network: ${audit.scores.network}/100
• Packages: ${audit.scores.packages}/100
• Permissions: ${audit.scores.permissions}/100

`;

  if (audit.findings.length > 0) {
    output += '## Security Findings\n\n';

    // Group findings by category
    const categories = ['critical', 'high', 'medium', 'low'];

    categories.forEach(category => {
      const categoryFindings = audit.findings.filter((f: any) => f.category === category);
      if (categoryFindings.length > 0) {
        const icon = category === 'critical' ? '🔴' :
                     category === 'high' ? '🟠' :
                     category === 'medium' ? '🟡' : '🟢';

        output += `### ${icon} ${category.toUpperCase()} Issues\n\n`;

        categoryFindings.forEach((finding: any) => {
          output += `**${finding.title}**\n`;
          output += `${finding.description}\n\n`;
          if (finding.recommendation) {
            output += `*Recommendation: ${finding.recommendation}*\n\n`;
          }
          if (finding.affectedServices && finding.affectedServices.length > 0) {
            output += `*Affected Services: ${finding.affectedServices.join(', ')}*\n\n`;
          }
          if (finding.cveIds && finding.cveIds.length > 0) {
            output += `*CVE IDs: ${finding.cveIds.join(', ')}*\n\n`;
          }
          output += '---\n\n';
        });
      }
    });
  } else {
    output += '## ✅ No Security Issues Found\n\nAll security checks passed successfully.\n';
  }

  return output;
}

function formatSecurityHardening(result: any): string {
  let output = `🔐 **System Hardening Assessment**
Security Score: ${result.score}/100

`;

  const passed = result.checks.filter((c: any) => c.passed);
  const failed = result.checks.filter((c: any) => !c.passed);

  output += `## Summary\n`;
  output += `• Passed: ${passed.length}/${result.checks.length} checks\n`;
  output += `• Failed: ${failed.length}/${result.checks.length} checks\n\n`;

  if (failed.length > 0) {
    output += '## ❌ Failed Checks\n\n';
    failed.forEach((check: any) => {
      output += `**${check.name}**\n`;
      output += `${check.description}\n`;
      if (check.recommendation) {
        output += `*Recommendation: ${check.recommendation}*\n`;
      }
      output += '\n';
    });
  }

  if (passed.length > 0) {
    output += '## ✅ Passed Checks\n\n';
    passed.forEach((check: any) => {
      output += `• ${check.name}\n`;
    });
  }

  return output;
}

function formatVulnerabilityAssessment(result: any): string {
  let output = `🔍 **Package Vulnerability Assessment**

`;

  if (result.vulnerablePackages > 0) {
    output += `## ⚠️  Security Updates Required\n`;
    output += `• Vulnerable Packages: ${result.vulnerablePackages}\n`;
    output += `• Critical Vulnerabilities: ${result.criticalVulnerabilities}\n\n`;
  } else {
    output += `## ✅ No Known Vulnerabilities\n`;
    output += `All packages are up to date with security patches.\n\n`;
  }

  if (result.recommendations.length > 0) {
    output += '## Recommendations\n\n';
    result.recommendations.forEach((rec: string) => {
      output += `• ${rec}\n`;
    });
  }

  return output;
}

function formatComplianceValidation(result: any): string {
  return `📊 **Security Compliance Assessment**

## Compliance Scores
• **CIS Controls:** ${result.compliance.cis}/100
• **NIST Framework:** ${result.compliance.nist}/100
• **PCI DSS:** ${result.compliance.pci}/100

## Recommendations
${result.recommendations.length > 0 ?
  result.recommendations.map((rec: string) => `• ${rec}`).join('\n') :
  'All compliance checks passed successfully.'}`;
}

function formatNetworkInterfaces(interfaces: any[]): string {
  let output = `🌐 **Network Interfaces** (${interfaces.length} interfaces)

`;

  interfaces.forEach(iface => {
    const statusIcon = iface.state === 'up' ? '🟢' : '🔴';
    const typeIcon = iface.type === 'ethernet' ? '🔌' :
                     iface.type === 'wireless' ? '📶' :
                     iface.type === 'loopback' ? '🔄' :
                     iface.type === 'docker' ? '🐳' :
                     iface.type === 'tailscale' ? '🔗' :
                     iface.type === 'bridge' ? '🌉' : '🔌';

    output += `${statusIcon} ${typeIcon} **${iface.name}** (${iface.type})\n`;
    output += `   State: ${iface.state.toUpperCase()}\n`;
    output += `   MTU: ${iface.mtu}\n`;

    if (iface.macAddress) {
      output += `   MAC: ${iface.macAddress}\n`;
    }

    if (iface.ipAddresses.length > 0) {
      output += `   IP Addresses:\n`;
      iface.ipAddresses.forEach((ip: any) => {
        const familyIcon = ip.family === 'inet6' ? '6️⃣' : '4️⃣';
        output += `   ${familyIcon} ${ip.address}/${ip.netmask} (${ip.scope})\n`;
      });
    }

    const rxMB = (iface.rxBytes / 1024 / 1024).toFixed(1);
    const txMB = (iface.txBytes / 1024 / 1024).toFixed(1);
    output += `   Traffic: ⬇️ ${rxMB}MB (${iface.rxPackets} packets) | ⬆️ ${txMB}MB (${iface.txPackets} packets)\n\n`;
  });

  return output;
}

function formatPortMappings(mappings: any[]): string {
  let output = `🔀 **Port Mappings** (${mappings.length} mappings)

`;

  if (mappings.length === 0) {
    output += 'No port mappings configured.\n';
    return output;
  }

  output += '| External Port | Internal Host | Internal Port | Protocol | Status |\n';
  output += '|---------------|---------------|---------------|----------|--------|\n';

  mappings.forEach(mapping => {
    const statusIcon = mapping.enabled ? '✅' : '❌';
    const protocolIcon = mapping.protocol === 'tcp' ? '🔌' : '📡';

    output += `| ${mapping.externalPort} | ${mapping.internalHost} | ${mapping.internalPort} | ${protocolIcon} ${mapping.protocol.toUpperCase()} | ${statusIcon} |\n`;
  });

  return output;
}

function formatDockerNetworks(networks: any[]): string {
  let output = `🐳 **Docker Networks** (${networks.length} networks)

`;

  networks.forEach(network => {
    const scopeIcon = network.scope === 'global' ? '🌍' : '🏠';
    const driverIcon = network.driver === 'bridge' ? '🌉' :
                       network.driver === 'overlay' ? '☁️' :
                       network.driver === 'host' ? '🏠' : '🔧';

    output += `${scopeIcon} ${driverIcon} **${network.name}**\n`;
    output += `   ID: ${network.id.substring(0, 12)}...\n`;
    output += `   Driver: ${network.driver}\n`;
    output += `   Scope: ${network.scope}\n`;
    output += `   Internal: ${network.internal ? 'Yes' : 'No'}\n`;

    if (network.ipam.config.length > 0) {
      output += `   IPAM:\n`;
      network.ipam.config.forEach((config: any) => {
        output += `     Subnet: ${config.subnet}`;
        if (config.gateway) {
          output += ` (Gateway: ${config.gateway})`;
        }
        output += '\n';
      });
    }

    if (network.containers.length > 0) {
      output += `   Containers: ${network.containers.length}\n`;
      network.containers.slice(0, 3).forEach((container: any) => {
        output += `     • ${container.name}: ${container.ipv4Address}\n`;
      });
      if (network.containers.length > 3) {
        output += `     • ... and ${network.containers.length - 3} more\n`;
      }
    }

    output += '\n';
  });

  return output;
}

function formatTraefikConfiguration(config: any): string {
  const statusIcon = config.status === 'running' ? '🟢' :
                     config.status === 'stopped' ? '🔴' : '⚠️';

  let output = `${statusIcon} **Traefik Configuration**
Version: ${config.version}
Status: ${config.status.toUpperCase()}

`;

  if (config.dashboard.enabled) {
    output += `## Dashboard
🎛️ Dashboard: ${config.dashboard.enabled ? 'Enabled' : 'Disabled'}`;
    if (config.dashboard.url) {
      output += ` (${config.dashboard.url})`;
    }
    output += '\n\n';
  }

  if (config.entrypoints.length > 0) {
    output += '## Entry Points\n';
    config.entrypoints.forEach((ep: any) => {
      const protocolIcon = ep.protocol === 'https' ? '🔒' :
                           ep.protocol === 'http' ? '🌐' : '🔌';
      output += `${protocolIcon} **${ep.name}**: ${ep.address} (${ep.protocol.toUpperCase()})\n`;
    });
    output += '\n';
  }

  if (config.routers.length > 0) {
    output += '## Routers\n';
    config.routers.forEach((router: any) => {
      const tlsIcon = router.tls ? '🔒' : '🌐';
      output += `${tlsIcon} **${router.name}**\n`;
      output += `   Rule: ${router.rule}\n`;
      output += `   Service: ${router.service}\n`;
      if (router.middlewares.length > 0) {
        output += `   Middlewares: ${router.middlewares.join(', ')}\n`;
      }
      output += '\n';
    });
  }

  if (config.services.length > 0) {
    output += '## Services\n';
    config.services.forEach((service: any) => {
      output += `⚖️ **${service.name}**\n`;
      if (service.loadBalancer.servers.length > 0) {
        output += `   Load Balancer:\n`;
        service.loadBalancer.servers.forEach((server: any) => {
          output += `     • ${server.url}`;
          if (server.weight) {
            output += ` (weight: ${server.weight})`;
          }
          output += '\n';
        });
      }
      output += '\n';
    });
  }

  return output;
}

function formatNetworkRulesResult(result: any): string {
  let output = `⚙️ **Network Rules Configuration**
Overall Success: ${result.success ? '✅' : '❌'}

`;

  output += '| Rule | Status | Output |\n';
  output += '|------|--------|--------|\n';

  result.results.forEach((ruleResult: any) => {
    const statusIcon = ruleResult.success ? '✅' : '❌';
    const truncatedOutput = ruleResult.output.length > 50 ?
      ruleResult.output.substring(0, 50) + '...' :
      ruleResult.output;

    output += `| ${ruleResult.rule} | ${statusIcon} | ${truncatedOutput || 'No output'} |\n`;
  });

  return output;
}

function formatManagementResult(result: any, operation: string): string {
  const successIcon = result.success ? '✅' : '❌';
  let output = `${successIcon} **${operation} ${result.success ? 'Completed' : 'Failed'}**\n\n`;

  if (result.output) {
    output += '**Output:**\n```\n' + result.output + '\n```\n';
  }

  if (result.status) {
    output += `\n**Service Status:** ${result.status.name} is ${result.status.status}`;
    if (result.status.pid) {
      output += ` (PID: ${result.status.pid})`;
    }
  }

  return output;
}

/**
 * Register all Ubuntu Systems Administration MCP Tools
 */
export function registerUbuntuTools(server: McpServer, deps: UbuntuToolDependencies): void {
  logger.info('Registering Ubuntu Systems Administration MCP tools');

  // 1. System Information Tool
  server.registerTool('ubuntu.system.info', {
    description: '🖥️ Get comprehensive system information for an Ubuntu server',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const systemInfo = await deps.ubuntuAdmin.getSystemInfo(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatSystemInfo(systemInfo)
        }],
        structuredContent: systemInfo as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu system info failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get system information for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 2. Service Status Tool
  server.registerTool('ubuntu.service.status', {
    description: '🔧 Get status of services on Ubuntu server',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      serviceName: z.string().optional().describe('Specific service name (optional - if not provided, shows all services)')
    })
  }, async (params: any) => {
    try {
      const services = await deps.ubuntuAdmin.getServiceStatus(params.nodeName, params.serviceName);

      return {
        content: [{
          type: 'text' as const,
          text: formatServiceStatus(services)
        }],
        structuredContent: { services }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu service status failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get service status for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 3. Service Management Tool
  server.registerTool('ubuntu.service.manage', {
    description: '⚙️ Manage services on Ubuntu server (start, stop, restart, enable, disable)',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      serviceName: z.string().describe('Name of the service to manage'),
      action: serviceActionSchema.describe('Action to perform on the service')
    })
  }, async (params: any) => {
    try {
      const result = await deps.ubuntuAdmin.manageService(params.nodeName, params.serviceName, params.action);

      return {
        content: [{
          type: 'text' as const,
          text: formatManagementResult(result, `Service ${params.action} for ${params.serviceName}`)
        }],
        structuredContent: result as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu service management failed', {
        nodeName: params.nodeName,
        serviceName: params.serviceName,
        action: params.action,
        error: errorMsg
      });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to ${params.action} service ${params.serviceName} on ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 4. Process Monitoring Tool
  server.registerTool('ubuntu.process.list', {
    description: '⚙️ Get running processes on Ubuntu server',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      filter: z.string().optional().describe('Filter processes by name or command (optional)')
    })
  }, async (params: any) => {
    try {
      const processes = await deps.ubuntuAdmin.getProcesses(params.nodeName, params.filter);

      return {
        content: [{
          type: 'text' as const,
          text: formatProcesses(processes)
        }],
        structuredContent: { processes }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu process list failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get processes for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 5. Network Connections Tool
  server.registerTool('ubuntu.network.connections', {
    description: '🌐 Get network connections and listening ports on Ubuntu server',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const connections = await deps.ubuntuAdmin.getNetworkConnections(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatNetworkConnections(connections)
        }],
        structuredContent: { connections }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu network connections failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get network connections for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 6. User Account Management Tool
  server.registerTool('ubuntu.users.list', {
    description: '👥 Get user accounts on Ubuntu server',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const users = await deps.ubuntuAdmin.getUserAccounts(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatUserAccounts(users)
        }],
        structuredContent: { users }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu user list failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get user accounts for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 7. User Management Tool
  server.registerTool('ubuntu.users.manage', {
    description: '👤 Manage user accounts on Ubuntu server (create, delete, modify, lock, unlock)',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      action: userActionSchema.describe('Action to perform on the user account'),
      username: z.string().describe('Username to manage'),
      password: z.string().optional().describe('Password for create/modify actions'),
      groups: z.array(z.string()).optional().describe('Groups for the user (for create/modify)'),
      shell: z.string().optional().describe('Shell for the user (for create/modify)'),
      home: z.string().optional().describe('Home directory for the user (for create)'),
      sudo: z.boolean().optional().describe('Grant sudo access (for create)')
    })
  }, async (params: any) => {
    try {
      const result = await deps.ubuntuAdmin.manageUser(
        params.nodeName,
        params.action,
        params.username,
        {
          password: params.password,
          groups: params.groups,
          shell: params.shell,
          home: params.home,
          sudo: params.sudo
        }
      );

      return {
        content: [{
          type: 'text' as const,
          text: formatManagementResult(result, `User ${params.action} for ${params.username}`)
        }],
        structuredContent: result as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu user management failed', {
        nodeName: params.nodeName,
        action: params.action,
        username: params.username,
        error: errorMsg
      });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to ${params.action} user ${params.username} on ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 8. Package Management Tool
  server.registerTool('ubuntu.packages.list', {
    description: '📦 Get installed packages on Ubuntu server',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      filter: z.string().optional().describe('Filter packages by name (optional)')
    })
  }, async (params: any) => {
    try {
      const packages = await deps.ubuntuAdmin.getPackages(params.nodeName, params.filter);

      return {
        content: [{
          type: 'text' as const,
          text: formatPackages(packages, params.filter)
        }],
        structuredContent: { packages }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu package list failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get packages for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 9. Package Management Tool
  server.registerTool('ubuntu.packages.manage', {
    description: '📦 Manage packages on Ubuntu server (install, remove, update, upgrade)',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      action: packageActionSchema.describe('Package management action'),
      packages: z.array(z.string()).optional().describe('Package names for install/remove actions')
    })
  }, async (params: any) => {
    try {
      const result = await deps.ubuntuAdmin.managePackages(params.nodeName, params.action, params.packages);

      return {
        content: [{
          type: 'text' as const,
          text: formatManagementResult(result, `Package ${params.action}${params.packages ? ` for ${params.packages.join(', ')}` : ''}`)
        }],
        structuredContent: result as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu package management failed', {
        nodeName: params.nodeName,
        action: params.action,
        packages: params.packages,
        error: errorMsg
      });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to ${params.action} packages on ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 10. Firewall Rules Tool
  server.registerTool('ubuntu.firewall.status', {
    description: '🛡️ Get firewall rules on Ubuntu server',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const rules = await deps.ubuntuAdmin.getFirewallRules(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatFirewallRules(rules)
        }],
        structuredContent: { rules }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu firewall status failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get firewall rules for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 11. Firewall Management Tool
  server.registerTool('ubuntu.firewall.manage', {
    description: '🛡️ Manage firewall rules on Ubuntu server (enable, disable, allow, deny, delete)',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      action: firewallActionSchema.describe('Firewall action to perform'),
      target: z.string().optional().describe('Target for allow/deny/delete actions (port, IP, rule number)')
    })
  }, async (params: any) => {
    try {
      const result = await deps.ubuntuAdmin.manageFirewall(params.nodeName, params.action, params.target);

      return {
        content: [{
          type: 'text' as const,
          text: formatManagementResult(result, `Firewall ${params.action}${params.target ? ` for ${params.target}` : ''}`)
        }],
        structuredContent: result as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu firewall management failed', {
        nodeName: params.nodeName,
        action: params.action,
        target: params.target,
        error: errorMsg
      });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to ${params.action} firewall${params.target ? ` for ${params.target}` : ''} on ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 12. System Metrics Tool
  server.registerTool('ubuntu.metrics.current', {
    description: '📊 Get real-time system metrics for Ubuntu server',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const metrics = await deps.ubuntuAdmin.getSystemMetrics(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatSystemMetrics(metrics)
        }],
        structuredContent: metrics as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu metrics collection failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get system metrics for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 13. System Logs Tool
  server.registerTool('ubuntu.logs.view', {
    description: '📋 View system logs on Ubuntu server',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      service: z.string().optional().describe('Specific service to get logs for (optional)'),
      lines: z.number().min(1).max(1000).default(100).describe('Number of log lines to retrieve'),
      since: z.string().optional().describe('Show logs since this time (e.g., "1 hour ago", "2023-12-01 10:00")')
    })
  }, async (params: any) => {
    try {
      const logs = await deps.ubuntuAdmin.getSystemLogs(params.nodeName, params.service, params.lines, params.since);

      return {
        content: [{
          type: 'text' as const,
          text: formatSystemLogs(logs, params.service, params.lines)
        }],
        structuredContent: { logs, service: params.service, lines: params.lines, since: params.since }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu logs retrieval failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get system logs for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 14. Security Audit Tool
  server.registerTool('ubuntu.security.audit', {
    description: '🛡️ Perform comprehensive security audit on Ubuntu server (basic, standard, comprehensive)',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      auditLevel: z.enum(['basic', 'standard', 'comprehensive']).default('standard').describe('Security audit depth level')
    })
  }, async (params: any) => {
    try {
      const audit = await deps.ubuntuAdmin.performSecurityAudit(params.nodeName, params.auditLevel);

      return {
        content: [{
          type: 'text' as const,
          text: formatSecurityAudit(audit)
        }],
        structuredContent: audit as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu security audit failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to perform security audit on ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 15. System Hardening Check Tool
  server.registerTool('ubuntu.security.hardening', {
    description: '🔐 Check system hardening configuration and security posture',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const result = await deps.ubuntuAdmin.checkSystemHardening(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatSecurityHardening(result)
        }],
        structuredContent: result as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu system hardening check failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to check system hardening for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 16. Package Vulnerability Assessment Tool
  server.registerTool('ubuntu.security.vulnerabilities', {
    description: '🔍 Check for package vulnerabilities and security updates',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const result = await deps.ubuntuAdmin.checkPackageVulnerabilities(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatVulnerabilityAssessment(result)
        }],
        structuredContent: result as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu vulnerability assessment failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to assess vulnerabilities for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 17. Security Compliance Validation Tool
  server.registerTool('ubuntu.security.compliance', {
    description: '📊 Validate security policies and compliance standards (CIS, NIST, PCI)',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const result = await deps.ubuntuAdmin.validateSecurityPolicies(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatComplianceValidation(result)
        }],
        structuredContent: result as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu compliance validation failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to validate compliance for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 18. Network Interfaces Tool
  server.registerTool('ubuntu.network.interfaces', {
    description: '🌐 Get detailed network interface information with traffic statistics',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const interfaces = await deps.ubuntuAdmin.getNetworkInterfaces(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatNetworkInterfaces(interfaces)
        }],
        structuredContent: { interfaces }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu network interfaces failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get network interfaces for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 19. Port Mapping Management Tool
  server.registerTool('ubuntu.network.portmapping', {
    description: '🔀 Manage port mappings via iptables DNAT rules (add, remove, list)',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      action: z.enum(['add', 'remove', 'list']).describe('Port mapping action to perform'),
      protocol: z.enum(['tcp', 'udp']).optional().describe('Protocol for add/remove actions'),
      externalPort: z.number().min(1).max(65535).optional().describe('External port for add/remove actions'),
      internalHost: z.string().optional().describe('Internal host IP for add/remove actions'),
      internalPort: z.number().min(1).max(65535).optional().describe('Internal port for add/remove actions'),
      description: z.string().optional().describe('Optional description for add action')
    })
  }, async (params: any) => {
    try {
      let mapping;
      if (params.action !== 'list') {
        if (!params.protocol || !params.externalPort || !params.internalHost || !params.internalPort) {
          throw new Error('protocol, externalPort, internalHost, and internalPort are required for add/remove actions');
        }
        mapping = {
          protocol: params.protocol,
          externalPort: params.externalPort,
          internalHost: params.internalHost,
          internalPort: params.internalPort,
          description: params.description
        };
      }

      const result = await deps.ubuntuAdmin.managePortMapping(params.nodeName, params.action, mapping);

      return {
        content: [{
          type: 'text' as const,
          text: params.action === 'list' ? formatPortMappings(result.mappings || []) :
                formatManagementResult(result, `Port mapping ${params.action}`)
        }],
        structuredContent: result as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu port mapping failed', { nodeName: params.nodeName, action: params.action, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to ${params.action} port mapping on ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 20. Docker Networks Tool
  server.registerTool('ubuntu.docker.networks', {
    description: '🐳 Get Docker network information and container mappings',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const networks = await deps.ubuntuAdmin.getDockerNetworks(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatDockerNetworks(networks)
        }],
        structuredContent: { networks }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu Docker networks failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get Docker networks for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 21. Traefik Configuration Tool
  server.registerTool('ubuntu.traefik.configuration', {
    description: '⚖️ Get Traefik reverse proxy configuration and routing rules',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh')
    })
  }, async (params: any) => {
    try {
      const config = await deps.ubuntuAdmin.getTraefikConfiguration(params.nodeName);

      return {
        content: [{
          type: 'text' as const,
          text: formatTraefikConfiguration(config)
        }],
        structuredContent: config as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu Traefik configuration failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get Traefik configuration for ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 22. Advanced Network Rules Tool
  server.registerTool('ubuntu.network.rules', {
    description: '⚙️ Manage advanced network rules (iptables, ip-route, bridge)',
    inputSchema: z.object({
      nodeName: nodeNameSchema.describe('Target server node from Tailscale mesh'),
      rules: z.array(z.object({
        type: z.enum(['iptables', 'ip-route', 'bridge']).describe('Rule type'),
        action: z.enum(['add', 'remove', 'list']).describe('Rule action'),
        rule: z.string().describe('The rule command or identifier')
      })).describe('Array of network rules to apply')
    })
  }, async (params: any) => {
    try {
      const result = await deps.ubuntuAdmin.manageFirewall(params.nodeName, params.rules);

      return {
        content: [{
          type: 'text' as const,
          text: formatNetworkRulesResult(result)
        }],
        structuredContent: result as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Ubuntu network rules failed', { nodeName: params.nodeName, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to manage network rules on ${params.nodeName}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  logger.info('Ubuntu Systems Administration MCP tools registered successfully', {
    toolsCount: 22,
    securityTools: 4,
    networkingTools: 5,
    supportedNodes: ['acdev-vmi01', 'acdev-vmi02d', 'acdev-vmi03', 'acdev-vmi04', 'acdev-node01', 'acdev-node02']
  });
}