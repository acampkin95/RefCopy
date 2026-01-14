/**
 * TypeScript type definitions for Claude Multimodal (claude-mm) Wrapper
 */

import type { z } from 'zod';

// Base multimodal content types
export interface TextContent {
  type: 'text';
  text: string;
  metadata?: Record<string, unknown>;
}

export interface ImageContent {
  type: 'image';
  data: string; // base64 encoded
  mimeType: string;
  alt?: string;
  width?: number;
  height?: number;
  metadata?: Record<string, unknown>;
}

export interface FileContent {
  type: 'file';
  name: string;
  content: string; // base64 encoded
  mimeType: string;
  size?: number;
  lastModified?: string;
  metadata?: Record<string, unknown>;
}

export interface JsonContent {
  type: 'json';
  data: Record<string, unknown>;
  schema?: string;
  metadata?: Record<string, unknown>;
}

export type MultimodalContent = TextContent | ImageContent | FileContent | JsonContent;

// Visualization types
export interface ChartVisualization {
  type: 'chart';
  data: {
    type: 'line' | 'bar' | 'pie' | 'doughnut' | 'area' | 'scatter';
    labels: string[];
    datasets: Array<{
      label: string;
      data: number[];
      borderColor?: string | string[];
      backgroundColor?: string | string[];
      tension?: number;
    }>;
  };
  title?: string;
  description?: string;
  options?: Record<string, unknown>;
}

export interface DiagramVisualization {
  type: 'diagram';
  data: {
    nodes: Array<{
      id: string;
      label: string;
      type?: string;
      status?: string;
      position?: { x: number; y: number };
      metadata?: Record<string, unknown>;
    }>;
    edges: Array<{
      from: string;
      to: string;
      type?: string;
      weight?: number;
      metadata?: Record<string, unknown>;
    }>;
  };
  title?: string;
  description?: string;
  layout?: 'hierarchical' | 'network' | 'circular' | 'force';
}

export interface TableVisualization {
  type: 'table';
  data: {
    headers: string[];
    rows: Array<Array<string | number | boolean>>;
    sortable?: boolean;
    searchable?: boolean;
  };
  title?: string;
  description?: string;
  pagination?: {
    pageSize: number;
    currentPage: number;
    totalRows: number;
  };
}

export interface GraphVisualization {
  type: 'graph';
  data: {
    datasets: Array<{
      label: string;
      data: Array<{ x: number; y: number; z?: number }>;
      pointColor?: string;
      lineColor?: string;
    }>;
  };
  title?: string;
  description?: string;
  axes?: {
    x: { label: string; min?: number; max?: number };
    y: { label: string; min?: number; max?: number };
    z?: { label: string; min?: number; max?: number };
  };
}

export interface TimelineVisualization {
  type: 'timeline';
  data: {
    events: Array<{
      time: string;
      title: string;
      description?: string;
      duration?: number;
      severity?: 'low' | 'medium' | 'high' | 'critical';
      category?: string;
      metadata?: Record<string, unknown>;
    }>;
  };
  title?: string;
  description?: string;
  timeRange?: {
    start: string;
    end: string;
  };
}

export type Visualization =
  | ChartVisualization
  | DiagramVisualization
  | TableVisualization
  | GraphVisualization
  | TimelineVisualization;

// Attachment types
export interface Attachment {
  filename: string;
  content: string; // base64 encoded
  mimeType: string;
  size?: number;
  description?: string;
  category?: 'report' | 'config' | 'log' | 'script' | 'data';
  metadata?: Record<string, unknown>;
}

// Response metadata
export interface ResponseMetadata {
  timestamp: string;
  serverVersion: string;
  requestId?: string;
  processingTime?: number;
  source?: string;
  cacheHit?: boolean;
  warnings?: string[];
  debug?: Record<string, unknown>;
}

// Complete multimodal response
export interface MultimodalResponse {
  content: MultimodalContent[];
  structuredContent?: Record<string, unknown>;
  visualizations?: Visualization[];
  attachments?: Attachment[];
  metadata: ResponseMetadata;
}

// Tool handler types
export type MultimodalToolHandler = (params: any) => Promise<MultimodalResponse>;

export interface MultimodalToolDefinition {
  schema: z.ZodSchema<any>;
  handler: MultimodalToolHandler;
  description?: string;
  examples?: Array<{
    input: any;
    output: MultimodalResponse;
  }>;
}

// System metrics types for visualizations
export interface SystemMetrics {
  cpu: {
    usage: number;
    cores: number;
    history?: number[];
    processes?: Array<{
      pid: number;
      name: string;
      cpu: number;
      memory: number;
    }>;
  };
  memory: {
    total: number;
    used: number;
    free: number;
    usedPercent: number;
    available: number;
    buffers?: number;
    cached?: number;
  };
  disk: {
    devices: Array<{
      device: string;
      mountpoint: string;
      size: number;
      used: number;
      available: number;
      usedPercent: number;
    }>;
  };
  network: {
    interfaces: Array<{
      name: string;
      rxBytes: number;
      txBytes: number;
      rxPackets: number;
      txPackets: number;
      errors: number;
    }>;
  };
  uptime: number;
  loadAverage: {
    one: number;
    five: number;
    fifteen: number;
  };
}

// Database health types
export interface DatabaseHealth {
  connections: Record<string, number>;
  totalConnections: number;
  slowQueries: Array<{
    query: string;
    duration: number;
    timestamp: string;
    database: string;
    user: string;
  }>;
  tableSizes: Array<{
    schema: string;
    table: string;
    size: number;
    rows: number;
  }>;
  indexUsage: Array<{
    schema: string;
    table: string;
    index: string;
    usage: number;
    size: number;
  }>;
  replication?: {
    lag: number;
    status: string;
  };
}

// Service information for topology diagrams
export interface ServiceInfo {
  name: string;
  type: 'database' | 'cache' | 'web' | 'api' | 'queue' | 'storage' | 'monitoring' | 'other';
  status: 'healthy' | 'warning' | 'critical' | 'unknown';
  version?: string;
  uptime?: number;
  dependencies?: string[];
  ports?: number[];
  endpoints?: string[];
  metadata?: Record<string, unknown>;
}

// Configuration for multimodal wrapper
export interface ClaudeMmConfig {
  enableVisualizations: boolean;
  enableAttachments: boolean;
  maxAttachmentSize: number; // in bytes
  supportedImageTypes: string[];
  supportedFileTypes: string[];
  cachingEnabled: boolean;
  cacheTimeout: number; // in milliseconds
  debugMode: boolean;
}

// Error types
export class MultimodalError extends Error {
  public readonly code: string;
  public readonly details?: Record<string, unknown>;

  constructor(message: string, code: string, details?: Record<string, unknown>) {
    super(message);
    this.name = 'MultimodalError';
    this.code = code;
    this.details = details;
  }
}

// Event types for real-time updates
export interface MultimodalEvent {
  type: 'visualization_update' | 'data_refresh' | 'error' | 'warning' | 'info';
  timestamp: string;
  source: string;
  data: Record<string, unknown>;
  metadata?: Record<string, unknown>;
}

export type MultimodalEventHandler = (event: MultimodalEvent) => void;

// Export utility types
export type DeepPartial<T> = {
  [P in keyof T]?: T[P] extends object ? DeepPartial<T[P]> : T[P];
};

export type RequireAtLeastOne<T> = {
  [K in keyof T]-?: Required<Pick<T, K>> & Partial<Pick<T, Exclude<keyof T, K>>>;
}[keyof T];

// Template types for common use cases
export interface SystemDashboardData {
  system: SystemMetrics;
  services: ServiceInfo[];
  alerts?: Array<{
    severity: 'low' | 'medium' | 'high' | 'critical';
    message: string;
    timestamp: string;
    source: string;
  }>;
}

export interface DatabaseDashboardData {
  database: DatabaseHealth;
  performance: {
    qps: number; // queries per second
    avgResponseTime: number;
    connections: number;
    lockCount: number;
  };
  storage: {
    totalSize: number;
    usedSize: number;
    availableSize: number;
  };
}

export interface NetworkDashboardData {
  topology: ServiceInfo[];
  traffic: {
    inbound: number;
    outbound: number;
    errors: number;
  };
  latency: Array<{
    source: string;
    target: string;
    latency: number;
    timestamp: string;
  }>;
}