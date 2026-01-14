/**
 * Claude Multimodal (claude-mm) Wrapper for Cloudflare MCP
 * Provides enhanced multimodal capabilities for Claude Code integration
 */

import { z } from 'zod';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';

// Multimodal content types
export const MultimodalContentSchema = z.union([
  z.object({
    type: z.literal('text'),
    text: z.string(),
    metadata: z.record(z.unknown()).optional()
  }),
  z.object({
    type: z.literal('image'),
    data: z.string(), // base64 encoded
    mimeType: z.string(),
    alt: z.string().optional(),
    metadata: z.record(z.unknown()).optional()
  }),
  z.object({
    type: z.literal('file'),
    name: z.string(),
    content: z.string(), // base64 encoded
    mimeType: z.string(),
    size: z.number().optional(),
    metadata: z.record(z.unknown()).optional()
  }),
  z.object({
    type: z.literal('json'),
    data: z.record(z.unknown()),
    schema: z.string().optional(),
    metadata: z.record(z.unknown()).optional()
  })
]);

export type MultimodalContent = z.infer<typeof MultimodalContentSchema>;

// Enhanced response format for multimodal interactions
export const MultimodalResponseSchema = z.object({
  content: z.array(MultimodalContentSchema),
  structuredContent: z.record(z.unknown()).optional(),
  visualizations: z.array(z.object({
    type: z.enum(['chart', 'diagram', 'table', 'graph', 'timeline']),
    data: z.record(z.unknown()),
    title: z.string().optional(),
    description: z.string().optional()
  })).optional(),
  attachments: z.array(z.object({
    filename: z.string(),
    content: z.string(),
    mimeType: z.string(),
    description: z.string().optional()
  })).optional(),
  metadata: z.object({
    timestamp: z.string(),
    serverVersion: z.string(),
    requestId: z.string().optional(),
    processingTime: z.number().optional()
  })
});

export type MultimodalResponse = z.infer<typeof MultimodalResponseSchema>;

// Multimodal tool wrapper class
export class ClaudeMmWrapper {
  private server: McpServer;
  private toolRegistry: Map<string, any> = new Map();

  constructor(server: McpServer) {
    this.server = server;
  }

  /**
   * Register a multimodal-enhanced tool
   */
  public registerMultimodalTool(
    name: string,
    schema: z.ZodSchema<any>,
    handler: (params: any) => Promise<MultimodalResponse>
  ): void {
    this.toolRegistry.set(name, { schema, handler });

    // Register with the MCP server
    this.server.registerTool(`mm.${name}`, {
      description: `Multimodal-enhanced ${name} tool`,
      inputSchema: ('shape' in schema ? (schema as any).shape : schema) as any
    }, async (params: any) => {
      try {
        const result = await handler(params);

        // Validate the response format
        const validatedResult = MultimodalResponseSchema.parse(result);

        // Convert multimodal content to MCP content format
        const mcpContent = validatedResult.content.map(item => {
          if (item.type === 'text') {
            return {
              type: 'text' as const,
              text: item.text
            };
          } else {
            // For non-text content, include it in structured content and provide a text description
            return {
              type: 'text' as const,
              text: `[${item.type.toUpperCase()}] Content included in structured response`
            };
          }
        });

        return {
          content: mcpContent,
          structuredContent: {
            ...validatedResult.structuredContent,
            multimodalContent: validatedResult.content,
            visualizations: validatedResult.visualizations,
            attachments: validatedResult.attachments,
            metadata: validatedResult.metadata
          } as Record<string, unknown>
        };
      } catch (error) {
        const errorMessage = error instanceof Error ? error.message : 'Unknown error';
        return {
          content: [{
            type: 'text' as const,
            text: `Error in multimodal tool ${name}: ${errorMessage}`
          }],
          structuredContent: {
            error: true,
            message: errorMessage,
            timestamp: new Date().toISOString()
          }
        };
      }
    });
  }

  /**
   * Create a system metrics visualization
   */
  public async createSystemMetricsVisualization(metrics: any): Promise<MultimodalResponse> {
    const visualizations = [];

    // CPU usage chart
    if (metrics.cpu) {
      visualizations.push({
        type: 'chart' as const,
        data: {
          type: 'line',
          labels: metrics.cpu.history?.map((_: any, i: number) => `T-${i}`) || ['Current'],
          datasets: [{
            label: 'CPU Usage %',
            data: metrics.cpu.history || [metrics.cpu.usage],
            borderColor: 'rgb(75, 192, 192)',
            backgroundColor: 'rgba(75, 192, 192, 0.2)'
          }]
        },
        title: 'CPU Usage Over Time',
        description: `Current CPU usage: ${metrics.cpu.usage}%`
      });
    }

    // Memory usage chart
    if (metrics.memory) {
      visualizations.push({
        type: 'chart' as const,
        data: {
          type: 'doughnut',
          labels: ['Used', 'Free'],
          datasets: [{
            data: [metrics.memory.used, metrics.memory.free],
            backgroundColor: ['#FF6384', '#36A2EB']
          }]
        },
        title: 'Memory Usage',
        description: `${metrics.memory.usedPercent}% of ${metrics.memory.total} MB used`
      });
    }

    return {
      content: [{
        type: 'text',
        text: 'System metrics visualization generated successfully',
        metadata: { source: 'claude-mm-wrapper' }
      }],
      visualizations,
      metadata: {
        timestamp: new Date().toISOString(),
        serverVersion: '1.1.0',
        processingTime: Date.now()
      }
    };
  }

  /**
   * Create a database health dashboard
   */
  public async createDatabaseHealthDashboard(dbStats: any): Promise<MultimodalResponse> {
    const visualizations = [];
    const attachments = [];

    // Connection status table
    if (dbStats.connections) {
      visualizations.push({
        type: 'table' as const,
        data: {
          headers: ['State', 'Count', 'Percentage'],
          rows: Object.entries(dbStats.connections).map(([state, count]) => [
            state,
            count,
            `${((count as number) / dbStats.totalConnections * 100).toFixed(1)}%`
          ])
        },
        title: 'Database Connections by State',
        description: `Total connections: ${dbStats.totalConnections}`
      });
    }

    // Query performance timeline
    if (dbStats.slowQueries) {
      visualizations.push({
        type: 'timeline' as const,
        data: {
          events: dbStats.slowQueries.map((query: any) => ({
            time: query.timestamp,
            title: query.query.substring(0, 50) + '...',
            duration: query.duration,
            severity: query.duration > 1000 ? 'high' : 'medium'
          }))
        },
        title: 'Slow Query Timeline',
        description: `${dbStats.slowQueries.length} slow queries detected`
      });
    }

    // Generate SQL report attachment
    const sqlReport = this.generateSqlReport(dbStats);
    attachments.push({
      filename: `db-health-report-${new Date().toISOString().split('T')[0]}.sql`,
      content: Buffer.from(sqlReport).toString('base64'),
      mimeType: 'application/sql',
      description: 'Detailed database health analysis queries'
    });

    return {
      content: [{
        type: 'text',
        text: 'Database health dashboard generated with visualizations and detailed report',
        metadata: { source: 'claude-mm-wrapper', type: 'dashboard' }
      }],
      visualizations,
      attachments,
      metadata: {
        timestamp: new Date().toISOString(),
        serverVersion: '1.1.0',
        processingTime: Date.now()
      }
    };
  }

  /**
   * Create an infrastructure topology diagram
   */
  public async createInfrastructureDiagram(services: any[]): Promise<MultimodalResponse> {
    const diagramData = {
      nodes: services.map(service => ({
        id: service.name,
        label: service.name,
        type: service.type,
        status: service.status,
        metadata: service.metadata
      })),
      edges: this.extractServiceDependencies(services)
    };

    return {
      content: [{
        type: 'text',
        text: 'Infrastructure topology diagram generated',
        metadata: { source: 'claude-mm-wrapper', type: 'diagram' }
      }],
      visualizations: [{
        type: 'diagram' as const,
        data: diagramData,
        title: 'Infrastructure Topology',
        description: `${services.length} services mapped with dependencies`
      }],
      metadata: {
        timestamp: new Date().toISOString(),
        serverVersion: '1.1.0',
        processingTime: Date.now()
      }
    };
  }

  /**
   * Process an image for infrastructure analysis
   */
  public async processInfrastructureImage(imageData: string, mimeType: string): Promise<MultimodalResponse> {
    // This would typically integrate with image analysis capabilities
    // For now, we'll return a structured response indicating the image was processed

    return {
      content: [{
        type: 'text',
        text: 'Infrastructure image processed. Analysis capabilities would be implemented here.',
        metadata: { source: 'claude-mm-wrapper', type: 'image-analysis' }
      }, {
        type: 'image',
        data: imageData,
        mimeType: mimeType,
        alt: 'Processed infrastructure diagram',
        metadata: { processed: true, timestamp: new Date().toISOString() }
      }],
      structuredContent: {
        imageAnalysis: {
          processed: true,
          format: mimeType,
          size: imageData.length,
          analysisType: 'infrastructure'
        }
      },
      metadata: {
        timestamp: new Date().toISOString(),
        serverVersion: '1.1.0',
        processingTime: Date.now()
      }
    };
  }

  // Helper methods
  private generateSqlReport(dbStats: any): string {
    return `-- Database Health Report Generated ${new Date().toISOString()}
-- Cloudflare MCP v1.1.0

-- Connection Analysis
SELECT
  state,
  count(*) as connection_count,
  round(count(*) * 100.0 / sum(count(*)) over(), 2) as percentage
FROM pg_stat_activity
GROUP BY state
ORDER BY connection_count DESC;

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

-- Index Usage
SELECT
  schemaname,
  tablename,
  indexname,
  idx_tup_read,
  idx_tup_fetch
FROM pg_stat_user_indexes
ORDER BY idx_tup_read DESC
LIMIT 20;
`;
  }

  private extractServiceDependencies(services: any[]): any[] {
    const edges = [];

    for (const service of services) {
      if (service.dependencies) {
        for (const dep of service.dependencies) {
          edges.push({
            from: service.name,
            to: dep,
            type: 'dependency'
          });
        }
      }
    }

    return edges;
  }

  /**
   * Get list of registered multimodal tools
   */
  public getRegisteredTools(): string[] {
    return Array.from(this.toolRegistry.keys());
  }

  /**
   * Create a comprehensive health report with all visualizations
   */
  public async createComprehensiveHealthReport(data: {
    system?: any;
    database?: any;
    services?: any[];
    network?: any;
  }): Promise<MultimodalResponse> {
    const visualizations = [];
    const attachments = [];
    const content = [{
      type: 'text' as const,
      text: 'Comprehensive Infrastructure Health Report',
      metadata: { source: 'claude-mm-wrapper', type: 'health-report' }
    }];

    // System metrics
    if (data.system) {
      const sysViz = await this.createSystemMetricsVisualization(data.system);
      visualizations.push(...(sysViz.visualizations || []));
    }

    // Database health
    if (data.database) {
      const dbViz = await this.createDatabaseHealthDashboard(data.database);
      visualizations.push(...(dbViz.visualizations || []));
      attachments.push(...(dbViz.attachments || []));
    }

    // Service topology
    if (data.services) {
      const infraViz = await this.createInfrastructureDiagram(data.services);
      visualizations.push(...(infraViz.visualizations || []));
    }

    return {
      content,
      visualizations,
      attachments,
      structuredContent: {
        reportType: 'comprehensive',
        sections: {
          system: !!data.system,
          database: !!data.database,
          services: !!data.services,
          network: !!data.network
        }
      },
      metadata: {
        timestamp: new Date().toISOString(),
        serverVersion: '1.1.0',
        processingTime: Date.now()
      }
    };
  }
}

export default ClaudeMmWrapper;