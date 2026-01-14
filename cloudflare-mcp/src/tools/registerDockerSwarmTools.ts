/**
 * Docker Swarm Management MCP Tools
 * Comprehensive Docker Swarm cluster management and service orchestration
 */

import { z } from 'zod';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import type { TraefikSwarmManager } from '../services/traefikSwarmManager.js';
import { logger } from '../utils/logger.js';

// Dependencies interface
export interface DockerSwarmToolDependencies {
  readonly traefikSwarmManager: TraefikSwarmManager;
}

// Common schemas
const serviceNameSchema = z.string().min(1).describe('Docker service name');
const replicasSchema = z.number().min(0).max(100).describe('Number of service replicas');

// Formatters for consistent output display
function formatSwarmCluster(status: any): string {
  return `🐳 **Docker Swarm Cluster Status**

**Cluster Health**
• Status: ${status.healthy ? '✅ Healthy' : '❌ Unhealthy'}
• Total Services: ${status.services}
• Total Nodes: ${status.nodes.length}

**Node Distribution**
• Manager Nodes: ${status.leaders} 🎯
• Worker Nodes: ${status.workers} ⚙️
• Active Nodes: ${status.nodes.filter((n: any) => n.status === 'ready').length}/${status.nodes.length}

**Node Details**
${status.nodes.map((node: any) => {
  const roleIcon = node.role === 'manager' ? '🎯' : '⚙️';
  const statusIcon = node.status === 'ready' ? '🟢' : node.status === 'down' ? '🔴' : '🟡';
  const availIcon = node.availability === 'active' ? '▶️' : node.availability === 'drain' ? '⏸️' : '⏹️';

  return `${statusIcon} ${roleIcon} ${availIcon} **${node.hostname}** (${node.address})
   Platform: ${node.platform.os}/${node.platform.architecture}
   CPU: ${(node.resources.nanoCpus / 1e9).toFixed(1)} cores | Memory: ${(node.resources.memoryBytes / 1e9).toFixed(1)}GB`;
}).join('\n\n')}`;
}

function formatServiceList(services: any[]): string {
  if (services.length === 0) {
    return '🐳 **Docker Swarm Services**\n\nNo services found in the cluster.';
  }

  return `🐳 **Docker Swarm Services** (${services.length} services)

${services.map(service => {
  const modeIcon = service.mode === 'replicated' ? '🔄' : '🌍';
  const replicaInfo = service.mode === 'replicated' ? ` (${service.replicas || 0} replicas)` : ' (global)';

  return `${modeIcon} **${service.name}**${replicaInfo}
   Image: ${service.image}
   Networks: ${service.networks.join(', ') || 'None'}
   Labels: ${Object.keys(service.labels || {}).length} labels
   ${service.constraints?.length ? `Constraints: ${service.constraints.join(', ')}` : ''}`;
}).join('\n\n')}`;
}

function formatServiceHealth(health: any): string {
  if (!health) {
    return '❌ **Service not found**';
  }

  const healthIcon = health.healthy ? '✅' : '❌';
  const replicaStatus = `${health.replicas.healthy}/${health.replicas.desired}`;

  return `${healthIcon} **Service Health: ${health.service.name}**

**Replica Status**
• Desired: ${health.replicas.desired}
• Running: ${health.replicas.running}
• Healthy: ${health.replicas.healthy}
• Health Ratio: ${replicaStatus}

**Service Configuration**
• Domain: ${health.service.domain}
• Protocol: ${health.service.protocol}:${health.service.port}
• Networks: ${health.service.networks.join(', ')}

**Task Distribution**
${health.nodes.map((node: any) =>
  `• ${node.hostname}: ${node.status}`
).join('\n')}`;
}

function formatServiceScaling(result: any, serviceName: string, replicas: number): string {
  const successIcon = result.success ? '✅' : '❌';

  return `${successIcon} **Service Scaling: ${serviceName}**

Target Replicas: ${replicas}
Status: ${result.success ? 'Scaling initiated' : 'Failed to scale'}

${result.message || 'Service scaling operation completed successfully.'}`;
}

/**
 * Register all Docker Swarm Management MCP Tools
 */
export function registerDockerSwarmTools(server: McpServer, deps: DockerSwarmToolDependencies): void {
  logger.info('Registering Docker Swarm Management MCP tools');

  // 1. Swarm Cluster Status Tool
  server.registerTool('docker.swarm.cluster-status', {
    description: '🐳 Get comprehensive Docker Swarm cluster status and health',
    inputSchema: z.object({})
  }, async (params) => {
    try {
      const status = await deps.traefikSwarmManager.getClusterStatus();

      return {
        content: [{
          type: 'text' as const,
          text: formatSwarmCluster(status)
        }],
        structuredContent: status
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Docker Swarm cluster status failed', { error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to get Swarm cluster status**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 2. List Swarm Services Tool
  server.registerTool('docker.swarm.services.list', {
    description: '📋 List all services in the Docker Swarm cluster',
    inputSchema: z.object({
      filter: z.object({
        domain: z.string().optional().describe('Filter by domain name'),
        protocol: z.enum(['http', 'https', 'tcp', 'udp']).optional().describe('Filter by protocol')
      }).optional().describe('Optional filters for service listing')
    })
  }, async (params) => {
    try {
      const services = deps.traefikSwarmManager.listServices(params.filter);

      return {
        content: [{
          type: 'text' as const,
          text: formatServiceList(services)
        }],
        structuredContent: { services, filters: params.filter }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Docker Swarm services list failed', { error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to list Swarm services**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 3. Service Health Check Tool
  server.registerTool('docker.swarm.service.health', {
    description: '🏥 Get detailed health status for a Docker Swarm service',
    inputSchema: z.object({
      serviceId: z.string().min(1).describe('Service ID to check health for')
    })
  }, async (params) => {
    try {
      const health = await deps.traefikSwarmManager.getServiceHealth(params.serviceId);

      return {
        content: [{
          type: 'text' as const,
          text: formatServiceHealth(health)
        }],
        structuredContent: health as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Docker Swarm service health check failed', { serviceId: params.serviceId, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to check service health for ${params.serviceId}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 4. Scale Service Tool
  server.registerTool('docker.swarm.service.scale', {
    description: '📏 Scale a Docker Swarm service up or down',
    inputSchema: z.object({
      serviceId: z.string().min(1).describe('Service ID to scale'),
      replicas: replicasSchema
    })
  }, async (params) => {
    try {
      await deps.traefikSwarmManager.scaleService(params.serviceId, params.replicas);

      return {
        content: [{
          type: 'text' as const,
          text: formatServiceScaling({ success: true }, params.serviceId, params.replicas)
        }],
        structuredContent: {
          serviceId: params.serviceId,
          replicas: params.replicas,
          success: true,
          timestamp: new Date().toISOString()
        }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Docker Swarm service scaling failed', {
        serviceId: params.serviceId,
        replicas: params.replicas,
        error: errorMsg
      });

      return {
        content: [{
          type: 'text' as const,
          text: formatServiceScaling({ success: false, message: errorMsg }, params.serviceId, params.replicas)
        }],
        isError: true
      };
    }
  });

  // 5. Create Traefik Service Tool
  server.registerTool('docker.swarm.traefik.create-service', {
    description: '🚀 Create a new Traefik-enabled service in Docker Swarm with automatic DNS and SSL',
    inputSchema: z.object({
      name: serviceNameSchema,
      domain: z.string().min(1).describe('Domain name for the service'),
      protocol: z.enum(['http', 'https', 'tcp', 'udp']).default('https').describe('Service protocol'),
      port: z.number().min(1).max(65535).describe('Service port'),
      replicas: replicasSchema.default(3),
      image: z.string().min(1).default('nginx:alpine').describe('Docker image to deploy'),
      networks: z.array(z.string()).default(['traefik-public']).describe('Docker networks to attach to'),
      healthCheck: z.object({
        path: z.string().default('/health').describe('Health check path'),
        interval: z.string().default('30s').describe('Check interval')
      }).optional(),
      middleware: z.array(z.string()).optional().describe('Traefik middleware names'),
      tls: z.object({
        enabled: z.boolean().default(true),
        certResolver: z.string().optional().describe('Certificate resolver name')
      }).optional()
    })
  }, async (params) => {
    try {
      const service = await deps.traefikSwarmManager.createService({
        name: params.name,
        domain: params.domain,
        protocol: params.protocol,
        port: params.port,
        replicas: params.replicas,
        networks: params.networks,
        healthCheck: params.healthCheck,
        middleware: params.middleware,
        tls: params.tls
      });

      return {
        content: [{
          type: 'text' as const,
          text: `🚀 **Created Traefik Service: ${service.name}**

**Service Details**
• Domain: ${service.domain}
• Protocol: ${service.protocol}:${service.port}
• Replicas: ${service.replicas}
• Networks: ${service.networks.join(', ')}

**Traefik Configuration**
• TLS Enabled: ${service.tls?.enabled ? '✅' : '❌'}
• Health Check: ${service.healthCheck?.path || 'None'}
• Middleware: ${service.middleware?.join(', ') || 'None'}

**Service ID**: ${service.id}`
        }],
        structuredContent: service as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Docker Swarm Traefik service creation failed', { name: params.name, error: errorMsg });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to create Traefik service: ${params.name}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 6. Update Traefik Service Tool
  server.registerTool('docker.swarm.traefik.update-service', {
    description: '🔄 Update an existing Traefik-enabled service configuration',
    inputSchema: z.object({
      serviceId: z.string().min(1).describe('Service ID to update'),
      updates: z.object({
        domain: z.string().optional().describe('New domain name'),
        replicas: replicasSchema.optional(),
        port: z.number().min(1).max(65535).optional(),
        middleware: z.array(z.string()).optional(),
        tls: z.object({
          enabled: z.boolean(),
          certResolver: z.string().optional()
        }).optional()
      }).describe('Service updates to apply')
    })
  }, async (params) => {
    try {
      const updatedService = await deps.traefikSwarmManager.updateService(params.serviceId, params.updates);

      return {
        content: [{
          type: 'text' as const,
          text: `🔄 **Updated Traefik Service: ${updatedService.name}**

**Updated Configuration**
• Domain: ${updatedService.domain}
• Protocol: ${updatedService.protocol}:${updatedService.port}
• Replicas: ${updatedService.replicas}

**Service ID**: ${updatedService.id}`
        }],
        structuredContent: updatedService as unknown as Record<string, unknown>
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Docker Swarm Traefik service update failed', {
        serviceId: params.serviceId,
        error: errorMsg
      });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to update Traefik service: ${params.serviceId}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  // 7. Delete Traefik Service Tool
  server.registerTool('docker.swarm.traefik.delete-service', {
    description: '🗑️ Delete a Traefik-enabled service from Docker Swarm',
    inputSchema: z.object({
      serviceId: z.string().min(1).describe('Service ID to delete')
    })
  }, async (params) => {
    try {
      await deps.traefikSwarmManager.deleteService(params.serviceId);

      return {
        content: [{
          type: 'text' as const,
          text: `🗑️ **Deleted Traefik Service**

Service ID: ${params.serviceId}
Status: Successfully removed from Swarm cluster

**Cleanup Completed:**
• Service removed from Docker Swarm
• DNS records cleaned up
• SSL certificates preserved for reuse`
        }],
        structuredContent: {
          serviceId: params.serviceId,
          deleted: true,
          timestamp: new Date().toISOString()
        }
      };
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      logger.error('Docker Swarm Traefik service deletion failed', {
        serviceId: params.serviceId,
        error: errorMsg
      });

      return {
        content: [{
          type: 'text' as const,
          text: `❌ **Failed to delete Traefik service: ${params.serviceId}**\n\nError: ${errorMsg}`
        }],
        isError: true
      };
    }
  });

  logger.info('Docker Swarm Management MCP tools registered successfully', {
    toolsCount: 7,
    categories: ['Cluster Management', 'Service Management', 'Traefik Integration'],
    capabilities: ['Status Monitoring', 'Service Scaling', 'Health Checks', 'Service CRUD']
  });
}