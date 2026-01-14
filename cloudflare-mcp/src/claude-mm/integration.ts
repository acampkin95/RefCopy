/**
 * Integration module for Claude Multimodal (claude-mm) Wrapper with Cloudflare MCP
 * Registers multimodal-enhanced versions of existing tools
 */

import { z } from 'zod';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { ClaudeMmWrapper } from './index.js';
import type {
  MultimodalResponse,
  SystemMetrics,
  DatabaseHealth,
  ServiceInfo
} from './types.js';
import { logger } from '../utils/logger.js';
import {
  createResponseMetadata,
  createTextContent,
  generateSystemMetricsChart,
  generateMemoryUsageChart,
  generateDiskUsageTable,
  generateConnectionsTable,
  generateSlowQueriesTimeline,
  generateServiceTopology,
  generateHealthReport,
  createErrorResponse
} from './utils.js';

// Dependencies interface for accessing existing services
export interface ClaudeMmDependencies {
  systemMetrics?: {
    getSystemOverview(): Promise<SystemMetrics>;
    getProcessList(limit?: number): Promise<any[]>;
    getDiskIO(): Promise<any>;
    getNetworkStats(): Promise<any>;
  };
  postgresManager?: {
    getActiveConnections(): Promise<any>;
    getSlowQueries(): Promise<any[]>;
    getTableBloat(): Promise<any[]>;
    getReplicationLag(): Promise<any>;
  };
  redisManager?: {
    getInfo(): Promise<any>;
    getMemoryStats(): Promise<any>;
    getKeyspaceStats(): Promise<any>;
    getClientList(): Promise<any[]>;
  };
  keycloakManager?: {
    getRealmStats(realm: string): Promise<any>;
    getActiveSessions(realm: string): Promise<any[]>;
    getClientStats(realm: string): Promise<any>;
  };
  serverAdmin?: {
    getServiceStatus(serviceName: string): Promise<any>;
  };
  autoDiscovery?: {
    getRegisteredAgents(): Promise<ServiceInfo[]>;
  };
}

/**
 * Register all multimodal-enhanced tools with the MCP server
 */
export function registerClaudeMmTools(
  server: McpServer,
  dependencies: ClaudeMmDependencies
): ClaudeMmWrapper {
  const mmWrapper = new ClaudeMmWrapper(server);

  // System Dashboard Tool
  mmWrapper.registerMultimodalTool(
    'system.dashboard',
    z.object({
      includeProcesses: z.boolean().default(true),
      includeNetwork: z.boolean().default(true),
      includeDisk: z.boolean().default(true),
      timeRange: z.string().default('5m')
    }),
    async (params) => {
      try {
        if (!dependencies.systemMetrics) {
          throw new Error('System metrics service not available');
        }

        const metrics = await dependencies.systemMetrics.getSystemOverview();
        const visualizations = [];
        const attachments = [];

        // CPU and Memory charts
        visualizations.push(generateSystemMetricsChart(metrics));
        visualizations.push(generateMemoryUsageChart(metrics));

        if (params.includeDisk) {
          visualizations.push(generateDiskUsageTable(metrics));
        }

        // Generate detailed report
        const report = generateHealthReport(metrics);
        attachments.push({
          filename: `system-report-${new Date().toISOString().split('T')[0]}.md`,
          content: Buffer.from(report).toString('base64'),
          mimeType: 'text/markdown',
          description: 'Detailed system health report',
          category: 'report' as const
        });

        return {
          content: [createTextContent(
            `System dashboard generated with ${visualizations.length} visualizations`,
            { source: 'mm-system-dashboard' }
          )],
          visualizations,
          attachments,
          structuredContent: {
            metrics,
            dashboard: true,
            generated: new Date().toISOString()
          },
          metadata: createResponseMetadata({
            source: 'claude-mm-system-dashboard',
            processingTime: Date.now()
          })
        };
      } catch (error) {
        return createErrorResponse(error as Error, 'system.dashboard');
      }
    }
  );

  // Database Health Dashboard Tool
  mmWrapper.registerMultimodalTool(
    'database.health',
    z.object({
      database: z.string().default('postgres'),
      includeSlowQueries: z.boolean().default(true),
      includeTableStats: z.boolean().default(true),
      slowQueryThreshold: z.number().default(1000)
    }),
    async (params) => {
      try {
        if (!dependencies.postgresManager) {
          throw new Error('PostgreSQL manager service not available');
        }

        const connections = await dependencies.postgresManager.getActiveConnections();
        const slowQueries = params.includeSlowQueries
          ? await dependencies.postgresManager.getSlowQueries()
          : [];
        const tableBloat = params.includeTableStats
          ? await dependencies.postgresManager.getTableBloat()
          : [];

        const health: DatabaseHealth = {
          connections: connections.states || {},
          totalConnections: connections.total || 0,
          slowQueries: slowQueries.map((q: any) => ({
            query: q.query || '',
            duration: q.duration || 0,
            timestamp: q.timestamp || new Date().toISOString(),
            database: q.database || params.database,
            user: q.user || 'unknown'
          })),
          tableSizes: tableBloat.map((t: any) => ({
            schema: t.schema || 'public',
            table: t.table || 'unknown',
            size: t.size || 0,
            rows: t.rows || 0
          })),
          indexUsage: []
        };

        const visualizations = [];
        const attachments = [];

        // Connection states table
        visualizations.push(generateConnectionsTable(health));

        // Slow queries timeline
        if (slowQueries.length > 0) {
          visualizations.push(generateSlowQueriesTimeline(health));
        }

        // Generate SQL health report
        const sqlReport = `-- Database Health Analysis Report
-- Generated: ${new Date().toISOString()}

-- Active Connections by State
SELECT state, count(*) as count
FROM pg_stat_activity
GROUP BY state
ORDER BY count DESC;

-- Slow Queries Analysis
SELECT query, mean_time, calls, total_time
FROM pg_stat_statements
WHERE mean_time > ${params.slowQueryThreshold}
ORDER BY mean_time DESC
LIMIT 20;

-- Table Sizes
SELECT
    schemaname,
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size,
    pg_total_relation_size(schemaname||'.'||tablename) as bytes
FROM pg_tables
WHERE schemaname NOT IN ('information_schema', 'pg_catalog')
ORDER BY bytes DESC
LIMIT 20;
`;

        attachments.push({
          filename: `db-health-${params.database}-${new Date().toISOString().split('T')[0]}.sql`,
          content: Buffer.from(sqlReport).toString('base64'),
          mimeType: 'application/sql',
          description: 'Database health analysis queries',
          category: 'report' as const
        });

        return {
          content: [createTextContent(
            `Database health dashboard for ${params.database} - ${health.totalConnections} connections, ${health.slowQueries.length} slow queries`,
            { source: 'mm-database-health' }
          )],
          visualizations,
          attachments,
          structuredContent: {
            health,
            parameters: params,
            generated: new Date().toISOString()
          },
          metadata: createResponseMetadata({
            source: 'claude-mm-database-health',
            processingTime: Date.now()
          })
        };
      } catch (error) {
        return createErrorResponse(error as Error, 'database.health');
      }
    }
  );

  // Infrastructure Topology Tool
  mmWrapper.registerMultimodalTool(
    'infrastructure.topology',
    z.object({
      includeServices: z.boolean().default(true),
      includeAgents: z.boolean().default(true),
      depth: z.number().min(1).max(5).default(2)
    }),
    async (params) => {
      try {
        const services: ServiceInfo[] = [];

        // Add known services
        services.push({
          name: 'cloudflare-mcp',
          type: 'api',
          status: 'healthy',
          version: '1.1.0',
          dependencies: ['postgres', 'redis'],
          endpoints: ['/health', '/metrics']
        });

        services.push({
          name: 'postgres',
          type: 'database',
          status: 'healthy',
          dependencies: [],
          ports: [5432]
        });

        services.push({
          name: 'redis',
          type: 'cache',
          status: 'healthy',
          dependencies: [],
          ports: [6379]
        });

        // Get registered agents if available
        if (params.includeAgents && dependencies.autoDiscovery) {
          try {
            const agents = await dependencies.autoDiscovery.getRegisteredAgents();
            services.push(...agents);
          } catch (error) {
            // Log but don't fail
            logger.warn('Failed to get registered agents', { error });
          }
        }

        const visualizations = [generateServiceTopology(services)];

        // Generate network diagram data
        const networkData = {
          services: services.length,
          dependencies: services.reduce((sum, s) => sum + (s.dependencies?.length || 0), 0),
          endpoints: services.reduce((sum, s) => sum + (s.endpoints?.length || 0), 0)
        };

        return {
          content: [createTextContent(
            `Infrastructure topology: ${services.length} services, ${networkData.dependencies} dependencies`,
            { source: 'mm-infrastructure-topology' }
          )],
          visualizations,
          structuredContent: {
            services,
            networkData,
            parameters: params,
            generated: new Date().toISOString()
          },
          metadata: createResponseMetadata({
            source: 'claude-mm-infrastructure-topology',
            processingTime: Date.now()
          })
        };
      } catch (error) {
        return createErrorResponse(error as Error, 'infrastructure.topology');
      }
    }
  );

  // Comprehensive Health Report Tool
  mmWrapper.registerMultimodalTool(
    'health.comprehensive',
    z.object({
      includeSystem: z.boolean().default(true),
      includeDatabase: z.boolean().default(true),
      includeServices: z.boolean().default(true),
      format: z.enum(['detailed', 'summary']).default('detailed')
    }),
    async (params) => {
      try {
        const startTime = Date.now();
        const data: any = {};

        // Gather system metrics
        if (params.includeSystem && dependencies.systemMetrics) {
          try {
            data.system = await dependencies.systemMetrics.getSystemOverview();
          } catch (error) {
            logger.warn('Failed to get system metrics', { error });
          }
        }

        // Gather database health
        if (params.includeDatabase && dependencies.postgresManager) {
          try {
            const connections = await dependencies.postgresManager.getActiveConnections();
            const slowQueries = await dependencies.postgresManager.getSlowQueries();

            data.database = {
              connections: connections.states || {},
              totalConnections: connections.total || 0,
              slowQueries: slowQueries.map((q: any) => ({
                query: q.query || '',
                duration: q.duration || 0,
                timestamp: q.timestamp || new Date().toISOString(),
                database: 'postgres',
                user: q.user || 'unknown'
              })),
              tableSizes: [],
              indexUsage: []
            };
          } catch (error) {
            logger.warn('Failed to get database metrics', { error });
          }
        }

        // Use the wrapper's comprehensive report method
        const response = await mmWrapper.createComprehensiveHealthReport(data);

        // Add processing time to metadata
        response.metadata.processingTime = Date.now() - startTime;

        return response;
      } catch (error) {
        return createErrorResponse(error as Error, 'health.comprehensive');
      }
    }
  );

  // Real-time Metrics Stream Tool
  mmWrapper.registerMultimodalTool(
    'metrics.stream',
    z.object({
      duration: z.number().min(5).max(300).default(60), // seconds
      interval: z.number().min(1).max(60).default(5), // seconds
      metrics: z.array(z.enum(['cpu', 'memory', 'disk', 'network'])).default(['cpu', 'memory'])
    }),
    async (params) => {
      try {
        if (!dependencies.systemMetrics) {
          throw new Error('System metrics service not available');
        }

        // This would typically set up a streaming connection
        // For now, we'll return current metrics with instructions
        const currentMetrics = await dependencies.systemMetrics.getSystemOverview();

        return {
          content: [createTextContent(
            `Metrics stream configured: ${params.metrics.join(', ')} every ${params.interval}s for ${params.duration}s`,
            { source: 'mm-metrics-stream' }
          ), createTextContent(
            'Note: Real-time streaming would require WebSocket or SSE implementation',
            { source: 'mm-metrics-stream', type: 'note' }
          )],
          structuredContent: {
            streamConfig: params,
            currentMetrics,
            implementation: 'polling-based',
            generated: new Date().toISOString()
          },
          metadata: createResponseMetadata({
            source: 'claude-mm-metrics-stream',
            processingTime: Date.now()
          })
        };
      } catch (error) {
        return createErrorResponse(error as Error, 'metrics.stream');
      }
    }
  );

  return mmWrapper;
}

/**
 * Get configuration for Claude Code integration
 */
export function getClaudeMmConfig() {
  return {
    enableVisualizations: true,
    enableAttachments: true,
    maxAttachmentSize: 10 * 1024 * 1024, // 10MB
    supportedImageTypes: [
      'image/jpeg',
      'image/jpg',
      'image/png',
      'image/gif',
      'image/webp',
      'image/svg+xml'
    ],
    supportedFileTypes: [
      'text/plain',
      'text/markdown',
      'text/csv',
      'application/json',
      'application/sql',
      'application/yaml',
      'text/yaml'
    ],
    cachingEnabled: true,
    cacheTimeout: 300000, // 5 minutes
    debugMode: process.env.NODE_ENV === 'development'
  };
}