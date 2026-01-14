import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { z } from 'zod';
import type { SSHSessionManager, SSHTunnelConfig, SSHProxyConfig, ReverseTunnelConfig } from '../services/sshSessionManager.js';
import { logger } from '../utils/logger.js';

export interface SSHToolDependencies {
  readonly sshManager: SSHSessionManager;
}

const jsonBlock = (label: string, data: unknown): string => {
  const body = JSON.stringify(data, null, 2);
  return [`# ${label}`, '', '```json', body, '```'].join('\n');
};

const handleError = (error: unknown, context: string) => {
  const message = error instanceof Error ? error.message : String(error);
  logger.error(context, { error: message });

  return {
    content: [{ type: 'text' as const, text: `❌ Error: ${message}` }],
    isError: true,
    structuredContent: {
      error: message,
      context
    }
  };
};

// Schema definitions for SSH operations

const sshExecuteSchema = z.object({
  nodeName: z.enum(['acdev-vmi01', 'acdev-vmi02d', 'acdev-vmi03', 'acdev-vmi04', 'acdev-node01', 'acdev-node02']),
  command: z.string().min(1),
  options: z.object({
    timeout: z.number().min(1).max(300).default(30),
    useJumpHost: z.boolean().optional(),
    multiplexed: z.boolean().default(true)
  }).optional()
});

const sshConnectSchema = z.object({
  nodeName: z.enum(['acdev-vmi01', 'acdev-vmi02d', 'acdev-vmi03', 'acdev-vmi04', 'acdev-node01', 'acdev-node02']),
  options: z.object({
    useJumpHost: z.boolean().optional(),
    multiplexed: z.boolean().default(true),
    timeout: z.number().min(1).max(60).default(10)
  }).optional()
});

const sshTunnelCreateSchema = z.object({
  name: z.string().min(1).max(50).regex(/^[a-zA-Z0-9-_]+$/),
  localPort: z.number().int().min(1024).max(65535),
  remoteHost: z.string().default('localhost'),
  remotePort: z.number().int().min(1).max(65535),
  sshHost: z.enum(['acdev-vmi01', 'acdev-vmi02d', 'acdev-vmi03', 'acdev-vmi04', 'acdev-node01', 'acdev-node02']),
  persistent: z.boolean().default(true),
  autoReconnect: z.boolean().default(true)
});

const sshTunnelManageSchema = z.object({
  action: z.enum(['list', 'close', 'status']),
  tunnelName: z.string().optional()
});

const sshProxyCreateSchema = z.object({
  name: z.string().min(1).max(50).regex(/^[a-zA-Z0-9-_]+$/),
  type: z.enum(['socks4', 'socks5', 'http', 'dynamic']),
  localPort: z.number().int().min(1024).max(65535),
  sshHost: z.enum(['acdev-vmi01', 'acdev-vmi02d', 'acdev-vmi03', 'acdev-vmi04', 'acdev-node01', 'acdev-node02']),
  remoteHost: z.string().optional(),
  remotePort: z.number().int().min(1).max(65535).optional(),
  persistent: z.boolean().default(true),
  autoReconnect: z.boolean().default(true),
  bindAddress: z.string().optional()
});

const sshProxyManageSchema = z.object({
  action: z.enum(['list', 'close', 'status']),
  proxyName: z.string().optional()
});

const sshReverseTunnelSchema = z.object({
  name: z.string().min(1).max(50).regex(/^[a-zA-Z0-9-_]+$/),
  remotePort: z.number().int().min(1024).max(65535),
  localHost: z.string().default('localhost'),
  localPort: z.number().int().min(1).max(65535),
  sshHost: z.enum(['acdev-vmi01', 'acdev-vmi02d', 'acdev-vmi03', 'acdev-vmi04', 'acdev-node01', 'acdev-node02']),
  persistent: z.boolean().default(true),
  autoReconnect: z.boolean().default(true),
  bindAddress: z.string().optional()
});

export function registerSSHTools(server: McpServer, deps: SSHToolDependencies): void {

  // SSH session status tool
  server.registerTool(
    'ssh.sessions.status',
    {
      description: 'Get status of all SSH sessions across your Tailscale mesh infrastructure',
      inputSchema: z.object({}),
    },
    async () => {
      try {
        const sessions = await deps.sshManager.getSessionStatus();

        const summary = formatSessionStatus(sessions);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            sessions,
            summary: {
              total: sessions.length,
              active: sessions.filter(s => s.status === 'active').length,
              inactive: sessions.filter(s => s.status === 'inactive').length
            }
          }
        };

      } catch (error) {
        return handleError(error, 'SSH session status check failed');
      }
    }
  );

  // SSH command execution tool
  server.registerTool(
    'ssh.execute',
    {
      description: 'Execute commands on your Tailscale mesh nodes via SSH',
      inputSchema: sshExecuteSchema,
    },
    async (params) => {
      try {
        const { nodeName, command, options = {} } = params;

        logger.info('SSH command execution requested', {
          nodeName,
          command: command.substring(0, 100) + (command.length > 100 ? '...' : ''),
          options
        });

        const result = await deps.sshManager.executeCommand(nodeName, command, options);

        const summary = formatCommandResult(nodeName, command, result);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            nodeName,
            command,
            result,
            success: result.success,
            duration: result.duration
          }
        };

      } catch (error) {
        return handleError(error, 'SSH command execution failed');
      }
    }
  );

  // SSH connection management tool
  server.registerTool(
    'ssh.connect',
    {
      description: 'Establish SSH connections to your Tailscale mesh nodes',
      inputSchema: sshConnectSchema,
    },
    async (params) => {
      try {
        const { nodeName, options = {} } = params;

        logger.info('SSH connection requested', { nodeName, options });

        const result = await deps.sshManager.connectToNode(nodeName, options);

        const summary = formatConnectionResult(nodeName, result);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            nodeName,
            result,
            success: result.success
          }
        };

      } catch (error) {
        return handleError(error, 'SSH connection failed');
      }
    }
  );

  // SSH tunnel management tool
  server.registerTool(
    'ssh.tunnel.create',
    {
      description: 'Create persistent SSH tunnels through your Tailscale mesh infrastructure',
      inputSchema: sshTunnelCreateSchema,
    },
    async (params) => {
      try {
        const tunnelConfig: SSHTunnelConfig = params;

        logger.info('SSH tunnel creation requested', {
          name: tunnelConfig.name,
          localPort: tunnelConfig.localPort,
          remoteHost: tunnelConfig.remoteHost,
          remotePort: tunnelConfig.remotePort,
          sshHost: tunnelConfig.sshHost
        });

        const tunnel = await deps.sshManager.createPersistentTunnel(tunnelConfig);

        const summary = formatTunnelCreated(tunnel);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            tunnel,
            success: true,
            localEndpoint: `localhost:${tunnel.localPort}`,
            remoteEndpoint: `${tunnel.remoteHost}:${tunnel.remotePort}`
          }
        };

      } catch (error) {
        return handleError(error, 'SSH tunnel creation failed');
      }
    }
  );

  // SSH tunnel management tool
  server.registerTool(
    'ssh.tunnel.manage',
    {
      description: 'Manage SSH tunnels (list, close, status)',
      inputSchema: sshTunnelManageSchema,
    },
    async (params) => {
      try {
        const { action, tunnelName } = params;

        switch (action) {
          case 'list': {
            const tunnels = deps.sshManager.getActiveTunnels();
            const summary = formatTunnelList(tunnels);

            return {
              content: [{
                type: 'text',
                text: summary
              }],
              structuredContent: {
                tunnels,
                count: tunnels.length
              }
            };
          }

          case 'close': {
            if (!tunnelName) {
              throw new Error('tunnelName required for close action');
            }

            const success = await deps.sshManager.closeTunnel(tunnelName);

            return {
              content: [{
                type: 'text',
                text: success
                  ? `✅ Tunnel '${tunnelName}' closed successfully`
                  : `❌ Failed to close tunnel '${tunnelName}' (not found or already closed)`
              }],
              structuredContent: {
                action: 'close',
                tunnelName,
                success
              }
            };
          }

          case 'status': {
            const tunnels = deps.sshManager.getActiveTunnels();
            const targetTunnel = tunnelName ? tunnels.find(t => t.name === tunnelName) : null;

            if (tunnelName && !targetTunnel) {
              return {
                content: [{
                  type: 'text',
                  text: `❌ Tunnel '${tunnelName}' not found`
                }],
                structuredContent: {
                  action: 'status',
                  tunnelName,
                  found: false
                }
              };
            }

            const summary = targetTunnel
              ? formatTunnelStatus(targetTunnel)
              : formatTunnelList(tunnels);

            return {
              content: [{
                type: 'text',
                text: summary
              }],
              structuredContent: {
                action: 'status',
                tunnelName,
                tunnel: targetTunnel,
                allTunnels: targetTunnel ? undefined : tunnels
              }
            };
          }

          default:
            throw new Error(`Unknown action: ${action}`);
        }

      } catch (error) {
        return handleError(error, 'SSH tunnel management failed');
      }
    }
  );

  // Network connectivity testing tool
  server.registerTool(
    'ssh.connectivity.test',
    {
      description: 'Test SSH connectivity to all nodes in your Tailscale mesh',
      inputSchema: z.object({}),
    },
    async () => {
      try {
        logger.info('SSH connectivity test initiated');

        const report = await deps.sshManager.testConnectivity();

        const summary = formatConnectivityReport(report);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: report as unknown as Record<string, unknown>
        };

      } catch (error) {
        return handleError(error, 'SSH connectivity test failed');
      }
    }
  );

  // Connection optimization tool
  server.registerTool(
    'ssh.optimize',
    {
      description: 'Analyze and optimize SSH connection paths and multiplexing',
      inputSchema: z.object({}),
    },
    async () => {
      try {
        logger.info('SSH connection optimization analysis started');

        const optimization = await deps.sshManager.optimizeConnections();

        const summary = formatOptimizationReport(optimization);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: optimization as unknown as Record<string, unknown>
        };

      } catch (error) {
        return handleError(error, 'SSH optimization analysis failed');
      }
    }
  );

  // SSH proxy creation tool
  server.registerTool(
    'ssh.proxy.create',
    {
      description: 'Create SSH proxies (SOCKS4/5, HTTP, dynamic) through your Tailscale mesh',
      inputSchema: sshProxyCreateSchema,
    },
    async (params) => {
      try {
        const proxyConfig: SSHProxyConfig = params;

        logger.info('SSH proxy creation requested', {
          name: proxyConfig.name,
          type: proxyConfig.type,
          localPort: proxyConfig.localPort,
          sshHost: proxyConfig.sshHost
        });

        const proxy = await deps.sshManager.createProxy(proxyConfig);

        const summary = formatProxyCreated(proxy);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            proxy,
            success: true,
            proxyUrl: proxy.proxyUrl
          }
        };

      } catch (error) {
        return handleError(error, 'SSH proxy creation failed');
      }
    }
  );

  // SSH proxy management tool
  server.registerTool(
    'ssh.proxy.manage',
    {
      description: 'Manage SSH proxies (list, close, status)',
      inputSchema: sshProxyManageSchema,
    },
    async (params) => {
      try {
        const { action, proxyName } = params;

        switch (action) {
          case 'list': {
            const proxies = deps.sshManager.getActiveProxies();
            const summary = formatProxyList(proxies);

            return {
              content: [{
                type: 'text',
                text: summary
              }],
              structuredContent: {
                proxies,
                count: proxies.length
              }
            };
          }

          case 'close': {
            if (!proxyName) {
              throw new Error('proxyName required for close action');
            }

            const success = await deps.sshManager.closeProxy(proxyName);

            return {
              content: [{
                type: 'text',
                text: success
                  ? `✅ Proxy '${proxyName}' closed successfully`
                  : `❌ Failed to close proxy '${proxyName}' (not found or already closed)`
              }],
              structuredContent: {
                action: 'close',
                proxyName,
                success
              }
            };
          }

          case 'status': {
            const proxies = deps.sshManager.getActiveProxies();
            const targetProxy = proxyName ? proxies.find(p => p.name === proxyName) : null;

            if (proxyName && !targetProxy) {
              return {
                content: [{
                  type: 'text',
                  text: `❌ Proxy '${proxyName}' not found`
                }],
                structuredContent: {
                  action: 'status',
                  proxyName,
                  found: false
                }
              };
            }

            const summary = targetProxy
              ? formatProxyStatus(targetProxy)
              : formatProxyList(proxies);

            return {
              content: [{
                type: 'text',
                text: summary
              }],
              structuredContent: {
                action: 'status',
                proxyName,
                proxy: targetProxy,
                allProxies: targetProxy ? undefined : proxies
              }
            };
          }

          default:
            throw new Error(`Unknown action: ${action}`);
        }

      } catch (error) {
        return handleError(error, 'SSH proxy management failed');
      }
    }
  );

  // SSH reverse tunnel tool
  server.registerTool(
    'ssh.reverse-tunnel.create',
    {
      description: 'Create reverse SSH tunnels (remote port forwarding) through your Tailscale mesh',
      inputSchema: sshReverseTunnelSchema,
    },
    async (params) => {
      try {
        const tunnelConfig: ReverseTunnelConfig = params;

        logger.info('SSH reverse tunnel creation requested', {
          name: tunnelConfig.name,
          remotePort: tunnelConfig.remotePort,
          localHost: tunnelConfig.localHost,
          localPort: tunnelConfig.localPort,
          sshHost: tunnelConfig.sshHost
        });

        const reverseTunnel = await deps.sshManager.createReverseTunnel(tunnelConfig);

        const summary = formatReverseTunnelCreated(reverseTunnel);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            reverseTunnel,
            success: true,
            remoteEndpoint: `${tunnelConfig.sshHost}:${tunnelConfig.remotePort}`,
            localEndpoint: `${tunnelConfig.localHost}:${tunnelConfig.localPort}`
          }
        };

      } catch (error) {
        return handleError(error, 'SSH reverse tunnel creation failed');
      }
    }
  );

  logger.info('SSH tools registered successfully', {
    tools: [
      'ssh.sessions.status',
      'ssh.execute',
      'ssh.connect',
      'ssh.tunnel.create',
      'ssh.tunnel.manage',
      'ssh.proxy.create',
      'ssh.proxy.manage',
      'ssh.reverse-tunnel.create',
      'ssh.connectivity.test',
      'ssh.optimize'
    ]
  });
}

// Formatting helper functions

function formatSessionStatus(sessions: any[]): string {
  const active = sessions.filter(s => s.status === 'active');
  const inactive = sessions.filter(s => s.status === 'inactive');

  let summary = `# SSH Session Status\n\n`;
  summary += `**Total Sessions:** ${sessions.length} (${active.length} active, ${inactive.length} inactive)\n\n`;

  if (active.length > 0) {
    summary += `## Active Sessions\n`;
    active.forEach(session => {
      const uptime = session.connectionTime ? formatDuration(Date.now() - session.connectionTime.getTime()) : 'unknown';
      summary += `- **${session.target}**: Active (uptime: ${uptime})\n`;
      if (session.controlSocket) {
        summary += `  - Socket: \`${session.controlSocket.split('/').pop()}\`\n`;
      }
    });
    summary += `\n`;
  }

  if (inactive.length > 0) {
    summary += `## Inactive Sessions\n`;
    inactive.forEach(session => {
      summary += `- **${session.target}**: Not connected\n`;
    });
  }

  return summary;
}

function formatCommandResult(nodeName: string, command: string, result: any): string {
  let summary = `# SSH Command Execution\n\n`;
  summary += `**Node:** ${nodeName}\n`;
  summary += `**Command:** \`${command}\`\n`;
  summary += `**Status:** ${result.success ? '✅ Success' : '❌ Failed'}\n`;
  summary += `**Duration:** ${result.duration}ms\n`;
  summary += `**Exit Code:** ${result.exitCode}\n\n`;

  if (result.stdout) {
    summary += `## Output\n\`\`\`\n${result.stdout}\n\`\`\`\n\n`;
  }

  if (result.stderr) {
    summary += `## Stderr\n\`\`\`\n${result.stderr}\n\`\`\`\n\n`;
  }

  return summary;
}

function formatConnectionResult(nodeName: string, result: any): string {
  let summary = `# SSH Connection\n\n`;
  summary += `**Node:** ${nodeName}\n`;
  summary += `**Status:** ${result.success ? '✅ Connected' : '❌ Failed'}\n`;
  summary += `**Method:** ${result.method}\n`;
  summary += `**Connection Time:** ${result.connectionTime.toISOString()}\n`;

  if (result.socketPath) {
    summary += `**Multiplexed Socket:** \`${result.socketPath.split('/').pop()}\`\n`;
  }

  if (result.error) {
    summary += `**Error:** ${result.error}\n`;
  }

  summary += `\nConnection established and ready for use.`;

  return summary;
}

function formatTunnelCreated(tunnel: any): string {
  return `# SSH Tunnel Created\n\n` +
    `**Name:** ${tunnel.name}\n` +
    `**Local Endpoint:** localhost:${tunnel.localPort}\n` +
    `**Remote Endpoint:** ${tunnel.remoteHost}:${tunnel.remotePort}\n` +
    `**SSH Host:** ${tunnel.sshHost}\n` +
    `**Status:** ${tunnel.status}\n` +
    `**PID:** ${tunnel.pid}\n` +
    `**Created:** ${tunnel.createdAt.toISOString()}\n` +
    `**Auto-Reconnect:** ${tunnel.autoReconnect ? 'Yes' : 'No'}\n\n` +
    `Tunnel is active and forwarding connections.`;
}

function formatTunnelList(tunnels: any[]): string {
  if (tunnels.length === 0) {
    return `# SSH Tunnels\n\nNo active tunnels found.`;
  }

  let summary = `# SSH Tunnels\n\n**Active Tunnels:** ${tunnels.length}\n\n`;

  tunnels.forEach(tunnel => {
    const uptime = formatDuration(Date.now() - tunnel.createdAt.getTime());
    summary += `## ${tunnel.name}\n`;
    summary += `- **Local:** localhost:${tunnel.localPort}\n`;
    summary += `- **Remote:** ${tunnel.remoteHost}:${tunnel.remotePort}\n`;
    summary += `- **SSH Host:** ${tunnel.sshHost}\n`;
    summary += `- **Status:** ${tunnel.status}\n`;
    summary += `- **Uptime:** ${uptime}\n`;
    summary += `- **Auto-Reconnect:** ${tunnel.autoReconnect ? 'Yes' : 'No'}\n\n`;
  });

  return summary;
}

function formatTunnelStatus(tunnel: any): string {
  const uptime = formatDuration(Date.now() - tunnel.createdAt.getTime());
  const lastCheck = formatDuration(Date.now() - tunnel.lastCheck.getTime());

  return `# SSH Tunnel Status: ${tunnel.name}\n\n` +
    `**Local Endpoint:** localhost:${tunnel.localPort}\n` +
    `**Remote Endpoint:** ${tunnel.remoteHost}:${tunnel.remotePort}\n` +
    `**SSH Host:** ${tunnel.sshHost}\n` +
    `**Status:** ${tunnel.status}\n` +
    `**PID:** ${tunnel.pid}\n` +
    `**Uptime:** ${uptime}\n` +
    `**Last Check:** ${lastCheck} ago\n` +
    `**Auto-Reconnect:** ${tunnel.autoReconnect ? 'Enabled' : 'Disabled'}\n` +
    `${tunnel.connectionCount ? `**Connections:** ${tunnel.connectionCount}\n` : ''}`;
}

function formatConnectivityReport(report: any): string {
  const healthIcon = report.overall === 'healthy' ? '✅' :
                    report.overall === 'partial' ? '⚠️' : '❌';

  let summary = `# SSH Connectivity Report\n\n`;
  summary += `**Overall Status:** ${healthIcon} ${report.overall.toUpperCase()}\n`;
  summary += `**Healthy Nodes:** ${report.healthyNodes}/${report.totalNodes}\n`;
  summary += `**Test Time:** ${report.timestamp.toISOString()}\n\n`;

  // Group results by status
  const healthy = report.results.filter((r: any) => r.status === 'healthy');
  const unhealthy = report.results.filter((r: any) => r.status === 'unhealthy');
  const unreachable = report.results.filter((r: any) => r.status === 'unreachable');

  if (healthy.length > 0) {
    summary += `## ✅ Healthy Nodes (${healthy.length})\n`;
    healthy.forEach((result: any) => {
      summary += `- **${result.node}** (${result.ip}): ${result.latency}ms\n`;
    });
    summary += `\n`;
  }

  if (unhealthy.length > 0) {
    summary += `## ⚠️ Unhealthy Nodes (${unhealthy.length})\n`;
    unhealthy.forEach((result: any) => {
      summary += `- **${result.node}** (${result.ip}): ${result.error}\n`;
    });
    summary += `\n`;
  }

  if (unreachable.length > 0) {
    summary += `## ❌ Unreachable Nodes (${unreachable.length})\n`;
    unreachable.forEach((result: any) => {
      summary += `- **${result.node}** (${result.ip}): ${result.error}\n`;
    });
    summary += `\n`;
  }

  return summary;
}

function formatOptimizationReport(optimization: any): string {
  let summary = `# SSH Connection Optimization\n\n`;
  summary += `**Total Sessions:** ${optimization.totalSessions}\n`;
  summary += `**Active Sessions:** ${optimization.activeSessions}\n`;
  summary += `**Analysis Time:** ${optimization.timestamp.toISOString()}\n\n`;

  if (optimization.suggestions.length === 0) {
    summary += `## ✅ Optimized\n\nNo optimization suggestions found. Your SSH connections are well-configured.`;
    return summary;
  }

  summary += `## Optimization Suggestions (${optimization.suggestions.length})\n\n`;

  optimization.suggestions.forEach((suggestion: any, index: number) => {
    const impactIcon = suggestion.impact === 'performance' ? '🚀' :
                      suggestion.impact === 'latency' ? '⚡' :
                      suggestion.impact === 'security' ? '🔒' : '🛠️';

    summary += `### ${index + 1}. ${impactIcon} ${suggestion.description}\n`;
    summary += `**Impact:** ${suggestion.impact}\n`;
    summary += `**Action:** ${suggestion.action}\n`;
    if (suggestion.targets.length > 0) {
      summary += `**Targets:** ${suggestion.targets.join(', ')}\n`;
    }
    summary += `\n`;
  });

  return summary;
}

function formatProxyCreated(proxy: any): string {
  return `# SSH Proxy Created\n\n` +
    `**Name:** ${proxy.name}\n` +
    `**Type:** ${proxy.type.toUpperCase()}\n` +
    `**Proxy URL:** \`${proxy.proxyUrl}\`\n` +
    `**SSH Host:** ${proxy.sshHost}\n` +
    `**Status:** ${proxy.status}\n` +
    `**PID:** ${proxy.pid}\n` +
    `**Created:** ${proxy.createdAt.toISOString()}\n` +
    `**Auto-Reconnect:** ${proxy.autoReconnect ? 'Yes' : 'No'}\n\n` +
    `Proxy is active and ready for connections.`;
}

function formatProxyList(proxies: any[]): string {
  if (proxies.length === 0) {
    return `# SSH Proxies\n\nNo active proxies found.`;
  }

  let summary = `# SSH Proxies\n\n**Active Proxies:** ${proxies.length}\n\n`;

  proxies.forEach(proxy => {
    const uptime = formatDuration(Date.now() - proxy.createdAt.getTime());
    summary += `## ${proxy.name}\n`;
    summary += `- **Type:** ${proxy.type.toUpperCase()}\n`;
    summary += `- **URL:** \`${proxy.proxyUrl}\`\n`;
    summary += `- **SSH Host:** ${proxy.sshHost}\n`;
    summary += `- **Status:** ${proxy.status}\n`;
    summary += `- **Uptime:** ${uptime}\n`;
    summary += `- **Auto-Reconnect:** ${proxy.autoReconnect ? 'Yes' : 'No'}\n\n`;
  });

  return summary;
}

function formatProxyStatus(proxy: any): string {
  const uptime = formatDuration(Date.now() - proxy.createdAt.getTime());
  const lastCheck = formatDuration(Date.now() - proxy.lastCheck.getTime());

  return `# SSH Proxy Status: ${proxy.name}\n\n` +
    `**Type:** ${proxy.type.toUpperCase()}\n` +
    `**Proxy URL:** \`${proxy.proxyUrl}\`\n` +
    `**SSH Host:** ${proxy.sshHost}\n` +
    `**Status:** ${proxy.status}\n` +
    `**PID:** ${proxy.pid}\n` +
    `**Uptime:** ${uptime}\n` +
    `**Last Check:** ${lastCheck} ago\n` +
    `**Auto-Reconnect:** ${proxy.autoReconnect ? 'Enabled' : 'Disabled'}\n` +
    `${proxy.bindAddress ? `**Bind Address:** ${proxy.bindAddress}\n` : ''}`;
}

function formatReverseTunnelCreated(tunnel: any): string {
  return `# SSH Reverse Tunnel Created\n\n` +
    `**Name:** ${tunnel.name}\n` +
    `**Remote Port:** ${tunnel.sshHost}:${tunnel.remotePort}\n` +
    `**Local Endpoint:** ${tunnel.localHost}:${tunnel.localPort}\n` +
    `**SSH Host:** ${tunnel.sshHost}\n` +
    `**Status:** ${tunnel.status}\n` +
    `**PID:** ${tunnel.pid}\n` +
    `**Created:** ${tunnel.createdAt.toISOString()}\n` +
    `**Auto-Reconnect:** ${tunnel.autoReconnect ? 'Yes' : 'No'}\n\n` +
    `Reverse tunnel is active. Remote connections to ${tunnel.sshHost}:${tunnel.remotePort} ` +
    `will be forwarded to your local ${tunnel.localHost}:${tunnel.localPort}.`;
}

function formatDuration(ms: number): string {
  const seconds = Math.floor(ms / 1000);
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  const days = Math.floor(hours / 24);

  if (days > 0) return `${days}d ${hours % 24}h`;
  if (hours > 0) return `${hours}h ${minutes % 60}m`;
  if (minutes > 0) return `${minutes}m ${seconds % 60}s`;
  return `${seconds}s`;
}