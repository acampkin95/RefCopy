import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { z } from 'zod';
import type {
  ContaboApiService,
  ContaboInstance,
  ContaboSnapshot,
  ContaboVip,
  InstanceCreateRequest,
  InstanceActionRequest,
  ContaboHealthStatus,
  ContaboProduct,
  ContaboImage
} from '../services/contaboApiService.js';
import { logger } from '../utils/logger.js';

export interface ContaboToolDependencies {
  readonly contaboApi: ContaboApiService;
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

// Schema definitions for Contabo operations

const instanceGetSchema = z.object({
  instanceId: z.number().int().positive().describe('Contabo instance ID'),
});

const instanceCreateSchema = z.object({
  imageId: z.string().min(1).describe('Image ID to use (from available images)'),
  productId: z.string().min(1).describe('Product ID (VPS plan) to use'),
  region: z.string().min(1).describe('Region code (e.g., EU, US-central, US-west, SIN)'),
  displayName: z.string().optional().describe('Human-readable name for the instance'),
  sshKeys: z.array(z.number()).optional().describe('Array of SSH key IDs to install'),
  rootPassword: z.number().optional().describe('Secret ID for root password'),
  userData: z.string().optional().describe('Cloud-init script for instance customization'),
  period: z.number().optional().describe('Billing period (1 for monthly)')
});

const instanceActionSchema = z.object({
  instanceId: z.number().int().positive().describe('Instance ID to perform action on'),
  action: z.enum(['start', 'stop', 'restart', 'shutdown', 'rescue']).describe('Action to perform'),
  rootPassword: z.number().optional().describe('Secret ID for root password (rescue mode only)'),
  sshKeys: z.array(z.number()).optional().describe('SSH key IDs for rescue mode'),
  userData: z.string().optional().describe('Cloud-init script for rescue mode')
});

const instanceUpdateSchema = z.object({
  instanceId: z.number().int().positive().describe('Instance ID to update'),
  displayName: z.string().min(1).describe('New display name for the instance')
});

const snapshotCreateSchema = z.object({
  instanceId: z.number().int().positive().describe('Instance ID to snapshot'),
  name: z.string().min(1).max(255).describe('Snapshot name'),
  description: z.string().optional().describe('Optional snapshot description')
});

const snapshotRestoreSchema = z.object({
  snapshotId: z.string().min(1).describe('Snapshot ID to restore from'),
  instanceId: z.number().int().positive().describe('Target instance ID to restore to')
});

const vipAssignSchema = z.object({
  vipIp: z.string().ip().describe('VIP IP address to assign'),
  instanceId: z.number().int().positive().describe('Instance ID to assign VIP to')
});

const healthStatusSchema = z.object({
  includeTailscaleAnalysis: z.boolean().optional().default(false).describe('Include Tailscale integration analysis')
});

export function registerContaboTools(server: McpServer, deps: ContaboToolDependencies): void {

  // Get all VPS instances
  server.registerTool(
    'contabo.instances',
    {
      description: 'Get all Contabo VPS instances with status and configuration details',
      inputSchema: {
        refresh: z.boolean().optional().default(false).describe('Force refresh from API (bypasses cache)')
      },
    },
    async (params) => {
      try {
        const { refresh } = params;

        logger.info('Contabo instances list requested', { refresh });

        const instances = await deps.contaboApi.getInstances(refresh);

        const summary = formatInstanceList(instances);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            instances,
            summary: {
              total: instances.length,
              running: instances.filter(i => i.status === 'running').length,
              stopped: instances.filter(i => i.status === 'stopped').length,
              error: instances.filter(i => i.status === 'error').length,
              totalRamMb: instances.reduce((sum, i) => sum + (i.ramMb || 0), 0),
              totalCpuCores: instances.reduce((sum, i) => sum + (i.cpuCores || 0), 0)
            }
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get Contabo instances');
      }
    }
  );

  // Get specific instance
  server.registerTool(
    'contabo.instance.get',
    {
      description: 'Get detailed information about a specific Contabo instance',
      inputSchema: instanceGetSchema.shape,
    },
    async (params) => {
      try {
        const { instanceId } = params;

        logger.info('Contabo instance details requested', { instanceId });

        const instance = await deps.contaboApi.getInstance(instanceId);

        if (!instance) {
          return {
            content: [{
              type: 'text',
              text: `❌ Instance ${instanceId} not found`
            }],
            structuredContent: {
              found: false,
              instanceId
            }
          };
        }

        const summary = formatInstanceDetails(instance);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            instance,
            found: true
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get instance information');
      }
    }
  );

  // Create new instance
  server.registerTool(
    'contabo.instance.create',
    {
      description: '🚀 Create a new Contabo VPS instance',
      inputSchema: instanceCreateSchema.shape,
    },
    async (params) => {
      try {
        const request: InstanceCreateRequest = {
          imageId: params.imageId,
          productId: params.productId,
          region: params.region,
          displayName: params.displayName,
          sshKeys: params.sshKeys,
          rootPassword: params.rootPassword,
          userData: params.userData,
          period: params.period || 1
        };

        logger.info('Instance creation requested', request);

        const result = await deps.contaboApi.createInstance(request);

        const summary = formatInstanceCreated(result, request);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            ...result,
            success: true,
            request
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to create instance');
      }
    }
  );

  // Instance actions (start, stop, restart, etc.)
  server.registerTool(
    'contabo.instance.action',
    {
      description: 'Perform actions on Contabo instances (start, stop, restart, shutdown, rescue)',
      inputSchema: instanceActionSchema.shape,
    },
    async (params) => {
      try {
        const request: InstanceActionRequest = {
          instanceId: params.instanceId,
          action: params.action,
          rootPassword: params.rootPassword,
          sshKeys: params.sshKeys,
          userData: params.userData
        };

        logger.info('Instance action requested', request);

        await deps.contaboApi.performInstanceAction(request);

        const summary = formatInstanceAction(request);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            instanceId: request.instanceId,
            action: request.action,
            success: true,
            timestamp: new Date().toISOString()
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to perform instance action');
      }
    }
  );

  // Update instance
  server.registerTool(
    'contabo.instance.update',
    {
      description: 'Update Contabo instance configuration (display name, etc.)',
      inputSchema: instanceUpdateSchema.shape,
    },
    async (params) => {
      try {
        const { instanceId, displayName } = params;

        logger.info('Instance update requested', { instanceId, displayName });

        await deps.contaboApi.updateInstance(instanceId, { displayName });

        const summary = `# Instance Updated\n\n` +
          `**Instance ID:** ${instanceId}\n` +
          `**New Display Name:** ${displayName}\n` +
          `**Status:** ✅ Successfully updated\n` +
          `**Timestamp:** ${new Date().toISOString()}\n\n` +
          `Instance configuration has been updated successfully.`;

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            instanceId,
            displayName,
            success: true,
            timestamp: new Date().toISOString()
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to update instance');
      }
    }
  );

  // Cancel instance
  server.registerTool(
    'contabo.instance.cancel',
    {
      description: '⚠️ Cancel/delete a Contabo instance (PERMANENT - cannot be undone!)',
      inputSchema: instanceGetSchema.shape,
    },
    async (params) => {
      try {
        const { instanceId } = params;

        logger.warn('Instance cancellation requested - PERMANENT ACTION', { instanceId });

        await deps.contaboApi.cancelInstance(instanceId);

        const summary = `# ⚠️ Instance Canceled\n\n` +
          `**Instance ID:** ${instanceId}\n` +
          `**Status:** ✅ Successfully canceled\n` +
          `**Timestamp:** ${new Date().toISOString()}\n\n` +
          `**⚠️ WARNING:** This action is permanent and cannot be undone.\n` +
          `The instance has been marked for deletion and will be removed from your account.`;

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            instanceId,
            canceled: true,
            timestamp: new Date().toISOString()
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to cancel instance');
      }
    }
  );

  // Get snapshots
  server.registerTool(
    'contabo.snapshots',
    {
      description: 'Get Contabo instance snapshots',
      inputSchema: z.object({
        instanceId: z.number().optional().describe('Filter by specific instance ID')
      }),
    },
    async (params) => {
      try {
        const { instanceId } = params;

        logger.info('Snapshots list requested', { instanceId });

        const snapshots = await deps.contaboApi.getSnapshots(instanceId);

        const summary = formatSnapshotList(snapshots);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            snapshots,
            count: snapshots.length,
            filteredByInstance: instanceId
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get snapshots');
      }
    }
  );

  // Create snapshot
  server.registerTool(
    'contabo.snapshot.create',
    {
      description: 'Create a snapshot backup of a Contabo instance',
      inputSchema: snapshotCreateSchema.shape,
    },
    async (params) => {
      try {
        const { instanceId, name, description } = params;

        logger.info('Snapshot creation requested', { instanceId, name });

        const result = await deps.contaboApi.createSnapshot(instanceId, name, description);

        const summary = formatSnapshotCreated(result, { instanceId, name, description });

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            ...result,
            instanceId,
            name,
            description,
            success: true,
            timestamp: new Date().toISOString()
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to create snapshot');
      }
    }
  );

  // Restore snapshot
  server.registerTool(
    'contabo.snapshot.restore',
    {
      description: '⚠️ Restore instance from snapshot (will overwrite current instance data!)',
      inputSchema: snapshotRestoreSchema.shape,
    },
    async (params) => {
      try {
        const { snapshotId, instanceId } = params;

        logger.warn('Snapshot restore requested - DATA OVERWRITE', { snapshotId, instanceId });

        await deps.contaboApi.restoreSnapshot(snapshotId, instanceId);

        const summary = `# ⚠️ Snapshot Restored\n\n` +
          `**Snapshot ID:** ${snapshotId}\n` +
          `**Target Instance:** ${instanceId}\n` +
          `**Status:** ✅ Successfully restored\n` +
          `**Timestamp:** ${new Date().toISOString()}\n\n` +
          `**⚠️ WARNING:** Instance data has been overwritten with snapshot data.\n` +
          `Any changes made since the snapshot was created have been lost.`;

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            snapshotId,
            instanceId,
            restored: true,
            timestamp: new Date().toISOString()
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to restore snapshot');
      }
    }
  );

  // Get VIPs
  server.registerTool(
    'contabo.vips',
    {
      description: 'Get Contabo Virtual IP addresses and their assignments',
      inputSchema: {},
    },
    async () => {
      try {
        logger.info('VIPs list requested');

        const vips = await deps.contaboApi.getVips();

        const summary = formatVipList(vips);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            vips,
            count: vips.length,
            assigned: vips.filter(v => v.resourceId).length,
            unassigned: vips.filter(v => !v.resourceId).length
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get VIPs');
      }
    }
  );

  // Assign VIP
  server.registerTool(
    'contabo.vip.assign',
    {
      description: 'Assign a Virtual IP address to a Contabo instance',
      inputSchema: vipAssignSchema.shape,
    },
    async (params) => {
      try {
        const { vipIp, instanceId } = params;

        logger.info('VIP assignment requested', { vipIp, instanceId });

        await deps.contaboApi.assignVip(vipIp, instanceId);

        const summary = `# VIP Assigned\n\n` +
          `**VIP Address:** ${vipIp}\n` +
          `**Instance ID:** ${instanceId}\n` +
          `**Status:** ✅ Successfully assigned\n` +
          `**Timestamp:** ${new Date().toISOString()}\n\n` +
          `The Virtual IP address is now active on the specified instance.`;

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            vipIp,
            instanceId,
            assigned: true,
            timestamp: new Date().toISOString()
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to assign VIP');
      }
    }
  );

  // Get audit logs
  server.registerTool(
    'contabo.audits',
    {
      description: 'Get audit logs for Contabo instance operations',
      inputSchema: z.object({
        instanceId: z.number().optional().describe('Filter by specific instance ID'),
        limit: z.number().int().min(1).max(100).optional().default(25).describe('Maximum number of entries to return')
      }),
    },
    async (params) => {
      try {
        const { instanceId, limit } = params;

        logger.info('Audit logs requested', { instanceId, limit });

        const audits = await deps.contaboApi.getInstanceAudits(instanceId, limit);

        const summary = formatAuditList(audits);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            audits,
            count: audits.length,
            filteredByInstance: instanceId,
            limit
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get audit logs');
      }
    }
  );

  // Get available products
  server.registerTool(
    'contabo.products',
    {
      description: 'Get available Contabo VPS products/plans for new instance creation',
      inputSchema: {},
    },
    async () => {
      try {
        logger.info('Products list requested');

        const products = await deps.contaboApi.getProducts();

        const summary = formatProductList(products);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            products,
            count: products.length
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get products');
      }
    }
  );

  // Get available images
  server.registerTool(
    'contabo.images',
    {
      description: 'Get available OS images for Contabo instance deployment',
      inputSchema: {},
    },
    async () => {
      try {
        logger.info('Images list requested');

        const images = await deps.contaboApi.getImages();

        const summary = formatImageList(images);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            images,
            count: images.length,
            standardImages: images.filter(i => i.standardImage).length,
            customImages: images.filter(i => !i.standardImage).length
          }
        };

      } catch (error) {
        return handleError(error, 'Failed to get images');
      }
    }
  );

  // Get comprehensive health status
  server.registerTool(
    'contabo.health.status',
    {
      description: 'Get comprehensive health status of all Contabo infrastructure with optional Tailscale integration analysis',
      inputSchema: healthStatusSchema.shape,
    },
    async (params) => {
      try {
        const { includeTailscaleAnalysis } = params;

        logger.info('Health status requested', { includeTailscaleAnalysis });

        // For Tailscale integration, we'd need to access the Tailscale API service
        // For now, we'll get basic health status
        const healthStatus = await deps.contaboApi.getHealthStatus();

        const summary = formatHealthStatus(healthStatus);

        return {
          content: [{
            type: 'text' as const,
            text: summary
          }],
          structuredContent: healthStatus as unknown as Record<string, unknown>
        };

      } catch (error) {
        return handleError(error, 'Failed to get health status');
      }
    }
  );

  logger.info('Contabo tools registered successfully', {
    tools: [
      'contabo.instances',
      'contabo.instance.get',
      'contabo.instance.create',
      'contabo.instance.action',
      'contabo.instance.update',
      'contabo.instance.cancel',
      'contabo.snapshots',
      'contabo.snapshot.create',
      'contabo.snapshot.restore',
      'contabo.vips',
      'contabo.vip.assign',
      'contabo.audits',
      'contabo.products',
      'contabo.images',
      'contabo.health.status'
    ]
  });
}

// Formatting helper functions

function formatInstanceList(instances: ContaboInstance[]): string {
  const running = instances.filter(i => i.status === 'running');
  const stopped = instances.filter(i => i.status === 'stopped');
  const error = instances.filter(i => i.status === 'error');

  let summary = `# Contabo VPS Instances\n\n`;
  summary += `**Total Instances:** ${instances.length}\n`;
  summary += `**Running:** ${running.length} | **Stopped:** ${stopped.length} | **Error:** ${error.length}\n`;

  if (instances.length > 0) {
    const totalRam = instances.reduce((sum, i) => sum + (i.ramMb || 0), 0);
    const totalCpu = instances.reduce((sum, i) => sum + (i.cpuCores || 0), 0);
    summary += `**Total Resources:** ${Math.round(totalRam / 1024)} GB RAM, ${totalCpu} CPU cores\n\n`;
  }

  if (running.length > 0) {
    summary += `## 🟢 Running Instances (${running.length})\n`;
    running.forEach(instance => {
      const specs = getInstanceSpecs(instance);
      summary += `- **${instance.displayName || `Instance ${instance.instanceId}`}** (ID: ${instance.instanceId})\n`;
      summary += `  - Product: ${instance.productId} | Region: ${instance.region}\n`;
      summary += `  - Resources: ${specs}\n`;
      if (instance.ipConfig?.v4?.ip) {
        summary += `  - IP: ${instance.ipConfig.v4.ip}\n`;
      }
    });
    summary += `\n`;
  }

  if (stopped.length > 0) {
    summary += `## 🔴 Stopped Instances (${stopped.length})\n`;
    stopped.forEach(instance => {
      summary += `- **${instance.displayName || `Instance ${instance.instanceId}`}** (ID: ${instance.instanceId})\n`;
      summary += `  - Product: ${instance.productId} | Region: ${instance.region}\n`;
    });
    summary += `\n`;
  }

  if (error.length > 0) {
    summary += `## ❌ Error State Instances (${error.length})\n`;
    error.forEach(instance => {
      summary += `- **${instance.displayName || `Instance ${instance.instanceId}`}** (ID: ${instance.instanceId})\n`;
      summary += `  - Status: ${instance.status} | Product: ${instance.productId}\n`;
    });
  }

  return summary;
}

function formatInstanceDetails(instance: ContaboInstance): string {
  const status = getStatusIcon(instance.status);
  const specs = getInstanceSpecs(instance);

  let summary = `# Instance: ${instance.displayName || `Instance ${instance.instanceId}`}\n\n`;
  summary += `**Status:** ${status} ${instance.status.toUpperCase()}\n`;
  summary += `**Instance ID:** ${instance.instanceId}\n`;
  summary += `**Product:** ${instance.productId}\n`;
  summary += `**Region:** ${instance.region}\n`;
  summary += `**OS Type:** ${instance.osType}\n`;
  summary += `**Resources:** ${specs}\n`;
  summary += `**Created:** ${instance.createdDate.toISOString()}\n`;

  if (instance.ipConfig?.v4) {
    summary += `\n## Network Configuration\n`;
    summary += `- **IPv4:** ${instance.ipConfig.v4.ip}\n`;
    summary += `- **Netmask:** ${instance.ipConfig.v4.netmask}\n`;
    summary += `- **Gateway:** ${instance.ipConfig.v4.gateway}\n`;

    if (instance.ipConfig.v6) {
      summary += `- **IPv6:** ${instance.ipConfig.v6.ip}\n`;
    }
  }

  if (instance.macAddress) {
    summary += `- **MAC Address:** ${instance.macAddress}\n`;
  }

  if (instance.sshKeys.length > 0) {
    summary += `\n## SSH Configuration\n`;
    summary += `**SSH Keys:** ${instance.sshKeys.length} key(s) installed\n`;
  }

  if (instance.addOns.length > 0) {
    summary += `\n## Add-ons\n`;
    instance.addOns.forEach(addon => {
      summary += `- Add-on ${addon.id}: Quantity ${addon.quantity}\n`;
    });
  }

  return summary;
}

function formatInstanceCreated(result: { instanceId: number; createdDate: Date }, request: any): string {
  return `# 🚀 Instance Created Successfully\n\n` +
    `**Instance ID:** ${result.instanceId}\n` +
    `**Created Date:** ${result.createdDate.toISOString()}\n` +
    `**Image:** ${request.imageId}\n` +
    `**Product:** ${request.productId}\n` +
    `**Region:** ${request.region}\n` +
    `${request.displayName ? `**Display Name:** ${request.displayName}\n` : ''}` +
    `\nInstance is being provisioned and will be available shortly.`;
}

function formatInstanceAction(request: InstanceActionRequest): string {
  const actionPast = {
    start: 'started',
    stop: 'stopped',
    restart: 'restarted',
    shutdown: 'shut down',
    rescue: 'placed in rescue mode'
  };

  const actionIcon = {
    start: '▶️',
    stop: '⏹️',
    restart: '🔄',
    shutdown: '⏸️',
    rescue: '🛠️'
  };

  return `# ${actionIcon[request.action]} Instance ${actionPast[request.action]}\n\n` +
    `**Instance ID:** ${request.instanceId}\n` +
    `**Action:** ${request.action.toUpperCase()}\n` +
    `**Status:** ✅ Successfully ${actionPast[request.action]}\n` +
    `**Timestamp:** ${new Date().toISOString()}\n\n` +
    `${request.action === 'rescue' ? 'Instance is now in rescue mode. You can access it to perform maintenance or recovery operations.' : `Instance has been ${actionPast[request.action]} successfully.`}`;
}

function formatSnapshotList(snapshots: ContaboSnapshot[]): string {
  if (snapshots.length === 0) {
    return `# Contabo Snapshots\n\nNo snapshots found.`;
  }

  let summary = `# Contabo Snapshots\n\n**Total Snapshots:** ${snapshots.length}\n\n`;

  // Group by instance
  const snapshotsByInstance = new Map<number, ContaboSnapshot[]>();
  snapshots.forEach(snapshot => {
    if (!snapshotsByInstance.has(snapshot.instanceId)) {
      snapshotsByInstance.set(snapshot.instanceId, []);
    }
    snapshotsByInstance.get(snapshot.instanceId)!.push(snapshot);
  });

  for (const [instanceId, instanceSnapshots] of snapshotsByInstance.entries()) {
    summary += `## Instance ${instanceId} (${instanceSnapshots.length} snapshots)\n`;
    instanceSnapshots.forEach(snapshot => {
      summary += `- **${snapshot.name}** (ID: ${snapshot.snapshotId})\n`;
      summary += `  - Created: ${snapshot.createdDate.toISOString()}\n`;
      summary += `  - Size: ${snapshot.imageSize}\n`;
      if (snapshot.description) {
        summary += `  - Description: ${snapshot.description}\n`;
      }
      if (snapshot.autoDeleteDate) {
        summary += `  - Auto-delete: ${snapshot.autoDeleteDate.toISOString()}\n`;
      }
    });
    summary += `\n`;
  }

  return summary;
}

function formatSnapshotCreated(result: { snapshotId: string }, details: any): string {
  return `# 📸 Snapshot Created Successfully\n\n` +
    `**Snapshot ID:** ${result.snapshotId}\n` +
    `**Instance ID:** ${details.instanceId}\n` +
    `**Name:** ${details.name}\n` +
    `${details.description ? `**Description:** ${details.description}\n` : ''}` +
    `**Created:** ${new Date().toISOString()}\n\n` +
    `Snapshot has been created and can be used for instance restoration or cloning.`;
}

function formatVipList(vips: ContaboVip[]): string {
  if (vips.length === 0) {
    return `# Contabo Virtual IPs\n\nNo Virtual IP addresses found.`;
  }

  const assigned = vips.filter(v => v.resourceId);
  const unassigned = vips.filter(v => !v.resourceId);

  let summary = `# Contabo Virtual IP Addresses\n\n`;
  summary += `**Total VIPs:** ${vips.length}\n`;
  summary += `**Assigned:** ${assigned.length} | **Unassigned:** ${unassigned.length}\n\n`;

  if (assigned.length > 0) {
    summary += `## 🔗 Assigned VIPs (${assigned.length})\n`;
    assigned.forEach(vip => {
      summary += `- **${vip.ip}** → ${vip.resourceDisplayName} (ID: ${vip.resourceId})\n`;
      summary += `  - Type: ${vip.resourceType}\n`;
      if (vip.assignedDate) {
        summary += `  - Assigned: ${vip.assignedDate.toISOString()}\n`;
      }
      if (vip.datacenterName) {
        summary += `  - Datacenter: ${vip.datacenterName}\n`;
      }
    });
    summary += `\n`;
  }

  if (unassigned.length > 0) {
    summary += `## 🔓 Unassigned VIPs (${unassigned.length})\n`;
    unassigned.forEach(vip => {
      summary += `- **${vip.ip}** (Available)\n`;
      if (vip.datacenterName) {
        summary += `  - Datacenter: ${vip.datacenterName}\n`;
      }
    });
  }

  return summary;
}

function formatAuditList(audits: any[]): string {
  if (audits.length === 0) {
    return `# Contabo Audit Logs\n\nNo audit entries found.`;
  }

  let summary = `# Contabo Audit Logs\n\n**Total Entries:** ${audits.length}\n\n`;

  audits.forEach((audit, index) => {
    summary += `## ${index + 1}. ${audit.action} (Instance ${audit.instanceId})\n`;
    summary += `- **User:** ${audit.username}\n`;
    summary += `- **Timestamp:** ${audit.timestamp.toISOString()}\n`;
    summary += `- **Request ID:** ${audit.requestId}\n`;
    if (audit.traceId) {
      summary += `- **Trace ID:** ${audit.traceId}\n`;
    }
    if (audit.changes && Object.keys(audit.changes).length > 0) {
      summary += `- **Changes:** ${JSON.stringify(audit.changes, null, 2)}\n`;
    }
    summary += `\n`;
  });

  return summary;
}

function formatProductList(products: ContaboProduct[]): string {
  if (products.length === 0) {
    return `# Contabo Products\n\nNo products available.`;
  }

  let summary = `# Contabo VPS Products\n\n**Available Products:** ${products.length}\n\n`;

  products.forEach(product => {
    const specs = product.specifications;
    const pricing = product.prices.find(p => p.period === 'monthly') || product.prices[0];

    summary += `## ${product.name} (${product.productId})\n`;
    summary += `${product.description}\n\n`;
    summary += `**Specifications:**\n`;
    summary += `- **CPU:** ${specs.cpuCores} cores (${specs.cpuThreads} threads) @ ${specs.cpuFrequency}\n`;
    summary += `- **RAM:** ${Math.round(specs.ramMb / 1024)} GB\n`;
    summary += `- **Storage:** ${specs.diskGb} GB\n`;
    summary += `- **Network:** ${specs.networkSpeedMbps} Mbps\n`;

    if (pricing) {
      summary += `- **Price:** ${pricing.price} ${pricing.currency}/${pricing.period}\n`;
    }
    summary += `\n`;
  });

  return summary;
}

function formatImageList(images: ContaboImage[]): string {
  if (images.length === 0) {
    return `# Contabo Images\n\nNo images available.`;
  }

  const standardImages = images.filter(i => i.standardImage);
  const customImages = images.filter(i => !i.standardImage);

  let summary = `# Contabo OS Images\n\n`;
  summary += `**Total Images:** ${images.length}\n`;
  summary += `**Standard Images:** ${standardImages.length} | **Custom Images:** ${customImages.length}\n\n`;

  if (standardImages.length > 0) {
    summary += `## 📀 Standard Images (${standardImages.length})\n`;
    const imagesByOs = new Map<string, ContaboImage[]>();
    standardImages.forEach(image => {
      if (!imagesByOs.has(image.osType)) {
        imagesByOs.set(image.osType, []);
      }
      imagesByOs.get(image.osType)!.push(image);
    });

    for (const [osType, osImages] of imagesByOs.entries()) {
      summary += `### ${osType}\n`;
      osImages.forEach(image => {
        summary += `- **${image.name}** (${image.imageId})\n`;
        summary += `  - Version: ${image.version}\n`;
        summary += `  - Size: ${Math.round(image.sizeMb / 1024)} GB\n`;
        summary += `  - Format: ${image.format.toUpperCase()}\n`;
      });
      summary += `\n`;
    }
  }

  if (customImages.length > 0) {
    summary += `## 🛠️ Custom Images (${customImages.length})\n`;
    customImages.forEach(image => {
      summary += `- **${image.name}** (${image.imageId})\n`;
      summary += `  - Status: ${image.status}\n`;
      summary += `  - Size: ${Math.round(image.sizeMb / 1024)} GB\n`;
      summary += `  - Uploaded: ${image.uploadedDate.toISOString()}\n`;
      if (image.description) {
        summary += `  - Description: ${image.description}\n`;
      }
    });
  }

  return summary;
}

function formatHealthStatus(health: ContaboHealthStatus): string {
  const healthIcon = health.overall === 'healthy' ? '✅' :
                    health.overall === 'degraded' ? '⚠️' : '❌';

  let summary = `# Contabo Infrastructure Health\n\n`;
  summary += `**Overall Status:** ${healthIcon} ${health.overall.toUpperCase()}\n`;
  summary += `**Total Instances:** ${health.summary.total}\n`;
  summary += `**Running:** ${health.summary.running} | **Stopped:** ${health.summary.stopped} | **Error:** ${health.summary.error}\n`;

  if (health.summary.tailscaleLinked > 0) {
    summary += `**Tailscale Linked:** ${health.summary.tailscaleLinked}\n`;
  }
  summary += `\n`;

  // Group instances by health status
  const healthyInstances = health.instances.filter(i => i.status === 'healthy');
  const degradedInstances = health.instances.filter(i => i.status === 'degraded');
  const unhealthyInstances = health.instances.filter(i => i.status === 'unhealthy');

  if (healthyInstances.length > 0) {
    summary += `## ✅ Healthy Instances (${healthyInstances.length})\n`;
    healthyInstances.forEach(item => {
      const instance = item.instance;
      summary += `- **${instance.displayName || `Instance ${instance.instanceId}`}** (${instance.status})\n`;
      if (item.tailscaleIntegration?.connected) {
        summary += `  - 🔗 Tailscale: ${item.tailscaleIntegration.tailscaleDevice}\n`;
      }
    });
    summary += `\n`;
  }

  if (degradedInstances.length > 0) {
    summary += `## ⚠️ Degraded Instances (${degradedInstances.length})\n`;
    degradedInstances.forEach(item => {
      const instance = item.instance;
      summary += `- **${instance.displayName || `Instance ${instance.instanceId}`}** (${instance.status})\n`;
      item.issues?.forEach(issue => {
        summary += `  - ❗ ${issue}\n`;
      });
    });
    summary += `\n`;
  }

  if (unhealthyInstances.length > 0) {
    summary += `## ❌ Unhealthy Instances (${unhealthyInstances.length})\n`;
    unhealthyInstances.forEach(item => {
      const instance = item.instance;
      summary += `- **${instance.displayName || `Instance ${instance.instanceId}`}** (${instance.status})\n`;
      item.issues?.forEach(issue => {
        summary += `  - ❌ ${issue}\n`;
      });
    });
  }

  return summary;
}

function getStatusIcon(status: string): string {
  switch (status) {
    case 'running': return '🟢';
    case 'stopped': return '🔴';
    case 'starting': return '🟡';
    case 'stopping': return '🟠';
    case 'error': return '❌';
    case 'installing': return '⚙️';
    default: return '⚪';
  }
}

function getInstanceSpecs(instance: ContaboInstance): string {
  const ram = instance.ramMb ? `${Math.round(instance.ramMb / 1024)} GB RAM` : '';
  const cpu = instance.cpuCores ? `${instance.cpuCores} CPU` : '';
  const disk = instance.diskGb ? `${instance.diskGb} GB` : '';

  return [ram, cpu, disk].filter(Boolean).join(', ') || 'Unknown';
}