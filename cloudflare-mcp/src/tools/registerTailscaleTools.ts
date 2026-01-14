import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { z } from 'zod';
import type { TailscaleApiService, TailscaleDevice, DeviceAuthStatus, TailscaleACLPolicy } from '../services/tailscaleApiService.js';
import { logger } from '../utils/logger.js';

export interface TailscaleToolDependencies {
  readonly tailscaleApi: TailscaleApiService;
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

// Schema definitions for Tailscale operations

const deviceGetSchema = z.object({
  hostname: z.string().min(1).describe('Device hostname (e.g., acdev-vmi01) or device ID'),
});

const deviceRoutesSchema = z.object({
  deviceId: z.string().min(1).describe('Tailscale device ID'),
  routes: z.array(z.string()).describe('Array of subnet routes (CIDR notation)')
});

const deviceExitNodeSchema = z.object({
  deviceId: z.string().min(1).describe('Tailscale device ID'),
  enabled: z.boolean().describe('Enable or disable exit node functionality')
});

const deviceApproveSchema = z.object({
  deviceId: z.string().min(1).describe('Tailscale device ID to approve')
});

const deviceDeleteSchema = z.object({
  deviceId: z.string().min(1).describe('Tailscale device ID to delete')
});

const aclUpdateSchema = z.object({
  policy: z.record(z.any()).describe('ACL policy JSON object'),
  etag: z.string().optional().describe('Optional etag for conditional updates')
});

export function registerTailscaleTools(server: McpServer, deps: TailscaleToolDependencies): void {

  // Get all devices with real-time status
  server.registerTool(
    'tailscale.devices',
    {
      description: 'Get all devices in your Tailscale mesh with real-time status and SSH readiness',
      inputSchema: z.object({
        refresh: z.boolean().optional().default(false).describe('Force refresh from API (bypasses cache)')
      }),
    },
    async (params) => {
      try {
        const { refresh } = params;

        logger.info('Tailscale devices list requested', { refresh });

        const devices = await deps.tailscaleApi.getDevices(refresh);

        const summary = formatDeviceList(devices);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            devices,
            summary: {
              total: devices.length,
              online: devices.filter(d => d.online).length,
              offline: devices.filter(d => !d.online).length,
              acdevNodes: devices.filter(d => d.name.startsWith('acdev-')).length,
              exitNodes: devices.filter(d => d.isExitNode).length
            }
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get Tailscale devices');
      }
    }
  );

  // Get specific device
  server.registerTool(
    'tailscale.device.get',
    {
      description: 'Get detailed information about a specific device by hostname or ID',
      inputSchema: deviceGetSchema,
    },
    async (params) => {
      try {
        const { hostname } = params;

        logger.info('Tailscale device info requested', { hostname });

        const device = await deps.tailscaleApi.getDevice(hostname);

        if (!device) {
          return {
            content: [{
              type: 'text',
              text: `❌ Device '${hostname}' not found in Tailscale mesh`
            }],
            structuredContent: {
              found: false,
              hostname
            }
          };
        }

        const summary = formatDeviceDetails(device);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            device,
            found: true
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get device information');
      }
    }
  );

  // Get comprehensive mesh status
  server.registerTool(
    'tailscale.mesh.status',
    {
      description: 'Get comprehensive mesh health status with SSH integration analysis',
      inputSchema: z.object({}),
    },
    async () => {
      try {
        logger.info('Tailscale mesh status requested');

        const meshStatus = await deps.tailscaleApi.getMeshStatus();

        const summary = formatMeshStatus(meshStatus);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: meshStatus
        };

      } catch (error) {
        return handleError(error, 'Failed to get mesh status');
      }
    }
  );

  // Get ACL policy
  server.registerTool(
    'tailscale.acl.get',
    {
      description: 'Get current ACL policy for your Tailscale mesh',
      inputSchema: z.object({}),
    },
    async () => {
      try {
        logger.info('Tailscale ACL policy requested');

        const policy = await deps.tailscaleApi.getACLPolicy();

        const summary = formatACLPolicy(policy);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            policy
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get ACL policy');
      }
    }
  );

  // Update ACL policy (use with caution!)
  server.registerTool(
    'tailscale.acl.update',
    {
      description: '⚠️  Update ACL policy (USE WITH EXTREME CAUTION - can break network access!)',
      inputSchema: aclUpdateSchema,
    },
    async (params) => {
      try {
        const { policy, etag } = params;

        logger.warn('ACL policy update requested - HIGH RISK OPERATION', {
          hasEtag: !!etag,
          policySize: JSON.stringify(policy).length
        });

        await deps.tailscaleApi.updateACLPolicy(policy as TailscaleACLPolicy, etag);

        const summary = `# ⚠️  ACL Policy Updated\n\n` +
          `**Status:** ✅ Successfully updated\n` +
          `**Timestamp:** ${new Date().toISOString()}\n` +
          `**ETag Used:** ${etag ? 'Yes' : 'No'}\n\n` +
          `**⚠️  WARNING:** ACL changes are immediately active and may affect network connectivity.\n` +
          `Test connectivity to all critical nodes and verify SSH access is maintained.`;

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            success: true,
            timestamp: new Date().toISOString(),
            etag,
            policySize: JSON.stringify(policy).length
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to update ACL policy');
      }
    }
  );

  // Set device routes (subnet router)
  server.registerTool(
    'tailscale.device.routes',
    {
      description: 'Configure subnet routes for a device (subnet router functionality)',
      inputSchema: deviceRoutesSchema,
    },
    async (params) => {
      try {
        const { deviceId, routes } = params;

        logger.info('Device routes update requested', { deviceId, routes });

        await deps.tailscaleApi.setDeviceRoutes(deviceId, routes);

        const summary = formatRouteUpdate(deviceId, routes);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            deviceId,
            routes,
            success: true,
            timestamp: new Date().toISOString()
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to update device routes');
      }
    }
  );

  // Configure exit node
  server.registerTool(
    'tailscale.device.exit-node',
    {
      description: 'Enable or disable exit node functionality for a device',
      inputSchema: deviceExitNodeSchema,
    },
    async (params) => {
      try {
        const { deviceId, enabled } = params;

        logger.info('Exit node configuration requested', { deviceId, enabled });

        await deps.tailscaleApi.setExitNode(deviceId, enabled);

        const summary = formatExitNodeUpdate(deviceId, enabled);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            deviceId,
            enabled,
            success: true,
            timestamp: new Date().toISOString()
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to configure exit node');
      }
    }
  );

  // Approve device
  server.registerTool(
    'tailscale.device.approve',
    {
      description: 'Approve a pending device for mesh access',
      inputSchema: deviceApproveSchema,
    },
    async (params) => {
      try {
        const { deviceId } = params;

        logger.info('Device approval requested', { deviceId });

        await deps.tailscaleApi.approveDevice(deviceId);

        const summary = `# Device Approved\n\n` +
          `**Device ID:** ${deviceId}\n` +
          `**Status:** ✅ Successfully approved\n` +
          `**Timestamp:** ${new Date().toISOString()}\n\n` +
          `Device is now authorized to join the mesh network.`;

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            deviceId,
            approved: true,
            timestamp: new Date().toISOString()
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to approve device');
      }
    }
  );

  // Delete device
  server.registerTool(
    'tailscale.device.delete',
    {
      description: '⚠️  Delete a device from the Tailscale mesh (PERMANENT - cannot be undone!)',
      inputSchema: deviceDeleteSchema,
    },
    async (params) => {
      try {
        const { deviceId } = params;

        logger.warn('Device deletion requested - PERMANENT ACTION', { deviceId });

        await deps.tailscaleApi.deleteDevice(deviceId);

        const summary = `# ⚠️  Device Deleted\n\n` +
          `**Device ID:** ${deviceId}\n` +
          `**Status:** ✅ Successfully deleted\n` +
          `**Timestamp:** ${new Date().toISOString()}\n\n` +
          `**⚠️  WARNING:** This action is permanent and cannot be undone.\n` +
          `The device has been completely removed from your mesh network.`;

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            deviceId,
            deleted: true,
            timestamp: new Date().toISOString()
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to delete device');
      }
    }
  );

  // Get DNS records
  server.registerTool(
    'tailscale.dns',
    {
      description: 'Get DNS records and MagicDNS information for your Tailscale mesh',
      inputSchema: z.object({}),
    },
    async () => {
      try {
        logger.info('Tailscale DNS records requested');

        const dnsRecords = await deps.tailscaleApi.getDnsRecords();

        const summary = formatDnsRecords(dnsRecords);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            dnsRecords,
            count: dnsRecords.length
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get DNS records');
      }
    }
  );

  // Validate infrastructure consistency
  server.registerTool(
    'tailscale.infrastructure.validate',
    {
      description: 'Cross-validate Tailscale API devices with SSH infrastructure configuration',
      inputSchema: z.object({}),
    },
    async () => {
      try {
        logger.info('Infrastructure validation requested');

        const validation = deps.tailscaleApi.validateInfrastructureConsistency();

        const summary = formatInfrastructureValidation(validation);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: validation
        };

      } catch (error) {
        return handleError(error, 'Failed to validate infrastructure consistency');
      }
    }
  );

  // Get acdev nodes specifically (your infrastructure)
  server.registerTool(
    'tailscale.acdev.nodes',
    {
      description: 'Get your acdev infrastructure nodes with SSH readiness analysis',
      inputSchema: z.object({}),
    },
    async () => {
      try {
        logger.info('ACDEV nodes status requested');

        const devices = await deps.tailscaleApi.getAcdevNodes();

        const summary = formatAcdevNodes(devices);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            acdevNodes: devices,
            count: devices.length,
            online: devices.filter(d => d.online).length,
            sshReady: devices.filter(d => d.online && !d.blocksIncomingConnections).length
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get ACDEV nodes');
      }
    }
  );

  logger.info('Tailscale tools registered successfully', {
    tools: [
      'tailscale.devices',
      'tailscale.device.get',
      'tailscale.mesh.status',
      'tailscale.acl.get',
      'tailscale.acl.update',
      'tailscale.device.routes',
      'tailscale.device.exit-node',
      'tailscale.device.approve',
      'tailscale.device.delete',
      'tailscale.dns',
      'tailscale.infrastructure.validate',
      'tailscale.acdev.nodes'
    ]
  });
}

// Formatting helper functions

function formatDeviceList(devices: TailscaleDevice[]): string {
  const online = devices.filter(d => d.online);
  const offline = devices.filter(d => !d.online);
  const acdevNodes = devices.filter(d => d.name.startsWith('acdev-'));
  const exitNodes = devices.filter(d => d.isExitNode);

  let summary = `# Tailscale Device Status\n\n`;
  summary += `**Total Devices:** ${devices.length}\n`;
  summary += `**Online:** ${online.length} | **Offline:** ${offline.length}\n`;
  summary += `**ACDEV Infrastructure:** ${acdevNodes.length} nodes\n`;
  summary += `**Exit Nodes:** ${exitNodes.length}\n\n`;

  if (acdevNodes.length > 0) {
    summary += `## 🏗️ ACDEV Infrastructure Nodes\n`;
    acdevNodes.forEach(device => {
      const status = device.online ? '🟢' : '🔴';
      const ssh = device.online && !device.blocksIncomingConnections ? '✅ SSH Ready' : '❌ SSH Blocked';
      summary += `- ${status} **${device.name}** (${device.ips[0]}) - ${ssh}\n`;
      if (device.isExitNode) {
        summary += `  - 🌐 Exit Node Active\n`;
      }
    });
    summary += `\n`;
  }

  // Show non-acdev devices
  const otherDevices = devices.filter(d => !d.name.startsWith('acdev-'));
  if (otherDevices.length > 0) {
    summary += `## 💻 Other Devices (${otherDevices.length})\n`;
    otherDevices.forEach(device => {
      const status = device.online ? '🟢' : '🔴';
      summary += `- ${status} **${device.name}** (${device.os}) - ${device.ips[0]}\n`;
    });
  }

  return summary;
}

function formatDeviceDetails(device: TailscaleDevice): string {
  const status = device.online ? '🟢 Online' : '🔴 Offline';
  const ssh = device.online && !device.blocksIncomingConnections ? '✅ SSH Ready' : '❌ SSH Blocked';
  const exitNode = device.isExitNode ? '🌐 Exit Node Active' : device.exitNodeOption ? '🌐 Exit Node Available' : '';

  let summary = `# Device: ${device.name}\n\n`;
  summary += `**Status:** ${status}\n`;
  summary += `**Hostname:** ${device.hostname}\n`;
  summary += `**Primary IP:** ${device.ips[0] || 'None'}\n`;
  summary += `**SSH Access:** ${ssh}\n`;
  summary += `**OS:** ${device.os}\n`;
  summary += `**Client Version:** ${device.clientVersion}\n`;
  summary += `**User:** ${device.user}\n`;
  if (exitNode) {
    summary += `**Exit Node:** ${exitNode}\n`;
  }
  summary += `**Created:** ${device.created.toISOString()}\n`;
  summary += `**Last Seen:** ${device.lastSeen.toISOString()}\n`;
  summary += `**Expires:** ${device.expires.toISOString()}\n`;
  summary += `**Key Expiry Disabled:** ${device.keyExpiryDisabled ? 'Yes' : 'No'}\n\n`;

  if (device.ips.length > 1) {
    summary += `## All IP Addresses\n`;
    device.ips.forEach(ip => {
      summary += `- ${ip}\n`;
    });
    summary += `\n`;
  }

  if (device.advertisedRoutes.length > 0) {
    summary += `## Advertised Routes\n`;
    device.advertisedRoutes.forEach(route => {
      summary += `- ${route}\n`;
    });
    summary += `\n`;
  }

  if (device.enabledRoutes.length > 0) {
    summary += `## Enabled Routes\n`;
    device.enabledRoutes.forEach(route => {
      summary += `- ${route}\n`;
    });
  }

  return summary;
}

function formatMeshStatus(meshStatus: any): string {
  const healthIcon = meshStatus.meshHealth === 'healthy' ? '✅' :
                    meshStatus.meshHealth === 'degraded' ? '⚠️' : '❌';

  let summary = `# Tailscale Mesh Status\n\n`;
  summary += `**Overall Health:** ${healthIcon} ${meshStatus.meshHealth.toUpperCase()}\n`;
  summary += `**Total Devices:** ${meshStatus.overview.totalDevices}\n`;
  summary += `**Online:** ${meshStatus.overview.onlineDevices} | **Offline:** ${meshStatus.overview.offlineDevices}\n`;
  summary += `**SSH Ready:** ${meshStatus.overview.sshReadyDevices}\n`;
  summary += `**Expiring Soon:** ${meshStatus.overview.expiringDevices}\n\n`;

  // Group devices by status
  const online = meshStatus.devices.filter((d: DeviceAuthStatus) => d.status === 'online');
  const offline = meshStatus.devices.filter((d: DeviceAuthStatus) => d.status === 'offline');
  const expired = meshStatus.devices.filter((d: DeviceAuthStatus) => d.status === 'expired');

  if (online.length > 0) {
    summary += `## 🟢 Online Devices (${online.length})\n`;
    online.forEach((deviceStatus: DeviceAuthStatus) => {
      const device = deviceStatus.device;
      const ssh = deviceStatus.sshAccessible ? '✅ SSH' : '❌ No SSH';
      summary += `- **${device.name}** (${device.ips[0]}) - ${ssh}\n`;
    });
    summary += `\n`;
  }

  if (offline.length > 0) {
    summary += `## 🔴 Offline Devices (${offline.length})\n`;
    offline.forEach((deviceStatus: DeviceAuthStatus) => {
      const device = deviceStatus.device;
      const lastSeen = formatDuration(Date.now() - device.lastSeen.getTime());
      summary += `- **${device.name}** (last seen: ${lastSeen} ago)\n`;
    });
    summary += `\n`;
  }

  if (expired.length > 0) {
    summary += `## ⚠️ Expired Devices (${expired.length})\n`;
    expired.forEach((deviceStatus: DeviceAuthStatus) => {
      const device = deviceStatus.device;
      summary += `- **${device.name}** (expired: ${device.expires.toISOString()})\n`;
    });
  }

  return summary;
}

function formatACLPolicy(policy: TailscaleACLPolicy): string {
  let summary = `# Tailscale ACL Policy\n\n`;
  summary += `**Version:** ${policy.version}\n\n`;

  if (Object.keys(policy.hosts).length > 0) {
    summary += `## Hosts (${Object.keys(policy.hosts).length})\n`;
    Object.entries(policy.hosts).forEach(([name, ip]) => {
      summary += `- **${name}:** ${ip}\n`;
    });
    summary += `\n`;
  }

  if (Object.keys(policy.groups).length > 0) {
    summary += `## Groups (${Object.keys(policy.groups).length})\n`;
    Object.entries(policy.groups).forEach(([name, members]) => {
      summary += `- **${name}:** ${Array.isArray(members) ? members.join(', ') : String(members)}\n`;
    });
    summary += `\n`;
  }

  if (policy.acls.length > 0) {
    summary += `## ACL Rules (${policy.acls.length})\n`;
    policy.acls.forEach((rule, index) => {
      summary += `### Rule ${index + 1}: ${rule.action.toUpperCase()}\n`;
      summary += `- **Source:** ${rule.src.join(', ')}\n`;
      summary += `- **Destination:** ${rule.dst.join(', ')}\n`;
      if (rule.proto) {
        summary += `- **Protocol:** ${rule.proto}\n`;
      }
      summary += `\n`;
    });
  }

  if (policy.ssh && policy.ssh.length > 0) {
    summary += `## SSH Rules (${policy.ssh.length})\n`;
    policy.ssh.forEach((rule, index) => {
      summary += `### SSH Rule ${index + 1}: ${rule.action.toUpperCase()}\n`;
      summary += `- **Source:** ${rule.src.join(', ')}\n`;
      summary += `- **Destination:** ${rule.dst.join(', ')}\n`;
      summary += `- **Users:** ${rule.users.join(', ')}\n\n`;
    });
  }

  return summary;
}

function formatRouteUpdate(deviceId: string, routes: string[]): string {
  return `# Device Routes Updated\n\n` +
    `**Device ID:** ${deviceId}\n` +
    `**Status:** ✅ Successfully updated\n` +
    `**Timestamp:** ${new Date().toISOString()}\n\n` +
    `## Routes (${routes.length})\n` +
    routes.map(route => `- ${route}`).join('\n') + '\n\n' +
    `Device is now advertising the configured subnet routes.`;
}

function formatExitNodeUpdate(deviceId: string, enabled: boolean): string {
  const action = enabled ? 'enabled' : 'disabled';
  const icon = enabled ? '🌐' : '🚫';

  return `# ${icon} Exit Node ${action.charAt(0).toUpperCase() + action.slice(1)}\n\n` +
    `**Device ID:** ${deviceId}\n` +
    `**Status:** ✅ Successfully ${action}\n` +
    `**Timestamp:** ${new Date().toISOString()}\n\n` +
    `${enabled
      ? 'Device is now advertising exit node routes (0.0.0.0/0, ::/0). Other devices can route all traffic through this node.'
      : 'Exit node functionality has been disabled. The device is no longer advertising default routes.'
    }`;
}

function formatDnsRecords(records: any[]): string {
  if (records.length === 0) {
    return `# Tailscale DNS Records\n\nNo DNS records found.`;
  }

  let summary = `# Tailscale DNS Records\n\n**Total Records:** ${records.length}\n\n`;

  records.forEach((record, index) => {
    summary += `## Record ${index + 1}\n`;
    summary += `- **FQDN:** ${record.fqdn}\n`;
    summary += `- **Type:** ${record.type}\n`;
    summary += `- **Value:** ${record.value}\n`;
    summary += `- **Nameserver:** ${record.nameserver}\n\n`;
  });

  return summary;
}

function formatInfrastructureValidation(validation: any): string {
  let summary = `# Infrastructure Validation Report\n\n`;

  const totalSshNodes = validation.matches.length + validation.sshOnly.length;
  const matchRate = totalSshNodes > 0 ? Math.round((validation.matches.length / totalSshNodes) * 100) : 0;

  summary += `**SSH Nodes:** ${totalSshNodes}\n`;
  summary += `**API Matches:** ${validation.matches.length} (${matchRate}%)\n`;
  summary += `**Inconsistencies:** ${validation.inconsistencies.length}\n\n`;

  if (validation.matches.length > 0) {
    summary += `## ✅ Matched Nodes (${validation.matches.length})\n`;
    validation.matches.forEach((match: any) => {
      const device = match.apiDevice;
      const status = device.online ? '🟢' : '🔴';
      summary += `- ${status} **${match.sshNode}** → ${device.name} (${device.ips[0]})\n`;
    });
    summary += `\n`;
  }

  if (validation.inconsistencies.length > 0) {
    summary += `## ⚠️ Inconsistencies (${validation.inconsistencies.length})\n`;
    validation.inconsistencies.forEach((issue: any) => {
      summary += `- **${issue.device}:** ${issue.issue}\n`;
    });
    summary += `\n`;
  }

  if (validation.sshOnly.length > 0) {
    summary += `## 🔍 SSH-Only (Not in API) (${validation.sshOnly.length})\n`;
    validation.sshOnly.forEach((node: string) => {
      summary += `- **${node}:** Configured in SSH but not found in Tailscale API\n`;
    });
    summary += `\n`;
  }

  if (validation.apiOnly.length > 0) {
    summary += `## 🆕 API-Only (Not in SSH) (${validation.apiOnly.length})\n`;
    validation.apiOnly.forEach((device: TailscaleDevice) => {
      const status = device.online ? '🟢' : '🔴';
      summary += `- ${status} **${device.name}** (${device.ips[0]}) - Found in API but not configured for SSH\n`;
    });
  }

  return summary;
}

function formatAcdevNodes(devices: TailscaleDevice[]): string {
  const online = devices.filter(d => d.online);
  const offline = devices.filter(d => !d.online);
  const sshReady = devices.filter(d => d.online && !d.blocksIncomingConnections);

  let summary = `# ACDEV Infrastructure Nodes\n\n`;
  summary += `**Total Nodes:** ${devices.length}\n`;
  summary += `**Online:** ${online.length} | **Offline:** ${offline.length}\n`;
  summary += `**SSH Ready:** ${sshReady.length}\n\n`;

  // Sort by node name for consistent ordering
  const sortedDevices = [...devices].sort((a, b) => a.name.localeCompare(b.name));

  sortedDevices.forEach(device => {
    const status = device.online ? '🟢 Online' : '🔴 Offline';
    const ssh = device.online && !device.blocksIncomingConnections ? '✅' : '❌';
    const role = device.name.includes('vmi04') ? ' (Jump Host)' :
                 device.name.includes('node') ? ' (Compute Node)' : ' (VM)';

    summary += `## ${device.name}${role}\n`;
    summary += `- **Status:** ${status}\n`;
    summary += `- **IP:** ${device.ips[0] || 'None'}\n`;
    summary += `- **SSH:** ${ssh} ${ssh === '✅' ? 'Ready' : 'Blocked'}\n`;
    summary += `- **Last Seen:** ${formatDuration(Date.now() - device.lastSeen.getTime())} ago\n`;
    if (device.isExitNode) {
      summary += `- **Exit Node:** 🌐 Active\n`;
    }
    summary += `\n`;
  });

  return summary;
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