import { z } from 'zod';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { logger } from '../utils/logger.js';
import type { RoundRobinManager} from '../services/roundRobinManager.js';
import { type RoundRobinPool } from '../services/roundRobinManager.js';
import type { TraefikSwarmManager} from '../services/traefikSwarmManager.js';
import { type TraefikService } from '../services/traefikSwarmManager.js';
import type { BulkDnsOperations } from '../services/bulkDnsOperations.js';
import type { SSLCertificateManager } from '../services/sslCertificateManager.js';
import type { TrafficAnalyzer } from '../services/trafficAnalyzer.js';

export interface AdvancedToolDependencies {
  readonly roundRobinManager: RoundRobinManager;
  readonly traefikManager: TraefikSwarmManager;
  readonly bulkOperations: BulkDnsOperations;
  readonly sslManager: SSLCertificateManager;
  readonly trafficAnalyzer: TrafficAnalyzer;
}

// Helper function for JSON formatting
function jsonBlock(data: unknown, title = 'Result'): { type: 'text'; text: string } {
  return {
    type: 'text',
    text: `\`\`\`json\n${JSON.stringify(data, null, 2)}\n\`\`\``,
  };
}

// Helper function for table formatting
function tableBlock(data: string, title = 'Table'): { type: 'text'; text: string } {
  return {
    type: 'text',
    text: `\`\`\`\n${data}\n\`\`\``,
  };
}

/**
 * Register advanced MCP tools for enterprise DNS management
 */
export function registerAdvancedTools(
  server: McpServer,
  deps: AdvancedToolDependencies
): void {
  logger.info('Registering advanced MCP tools');

  // ===== ROUND ROBIN LOAD BALANCING TOOLS =====

  // Round Robin Pool Management
  const roundRobinPoolShape = {
    name: z.string().min(1).describe('DNS name for the pool (e.g., api.acdev.host)'),
    zone: z.string().min(1).describe('DNS zone (e.g., acdev.host)'),
    type: z.enum(['A', 'AAAA']).describe('DNS record type'),
    ttl: z.number().min(60).default(300).describe('TTL in seconds'),
    strategy: z.enum(['weighted', 'failover', 'geographic', 'random']).default('weighted').describe('Load balancing strategy'),
    endpoints: z.array(z.object({
      ipAddress: z.string().describe('IP address of endpoint'),
      weight: z.number().min(1).max(100).default(100).describe('Weight for traffic distribution'),
      priority: z.number().min(1).max(10).default(1).describe('Priority (lower = higher priority)'),
      region: z.string().optional().describe('Geographic region'),
      healthCheck: z.object({
        enabled: z.boolean().default(true),
        method: z.enum(['tcp', 'http', 'https', 'ping']).default('tcp'),
        port: z.number().min(1).max(65535).optional(),
        path: z.string().optional().describe('HTTP path for health checks'),
        intervalMs: z.number().min(10000).default(30000).describe('Check interval in ms'),
        timeoutMs: z.number().min(1000).default(5000).describe('Timeout in ms'),
        retries: z.number().min(1).max(10).default(3).describe('Retry attempts'),
      }).optional(),
    })).min(1).describe('Array of endpoints to load balance'),
    enabled: z.boolean().default(true).describe('Whether pool is active'),
  };

  server.registerTool(
    'cloudflare.roundrobin.create-pool',
    {
      description: 'Create a new round robin DNS pool with health checking and load balancing strategies',
      inputSchema: roundRobinPoolShape,
    },
    async (args: any) => {
      try {
        const pool = await deps.roundRobinManager.createPool(args);
        return {
          content: [
            { type: 'text' as const, text: `✅ Created round robin pool: ${pool.name}` },
            jsonBlock(pool, 'Round Robin Pool'),
          ],
          structuredContent: pool as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to create round robin pool', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.roundrobin.list-pools',
    {
      description: 'List all round robin pools with health status',
      inputSchema: {
        zone: z.string().optional().describe('Filter by zone'),
        enabled: z.boolean().optional().describe('Filter by enabled status'),
      },
    },
    async (args: any) => {
      try {
        const pools = deps.roundRobinManager.listPools(args);
        const poolsWithHealth = [];

        for (const pool of pools) {
          const health = deps.roundRobinManager.getPoolHealth(pool.id);
          poolsWithHealth.push({
            ...pool,
            health: health ? {
              healthy: health.healthyEndpoints,
              total: health.totalEndpoints,
              status: health.healthyEndpoints > 0 ? 'healthy' : 'unhealthy',
            } : null,
          });
        }

        return {
          content: [
            { type: 'text' as const, text: `📊 Found ${pools.length} round robin pools` },
            jsonBlock(poolsWithHealth, 'Round Robin Pools'),
          ],
          structuredContent: poolsWithHealth as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to list round robin pools', { error });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.roundrobin.health-check',
    {
      description: 'Run health checks for a round robin pool and get detailed status',
      inputSchema: {
        poolId: z.string().min(1).describe('Round robin pool ID'),
      },
    },
    async (args: any) => {
      try {
        const health = await deps.roundRobinManager.runHealthChecks(args.poolId);
        return {
          content: [
            { type: 'text' as const, text: `🏥 Health check completed for pool: ${args.poolId}` },
            { type: 'text' as const, text: `✅ Healthy: ${health.healthyEndpoints}/${health.totalEndpoints}` },
            jsonBlock(health, 'Pool Health Status'),
          ],
          structuredContent: health as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to run health checks', { error, poolId: args.poolId });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  // ===== TRAEFIK SWARM INTEGRATION TOOLS =====

  const traefikServiceShape = {
    name: z.string().min(1).describe('Service name'),
    domain: z.string().min(1).describe('Domain for the service'),
    protocol: z.enum(['http', 'https', 'tcp', 'udp']).default('https').describe('Protocol'),
    port: z.number().min(1).max(65535).describe('Service port'),
    replicas: z.number().min(1).default(3).describe('Number of replicas'),
    tls: z.object({
      enabled: z.boolean().default(true),
      certResolver: z.string().optional().describe('Certificate resolver name'),
    }).optional().describe('TLS configuration'),
    middleware: z.array(z.string()).optional().describe('Traefik middleware names'),
    healthCheck: z.object({
      path: z.string().default('/health').describe('Health check path'),
      interval: z.string().default('30s').describe('Check interval'),
    }).optional(),
  };

  server.registerTool(
    'cloudflare.traefik.create-service',
    {
      description: 'Create a new Traefik service with automatic DNS and SSL configuration',
      inputSchema: traefikServiceShape,
    },
    async (args: any) => {
      try {
        const service = await deps.traefikManager.createService(args);
        return {
          content: [
            { type: 'text' as const, text: `🚀 Created Traefik service: ${service.name}` },
            { type: 'text' as const, text: `🌐 Domain: ${service.domain}` },
            { type: 'text' as const, text: `🔗 Protocol: ${service.protocol}:${service.port}` },
            jsonBlock(service, 'Traefik Service'),
          ],
          structuredContent: service as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to create Traefik service', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.traefik.cluster-status',
    {
      description: 'Get Docker Swarm cluster status and health information',
      inputSchema: {},
    },
    async (args: any) => {
      try {
        const status = await deps.traefikManager.getClusterStatus();
        return {
          content: [
            { type: 'text' as const, text: `🐳 Swarm Cluster Status` },
            { type: 'text' as const, text: `📊 Services: ${status.services}` },
            { type: 'text' as const, text: `🖥️  Nodes: ${status.nodes.length} (${status.leaders} leaders, ${status.workers} workers)` },
            { type: 'text' as const, text: `💚 Health: ${status.healthy ? 'Healthy' : 'Unhealthy'}` },
            jsonBlock(status, 'Cluster Status'),
          ],
          structuredContent: status as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to get cluster status', { error });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  // ===== BULK DNS OPERATIONS TOOLS =====

  server.registerTool(
    'cloudflare.bulk.export-zone',
    {
      description: 'Export DNS zone records in various formats (JSON, YAML, CSV, BIND, Terraform)',
      inputSchema: {
        zone: z.string().min(1).describe('Zone name to export'),
        format: z.enum(['json', 'yaml', 'csv', 'bind', 'terraform']).default('json').describe('Export format'),
        filterByType: z.array(z.string()).optional().describe('Filter by record types'),
        filterByName: z.string().optional().describe('Filter by name pattern (regex)'),
        includeMetadata: z.boolean().default(true).describe('Include record metadata'),
      },
    },
    async (args: any) => {
      try {
        const exported = await deps.bulkOperations.exportZone(args.zone, args);
        return {
          content: [
            { type: 'text' as const, text: `📤 Exported zone: ${args.zone} (${args.format})` },
            { type: 'text' as const, text: `\`\`\`${args.format}\n${exported}\n\`\`\`` },
          ],
          structuredContent: { zone: args.zone, format: args.format, data: exported } as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to export zone', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.bulk.import-records',
    {
      description: 'Import DNS records from various formats with validation and dry-run support',
      inputSchema: {
        zone: z.string().min(1).describe('Target zone'),
        format: z.enum(['json', 'yaml', 'csv', 'bind']).describe('Import format'),
        content: z.string().min(1).describe('Content to import'),
        dryRun: z.boolean().default(true).describe('Preview changes without applying'),
        overwrite: z.boolean().default(false).describe('Overwrite existing records'),
      },
    },
    async (args: any) => {
      try {
        const operation = await deps.bulkOperations.importRecords(
          args.zone,
          args.content,
          args.format,
          { dryRun: args.dryRun, overwrite: args.overwrite }
        );

        return {
          content: [
            { type: 'text' as const, text: `📥 ${args.dryRun ? 'Preview' : 'Started'} import for zone: ${args.zone}` },
            { type: 'text' as const, text: `📊 Records: ${operation.progress.total}` },
            { type: 'text' as const, text: `🔧 Operation ID: ${operation.id}` },
            jsonBlock(operation, 'Import Operation'),
          ],
          structuredContent: operation as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to import records', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.bulk.create-template',
    {
      description: 'Create a reusable DNS template with variables for bulk operations',
      inputSchema: {
        name: z.string().min(1).describe('Template name'),
        description: z.string().min(1).describe('Template description'),
        zone: z.string().min(1).describe('Target zone'),
        records: z.array(z.object({
          name: z.string().describe('Record name (supports {{variables}})'),
          type: z.string().describe('DNS record type'),
          content: z.string().describe('Record content (supports {{variables}})'),
          ttl: z.union([z.number(), z.literal('auto')]).optional(),
          priority: z.number().optional(),
        })).min(1).describe('Template records'),
        variables: z.record(z.object({
          description: z.string(),
          required: z.boolean().default(false),
          type: z.enum(['string', 'ip', 'domain', 'number']).default('string'),
          defaultValue: z.string().optional(),
        })).optional().describe('Template variables'),
      },
    },
    async (args: any) => {
      try {
        const template = await deps.bulkOperations.createTemplate(args);
        return {
          content: [
            { type: 'text' as const, text: `📋 Created DNS template: ${template.name}` },
            { type: 'text' as const, text: `📊 Records: ${template.records.length}` },
            { type: 'text' as const, text: `🔧 Variables: ${Object.keys(template.variables || {}).length}` },
            jsonBlock(template, 'DNS Template'),
          ],
          structuredContent: template as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to create template', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.bulk.validate-records',
    {
      description: 'Validate DNS records for common issues and best practices',
      inputSchema: {
        zone: z.string().min(1).describe('Zone to validate'),
      },
    },
    async (args: any) => {
      try {
        const validation = await deps.bulkOperations.validateRecords(args.zone);
        const errorCount = validation.issues.filter(i => i.severity === 'error').length;
        const warningCount = validation.issues.filter(i => i.severity === 'warning').length;

        return {
          content: [
            { type: 'text' as const, text: `🔍 Validation for zone: ${args.zone}` },
            { type: 'text' as const, text: `${validation.valid ? '✅' : '❌'} Valid: ${validation.valid}` },
            { type: 'text' as const, text: `🚨 Errors: ${errorCount}` },
            { type: 'text' as const, text: `⚠️ Warnings: ${warningCount}` },
            jsonBlock(validation, 'Validation Results'),
          ],
          structuredContent: validation as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to validate records', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  // ===== SSL CERTIFICATE MANAGEMENT TOOLS =====

  server.registerTool(
    'cloudflare.ssl.order-certificate',
    {
      description: 'Order a new SSL certificate with automatic DNS validation',
      inputSchema: {
        domains: z.array(z.string().min(1)).min(1).describe('Domains for certificate'),
        provider: z.enum(['letsencrypt', 'cloudflare']).default('letsencrypt').describe('Certificate provider'),
        keyType: z.enum(['rsa-2048', 'rsa-4096', 'ec-256', 'ec-384']).default('ec-256').describe('Key type'),
        challengeType: z.enum(['http-01', 'dns-01']).default('dns-01').describe('Challenge type'),
        autoRenew: z.boolean().default(true).describe('Enable automatic renewal'),
      },
    },
    async (args: any) => {
      try {
        const order = await deps.sslManager.orderCertificate(args.domains, args);
        return {
          content: [
            { type: 'text' as const, text: `📜 Ordered SSL certificate for ${args.domains.length} domain(s)` },
            { type: 'text' as const, text: `🔧 Order ID: ${order.id}` },
            { type: 'text' as const, text: `📊 Status: ${order.status}` },
            { type: 'text' as const, text: `🔐 Key Type: ${order.keyType}` },
            jsonBlock(order, 'Certificate Order'),
          ],
          structuredContent: order as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to order certificate', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.ssl.list-certificates',
    {
      description: 'List SSL certificates with filtering and status information',
      inputSchema: {
        domain: z.string().optional().describe('Filter by domain'),
        status: z.enum(['pending', 'valid', 'expired', 'revoked', 'error']).optional().describe('Filter by status'),
        expiringInDays: z.number().min(0).optional().describe('Show certificates expiring in N days'),
      },
    },
    async (args: any) => {
      try {
        const certificates = deps.sslManager.listCertificates(args);
        const stats = deps.sslManager.getCertificateStats();

        return {
          content: [
            { type: 'text' as const, text: `📜 Found ${certificates.length} SSL certificates` },
            { type: 'text' as const, text: `✅ Valid: ${stats.valid} | ⏰ Expiring: ${stats.expiring} | ❌ Expired: ${stats.expired}` },
            { type: 'text' as const, text: `📊 Average expiry: ${stats.avgExpiryDays} days` },
            jsonBlock({ certificates, stats }, 'SSL Certificates'),
          ],
          structuredContent: { certificates, stats } as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to list certificates', { error });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.ssl.validate-certificate',
    {
      description: 'Validate SSL certificate for a domain and identify issues',
      inputSchema: {
        domain: z.string().min(1).describe('Domain to validate'),
      },
    },
    async (args: any) => {
      try {
        const validation = await deps.sslManager.validateCertificate(args.domain);
        const errorCount = validation.issues.filter(i => i.severity === 'error').length;
        const warningCount = validation.issues.filter(i => i.severity === 'warning').length;

        return {
          content: [
            { type: 'text' as const, text: `🔐 SSL validation for: ${args.domain}` },
            { type: 'text' as const, text: `${validation.valid ? '✅' : '❌'} Valid: ${validation.valid}` },
            { type: 'text' as const, text: `⏰ Expires in: ${validation.expiryDays || 'Unknown'} days` },
            { type: 'text' as const, text: `🚨 Issues: ${errorCount} errors, ${warningCount} warnings` },
            jsonBlock(validation, 'SSL Validation'),
          ],
          structuredContent: validation as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to validate certificate', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  // ===== TRAFFIC ANALYSIS TOOLS =====

  server.registerTool(
    'cloudflare.analytics.traffic-metrics',
    {
      description: 'Get detailed traffic metrics and performance data for a domain',
      inputSchema: {
        domain: z.string().min(1).describe('Domain to analyze'),
        timeRange: z.enum(['1h', '6h', '12h', '24h', '7d', '30d']).default('24h').describe('Time range'),
      },
    },
    async (args: any) => {
      try {
        const metrics = await deps.trafficAnalyzer.getTrafficMetrics(args.domain, args.timeRange);
        const performance = await deps.trafficAnalyzer.analyzePerformance(args.domain, args.timeRange);

        return {
          content: [
            { type: 'text' as const, text: `📊 Traffic analysis for: ${args.domain} (${args.timeRange})` },
            { type: 'text' as const, text: `⚡ Avg Response: ${performance.metrics.avgResponseTime}ms` },
            { type: 'text' as const, text: `💾 Cache Hit Rate: ${performance.metrics.cacheHitRate}%` },
            { type: 'text' as const, text: `📈 Total Requests: ${metrics.reduce((sum, m) => sum + m.requests, 0).toLocaleString()}` },
            jsonBlock({ metrics: performance.metrics, trends: performance.trends }, 'Performance Analysis'),
          ],
          structuredContent: { metrics, performance } as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to get traffic metrics', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.analytics.geographic-analysis',
    {
      description: 'Analyze geographic distribution of traffic for optimization insights',
      inputSchema: {
        domain: z.string().min(1).describe('Domain to analyze'),
        timeRange: z.enum(['1h', '6h', '12h', '24h', '7d', '30d']).default('24h').describe('Time range'),
      },
    },
    async (args: any) => {
      try {
        const geoData = await deps.trafficAnalyzer.analyzeGeographicDistribution(args.domain, args.timeRange);
        const recommendation = await deps.trafficAnalyzer.generateLoadBalancingRecommendation(args.domain);

        const topRegions = geoData.regions.slice(0, 5);

        return {
          content: [
            { type: 'text' as const, text: `🌍 Geographic analysis for: ${args.domain}` },
            { type: 'text' as const, text: `📊 Total Requests: ${geoData.totalRequests.toLocaleString()}` },
            { type: 'text' as const, text: `🗺️  Coverage: ${geoData.coverage.toFixed(1)}% of global regions` },
            { type: 'text' as const, text: `💡 Recommendation: ${recommendation.strategy} (${(recommendation.confidence * 100).toFixed(0)}% confidence)` },
            { type: 'text' as const, text: `\n🏆 Top Regions:` },
            ...topRegions.map(r => ({
              type: 'text' as const,
              text: `   ${r.country}: ${r.requests.toLocaleString()} requests (${r.avgResponseTime.toFixed(0)}ms avg)`
            })),
            jsonBlock({ geoData, recommendation }, 'Geographic Analysis'),
          ],
          structuredContent: { geoData, recommendation } as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to analyze geographic distribution', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.analytics.detect-anomalies',
    {
      description: 'Detect traffic patterns, spikes, and potential security threats',
      inputSchema: {
        domain: z.string().min(1).describe('Domain to analyze'),
      },
    },
    async (args: any) => {
      try {
        const patterns = await deps.trafficAnalyzer.detectTrafficPatterns(args.domain);
        const suggestions = deps.trafficAnalyzer.getOptimizationSuggestions(args.domain);

        return {
          content: [
            { type: 'text' as const, text: `🔍 Anomaly detection for: ${args.domain}` },
            { type: 'text' as const, text: `🚨 Patterns detected: ${patterns.length}` },
            { type: 'text' as const, text: `💡 Optimization suggestions: ${suggestions.length}` },
            ...patterns.slice(0, 3).map(p => ({
              type: 'text' as const,
              text: `   ${p.pattern.toUpperCase()}: ${p.description} (${p.impact} impact)`
            })),
            jsonBlock({ patterns, suggestions }, 'Anomaly Detection'),
          ],
          structuredContent: { patterns, suggestions } as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to detect anomalies', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  server.registerTool(
    'cloudflare.analytics.create-alert',
    {
      description: 'Create monitoring alerts for traffic anomalies and performance issues',
      inputSchema: {
        name: z.string().min(1).describe('Alert rule name'),
        domain: z.string().min(1).describe('Domain to monitor'),
        conditions: z.array(z.object({
          metric: z.enum(['responseTime', 'errorRate', 'requests', 'bandwidth', 'availability']),
          operator: z.enum(['>', '<', '>=', '<=', '==', '!=']),
          threshold: z.number(),
          duration: z.number().min(60).describe('Duration in seconds'),
        })).min(1).describe('Alert conditions'),
        severity: z.enum(['info', 'warning', 'error', 'critical']).describe('Alert severity'),
        email: z.string().email().optional().describe('Notification email'),
        webhookUrl: z.string().url().optional().describe('Webhook URL'),
        enabled: z.boolean().default(true).describe('Enable alert'),
      },
    },
    async (args: any) => {
      try {
        const notifications: { readonly type: 'email' | 'webhook' | 'slack' | 'pagerduty'; readonly destination: string; readonly template?: string }[] = [];
        if (args.email) notifications.push({ type: 'email' as const, destination: args.email });
        if (args.webhookUrl) notifications.push({ type: 'webhook' as const, destination: args.webhookUrl });

        const alertRule = await deps.trafficAnalyzer.createAlertRule({
          name: args.name,
          domain: args.domain,
          enabled: args.enabled,
          conditions: args.conditions,
          severity: args.severity,
          notifications,
          cooldown: 300, // 5 minutes
        });

        return {
          content: [
            { type: 'text' as const, text: `🚨 Created alert rule: ${alertRule.name}` },
            { type: 'text' as const, text: `📊 Domain: ${alertRule.domain}` },
            { type: 'text' as const, text: `🔧 Conditions: ${alertRule.conditions.length}` },
            { type: 'text' as const, text: `📮 Notifications: ${alertRule.notifications.length}` },
            jsonBlock(alertRule, 'Alert Rule'),
          ],
          structuredContent: alertRule as unknown as Record<string, unknown>,
        };
      } catch (error) {
        logger.error('Failed to create alert rule', { error, args });
        return {
          content: [{ type: 'text' as const, text: `❌ Error: ${error}` }],
          isError: true,
        };
      }
    }
  );

  logger.info('Advanced MCP tools registered successfully', {
    toolCount: 15,
    categories: ['Round Robin', 'Traefik', 'Bulk Operations', 'SSL Management', 'Traffic Analysis'],
  });
}