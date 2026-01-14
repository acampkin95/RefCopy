/**
 * Utility functions for Claude Multimodal (claude-mm) Wrapper
 */

import type {
  MultimodalContent,
  MultimodalResponse,
  Visualization,
  SystemMetrics,
  DatabaseHealth,
  ServiceInfo,
  Attachment,
  ResponseMetadata
} from './types.js';

/**
 * Create standardized response metadata
 */
export function createResponseMetadata(options: {
  requestId?: string;
  processingTime?: number;
  source?: string;
  cacheHit?: boolean;
  warnings?: string[];
  debug?: Record<string, unknown>;
}): ResponseMetadata {
  return {
    timestamp: new Date().toISOString(),
    serverVersion: '1.1.0',
    requestId: options.requestId || generateRequestId(),
    processingTime: options.processingTime,
    source: options.source || 'claude-mm-wrapper',
    cacheHit: options.cacheHit || false,
    warnings: options.warnings,
    debug: options.debug
  };
}

/**
 * Generate a unique request ID
 */
export function generateRequestId(): string {
  const timestamp = Date.now().toString(36);
  const random = Math.random().toString(36).substring(2, 8);
  return `mm_${timestamp}_${random}`;
}

/**
 * Create text content with metadata
 */
export function createTextContent(
  text: string,
  metadata?: Record<string, unknown>
): MultimodalContent {
  return {
    type: 'text',
    text,
    metadata
  };
}

/**
 * Create image content from base64 data
 */
export function createImageContent(
  data: string,
  mimeType: string,
  options?: {
    alt?: string;
    width?: number;
    height?: number;
    metadata?: Record<string, unknown>;
  }
): MultimodalContent {
  return {
    type: 'image',
    data,
    mimeType,
    alt: options?.alt,
    width: options?.width,
    height: options?.height,
    metadata: options?.metadata
  };
}

/**
 * Create file attachment
 */
export function createAttachment(
  filename: string,
  content: string,
  mimeType: string,
  options?: {
    size?: number;
    description?: string;
    category?: 'report' | 'config' | 'log' | 'script' | 'data';
    metadata?: Record<string, unknown>;
  }
): Attachment {
  return {
    filename,
    content,
    mimeType,
    size: options?.size || Buffer.from(content, 'base64').length,
    description: options?.description,
    category: options?.category,
    metadata: options?.metadata
  };
}

/**
 * Generate system metrics chart data
 */
export function generateSystemMetricsChart(metrics: SystemMetrics): Visualization {
  const datasets = [];

  // CPU usage over time
  if (metrics.cpu.history && metrics.cpu.history.length > 0) {
    datasets.push({
      label: 'CPU Usage %',
      data: metrics.cpu.history,
      borderColor: 'rgb(255, 99, 132)',
      backgroundColor: 'rgba(255, 99, 132, 0.2)',
      tension: 0.3
    });
  }

  return {
    type: 'chart',
    data: {
      type: 'line',
      labels: metrics.cpu.history?.map((_, i) => `T-${i * 5}s`) || ['Current'],
      datasets
    },
    title: 'System Performance Metrics',
    description: `CPU: ${metrics.cpu.usage}% | Memory: ${metrics.memory.usedPercent}% | Load: ${metrics.loadAverage.one}`
  };
}

/**
 * Generate memory usage pie chart
 */
export function generateMemoryUsageChart(metrics: SystemMetrics): Visualization {
  const total = metrics.memory.total;
  const used = metrics.memory.used;
  const buffers = metrics.memory.buffers || 0;
  const cached = metrics.memory.cached || 0;
  const free = total - used - buffers - cached;

  return {
    type: 'chart',
    data: {
      type: 'pie',
      labels: ['Used', 'Buffers', 'Cached', 'Free'],
      datasets: [{
        label: 'Memory Usage',
        data: [used, buffers, cached, free],
        backgroundColor: [
          'rgba(255, 99, 132, 0.8)',
          'rgba(54, 162, 235, 0.8)',
          'rgba(255, 205, 86, 0.8)',
          'rgba(75, 192, 192, 0.8)'
        ]
      }]
    },
    title: 'Memory Usage Distribution',
    description: `${formatBytes(used)} used of ${formatBytes(total)} total (${metrics.memory.usedPercent}%)`
  };
}

/**
 * Generate disk usage table
 */
export function generateDiskUsageTable(metrics: SystemMetrics): Visualization {
  const headers = ['Device', 'Mount Point', 'Size', 'Used', 'Available', 'Use%'];
  const rows = metrics.disk.devices.map(device => [
    device.device,
    device.mountpoint,
    formatBytes(device.size),
    formatBytes(device.used),
    formatBytes(device.available),
    `${device.usedPercent.toFixed(1)}%`
  ]);

  return {
    type: 'table',
    data: {
      headers,
      rows,
      sortable: true
    },
    title: 'Disk Usage by Device',
    description: `${metrics.disk.devices.length} storage devices monitored`
  };
}

/**
 * Generate database connections table
 */
export function generateConnectionsTable(health: DatabaseHealth): Visualization {
  const headers = ['Connection State', 'Count', 'Percentage'];
  const rows = Object.entries(health.connections).map(([state, count]) => [
    state,
    count.toString(),
    `${((count / health.totalConnections) * 100).toFixed(1)}%`
  ]);

  return {
    type: 'table',
    data: {
      headers,
      rows,
      sortable: true
    },
    title: 'Database Connection States',
    description: `Total connections: ${health.totalConnections}`
  };
}

/**
 * Generate slow queries timeline
 */
export function generateSlowQueriesTimeline(health: DatabaseHealth): Visualization {
  const events = health.slowQueries.map(query => ({
    time: query.timestamp,
    title: `${query.query.substring(0, 50)}${query.query.length > 50 ? '...' : ''}`,
    description: `Duration: ${query.duration}ms | Database: ${query.database} | User: ${query.user}`,
    duration: query.duration,
    severity: query.duration > 5000 ? 'critical' as const :
              query.duration > 2000 ? 'high' as const :
              query.duration > 1000 ? 'medium' as const : 'low' as const,
    category: 'performance'
  }));

  return {
    type: 'timeline',
    data: { events },
    title: 'Slow Query Timeline',
    description: `${health.slowQueries.length} slow queries in the monitored period`
  };
}

/**
 * Generate service topology diagram
 */
export function generateServiceTopology(services: ServiceInfo[]): Visualization {
  const nodes = services.map(service => ({
    id: service.name,
    label: service.name,
    type: service.type,
    status: service.status,
    metadata: {
      version: service.version,
      uptime: service.uptime,
      ports: service.ports,
      endpoints: service.endpoints
    }
  }));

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

  return {
    type: 'diagram',
    data: { nodes, edges },
    title: 'Service Topology',
    description: `${services.length} services with ${edges.length} dependencies`,
    layout: 'hierarchical'
  };
}

/**
 * Generate comprehensive health report
 */
export function generateHealthReport(
  system?: SystemMetrics,
  database?: DatabaseHealth,
  services?: ServiceInfo[]
): string {
  const timestamp = new Date().toISOString();
  let report = `# Infrastructure Health Report
Generated: ${timestamp}
Server Version: 1.1.0

`;

  if (system) {
    report += `## System Metrics
- CPU Usage: ${system.cpu.usage}% (${system.cpu.cores} cores)
- Memory Usage: ${system.memory.usedPercent}% (${formatBytes(system.memory.used)}/${formatBytes(system.memory.total)})
- Load Average: ${system.loadAverage.one} (1m), ${system.loadAverage.five} (5m), ${system.loadAverage.fifteen} (15m)
- Uptime: ${formatUptime(system.uptime)}

### Disk Usage
${system.disk.devices.map(d =>
  `- ${d.device} (${d.mountpoint}): ${d.usedPercent.toFixed(1)}% used (${formatBytes(d.used)}/${formatBytes(d.size)})`
).join('\n')}

`;
  }

  if (database) {
    report += `## Database Health
- Total Connections: ${database.totalConnections}
- Connection States: ${Object.entries(database.connections).map(([state, count]) => `${state}: ${count}`).join(', ')}
- Slow Queries: ${database.slowQueries.length}

### Top Tables by Size
${database.tableSizes.slice(0, 10).map(t =>
  `- ${t.schema}.${t.table}: ${formatBytes(t.size)} (${t.rows.toLocaleString()} rows)`
).join('\n')}

`;
  }

  if (services) {
    report += `## Services Status
${services.map(s =>
  `- ${s.name} (${s.type}): ${s.status} ${s.version ? `v${s.version}` : ''}`
).join('\n')}

`;
  }

  return report;
}

/**
 * Format bytes to human readable string
 */
export function formatBytes(bytes: number, decimals = 2): string {
  if (bytes === 0) return '0 B';

  const k = 1024;
  const dm = decimals < 0 ? 0 : decimals;
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB', 'PB'];

  const i = Math.floor(Math.log(bytes) / Math.log(k));

  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(dm))} ${sizes[i]}`;
}

/**
 * Format uptime to human readable string
 */
export function formatUptime(seconds: number): string {
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);

  const parts = [];
  if (days > 0) parts.push(`${days}d`);
  if (hours > 0) parts.push(`${hours}h`);
  if (minutes > 0) parts.push(`${minutes}m`);

  return parts.join(' ') || '0m';
}

/**
 * Format duration in milliseconds to human readable string
 */
export function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms}ms`;
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`;
  if (ms < 3600000) return `${(ms / 60000).toFixed(1)}m`;
  return `${(ms / 3600000).toFixed(1)}h`;
}

/**
 * Validate image data and mime type
 */
export function validateImageData(data: string, mimeType: string): boolean {
  const supportedTypes = [
    'image/jpeg',
    'image/jpg',
    'image/png',
    'image/gif',
    'image/webp',
    'image/svg+xml'
  ];

  if (!supportedTypes.includes(mimeType)) {
    return false;
  }

  // Basic base64 validation
  try {
    const buffer = Buffer.from(data, 'base64');
    return buffer.length > 0;
  } catch {
    return false;
  }
}

/**
 * Extract dimensions from image data (basic implementation)
 */
export function extractImageDimensions(data: string, mimeType: string): { width?: number; height?: number } {
  // This is a simplified implementation
  // In a real scenario, you'd use a proper image parsing library
  try {
    const buffer = Buffer.from(data, 'base64');

    if (mimeType === 'image/png' && buffer.length > 24) {
      const width = buffer.readUInt32BE(16);
      const height = buffer.readUInt32BE(20);
      return { width, height };
    }

    if ((mimeType === 'image/jpeg' || mimeType === 'image/jpg') && buffer.length > 10) {
      // JPEG dimension extraction would require more complex parsing
      return {};
    }

    return {};
  } catch {
    return {};
  }
}

/**
 * Create error response for multimodal tools
 */
export function createErrorResponse(
  error: Error,
  context?: string,
  metadata?: Record<string, unknown>
): MultimodalResponse {
  return {
    content: [{
      type: 'text',
      text: `Error${context ? ` in ${context}` : ''}: ${error.message}`,
      metadata: { error: true }
    }],
    structuredContent: {
      error: true,
      message: error.message,
      stack: error.stack,
      context
    },
    metadata: createResponseMetadata({
      source: 'claude-mm-error-handler',
      warnings: ['Operation failed due to error'],
      debug: { originalError: error.message, ...metadata }
    })
  };
}

/**
 * Merge multiple multimodal responses
 */
export function mergeMultimodalResponses(responses: MultimodalResponse[]): MultimodalResponse {
  if (responses.length === 0) {
    throw new Error('Cannot merge empty responses array');
  }

  if (responses.length === 1) {
    return responses[0];
  }

  const merged: MultimodalResponse = {
    content: [],
    visualizations: [],
    attachments: [],
    structuredContent: {},
    metadata: createResponseMetadata({
      source: 'claude-mm-merger',
      processingTime: Date.now()
    })
  };

  for (const response of responses) {
    merged.content.push(...response.content);

    if (response.visualizations) {
      merged.visualizations!.push(...response.visualizations);
    }

    if (response.attachments) {
      merged.attachments!.push(...response.attachments);
    }

    if (response.structuredContent) {
      Object.assign(merged.structuredContent!, response.structuredContent);
    }
  }

  return merged;
}