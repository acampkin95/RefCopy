import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import type { CloudflareDnsService } from '../../src/services/cloudflareDnsService.js';
import type { HeartbeatService } from '../../src/services/heartbeatService.js';
import type { LogIngestorService } from '../../src/services/logIngestor.js';
import type { MeshRegistryStore, MeshAgentRecord } from '../../src/services/meshRegistry.js';
import type { StructuredThinkingService } from '../../src/services/structuredThinking.js';
import type { ToolDependencies } from '../../src/tools/registerTools.js';

/**
 * Test utilities for MCP server testing
 */

export interface MockToolDependencies extends ToolDependencies {
  dnsService: jest.Mocked<CloudflareDnsService>;
  registry: jest.Mocked<MeshRegistryStore>;
  heartbeatService: jest.Mocked<HeartbeatService>;
  structuredThinking: jest.Mocked<StructuredThinkingService>;
  logIngestor: jest.Mocked<LogIngestorService>;
  credentialSalt: string;
  staleThresholdMs: number;
  updatePanelMetrics: jest.MockedFunction<(agents: MeshAgentRecord[]) => void>;
}

export interface MockMcpServer {
  registerTool: jest.MockedFunction<McpServer['registerTool']>;
  registeredTools: Array<{
    name: string;
    description: string;
    handler: Function;
    inputSchema: any;
  }>;
}

/**
 * Creates a mock MCP server for testing tool registration
 */
export function createMockMcpServer(): MockMcpServer {
  const registeredTools: Array<{
    name: string;
    description: string;
    handler: Function;
    inputSchema: any;
  }> = [];

  const registerTool = jest.fn().mockImplementation((name: string, definition: any, handler: Function) => {
    registeredTools.push({
      name,
      description: definition.description,
      handler,
      inputSchema: definition.inputSchema,
    });
  });

  return {
    registerTool,
    registeredTools,
  } as unknown as MockMcpServer;
}

/**
 * Creates mock tool dependencies with sensible defaults
 */
export function createMockDependencies(): MockToolDependencies {
  const mockDnsService = {
    listRecords: jest.fn(),
    ensureRecord: jest.fn(),
    deleteRecord: jest.fn(),
    updateRecord: jest.fn(),
    resolveHostname: jest.fn(),
    markOffline: jest.fn(),
  } as unknown as jest.Mocked<CloudflareDnsService>;

  const mockRegistry = {
    listAgents: jest.fn(),
    getAgent: jest.fn(),
    markDnsUpdate: jest.fn(),
    recordHeartbeat: jest.fn(),
    authorizePendingMac: jest.fn(),
    findStaleAgents: jest.fn(),
    markAgentInactive: jest.fn(),
    initialize: jest.fn(),
    close: jest.fn(),
  } as unknown as jest.Mocked<MeshRegistryStore>;

  // Note: HeartbeatService is a class with constructor dependencies
  // In tests, use jest.mock() to properly mock it
  const mockHeartbeatService = {
    verifySharedSecret: jest.fn(),
    handleHeartbeat: jest.fn(),
    authorizePendingMac: jest.fn(),
  } as unknown as jest.Mocked<HeartbeatService>;

  const mockStructuredThinking = {
    reloadFrameworkConfig: jest.fn(),
    getFrameworkConfig: jest.fn(),
    getFramework: jest.fn(),
    trackThoughts: jest.fn(),
    ensureStorageFile: jest.fn(),
    bootstrapFromWorkspace: jest.fn(),
    loadStoredTimeline: jest.fn(),
    saveStoredTimeline: jest.fn(),
    getTimeline: jest.fn().mockReturnValue([]),
    clearTimeline: jest.fn(),
    reviseThought: jest.fn(),
    filterTimeline: jest.fn(),
    getStageTransitions: jest.fn(),
    exportThoughts: jest.fn(),
    importThoughts: jest.fn(),
    normaliseTimeline: jest.fn(),
    summarizeTimeline: jest.fn(),
    appendThoughtRecord: jest.fn(),
    exportToFile: jest.fn(),
    diagnoseTimeline: jest.fn(),
    generateReport: jest.fn().mockReturnValue({
      summary: 'Test summary',
      timeline: [],
      insights: [],
      recommendations: []
    }),
  } as unknown as jest.Mocked<StructuredThinkingService>;

  const mockLogIngestor = {
    db: {} as any,
    insertStmt: {} as any,
    insertFtsStmt: {} as any,
    bumpRepeatStmt: {} as any,
    cleanupExpiredStmt: {} as any,
    queryRecentStmt: {} as any,
    queryStmt: {} as any,
    summaryStmt: {} as any,
    securityStmt: {} as any,
    fetchIdByChecksumStmt: {} as any,
    deleteBeforeStmt: {} as any,
    deleteBeforeFtsStmt: {} as any,
    totalCountStmt: {} as any,
    trimExcessStmt: {} as any,
    deleteByIdsStmt: {} as any,
    deleteByIdsFtsStmt: {} as any,
    summaryByServiceStmt: {} as any,
    ingestionCount: 0,
    cleanupInterval: 0,
    previewLength: 0,
    compressionQuality: 0,
    query: jest.fn(),
    summary: jest.fn(),
    ingest: jest.fn(),
    recentSecurityEvents: jest.fn(),
  } as unknown as jest.Mocked<LogIngestorService>;

  const mockUpdatePanelMetrics = jest.fn();

  return {
    dnsService: mockDnsService,
    registry: mockRegistry,
    heartbeatService: mockHeartbeatService,
    structuredThinking: mockStructuredThinking,
    logIngestor: mockLogIngestor,
    credentialSalt: 'test-salt-12345',
    staleThresholdMs: 300000,
    updatePanelMetrics: mockUpdatePanelMetrics,
  };
}

/**
 * Sample test data for DNS records
 */
export const sampleDnsRecords = [
  {
    id: 'rec_1234567890abcdef',
    type: 'A' as const,
    name: 'test-agent.acdev.host',
    content: '192.168.1.100',
    ttl: 300,
    proxied: false,
  },
  {
    id: 'rec_abcdef1234567890',
    type: 'AAAA' as const,
    name: 'test-agent-v6.acdev.host',
    content: '2001:db8::1',
    ttl: 300,
    proxied: false,
  },
];

/**
 * Sample test data for mesh agents
 */
export const sampleMeshAgents: MeshAgentRecord[] = [
  {
    agentName: 'test-agent',
    macAddress: '00:11:22:33:44:55',
    ipAddress: '192.168.1.100',
    hostname: 'test-machine',
    dnsLabel: 'test-agent',
    lastHeartbeat: new Date('2025-01-01T12:00:00Z'),
    status: 'active' as const,
    serviceRole: 'worker',
    metadata: { version: '1.0.0' },
  },
  {
    agentName: 'stale-agent',
    macAddress: '66:77:88:99:aa:bb',
    ipAddress: '192.168.1.101',
    hostname: 'stale-machine',
    dnsLabel: 'stale-agent',
    lastHeartbeat: new Date('2024-12-31T12:00:00Z'), // Stale
    status: 'inactive' as const,
    serviceRole: 'monitor',
    metadata: { version: '0.9.0' },
  },
];

/**
 * Test helper to validate tool response format
 */
export function validateToolResponse(response: any): void {
  expect(response).toBeDefined();
  expect(response).toHaveProperty('content');
  expect(Array.isArray(response.content)).toBe(true);
  expect(response.content.length).toBeGreaterThan(0);

  // Check content structure
  response.content.forEach((item: any) => {
    expect(item).toHaveProperty('type');
    expect(item.type).toBe('text');
    expect(item).toHaveProperty('text');
    expect(typeof item.text).toBe('string');
  });
}

/**
 * Test helper to validate error response format
 */
export function validateErrorResponse(response: any): void {
  expect(response).toBeDefined();
  expect(response).toHaveProperty('content');
  expect(response).toHaveProperty('isError', true);
  expect(response).toHaveProperty('structuredContent');

  const { structuredContent } = response;
  expect(structuredContent).toHaveProperty('error');
  expect(structuredContent).toHaveProperty('errorId');
  expect(structuredContent).toHaveProperty('tool');
  expect(structuredContent).toHaveProperty('timestamp');
}

/**
 * Helper to create test environment variables
 */
export function setupTestEnvironment(): void {
  process.env.NODE_ENV = 'test';
  process.env.CLOUDFLARE_API_TOKEN = 'test-token-123';
  process.env.CLOUDFLARE_ACCOUNT_ID = 'test-account-123';
  process.env.CLOUDFLARE_ZONE_ID = 'test-zone-123';
  process.env.CLOUDFLARE_BASE_HOSTNAME = 'test.example.com';
  process.env.CLOUDFLARE_MCP_DB_URL = 'sqlite::memory:';
  process.env.CLOUDFLARE_MCP_HEARTBEAT_SECRET = 'test-secret-123';
  process.env.CLOUDFLARE_MCP_LOG_INGEST_TOKEN = 'test-ingest-123';
}

/**
 * Helper to clean up test environment
 */
export function teardownTestEnvironment(): void {
  delete process.env.NODE_ENV;
  delete process.env.CLOUDFLARE_API_TOKEN;
  delete process.env.CLOUDFLARE_ACCOUNT_ID;
  delete process.env.CLOUDFLARE_ZONE_ID;
  delete process.env.CLOUDFLARE_BASE_HOSTNAME;
  delete process.env.CLOUDFLARE_MCP_DB_URL;
  delete process.env.CLOUDFLARE_MCP_HEARTBEAT_SECRET;
  delete process.env.CLOUDFLARE_MCP_LOG_INGEST_TOKEN;
}

/**
 * Helper to simulate tool execution with proper error handling
 */
export async function executeToolSafely(
  handler: Function,
  args: any = {},
  expectError: boolean = false
): Promise<any> {
  try {
    const result = await handler(args);

    if (expectError) {
      expect(result).toHaveProperty('isError', true);
      validateErrorResponse(result);
    } else {
      validateToolResponse(result);
    }

    return result;
  } catch (error) {
    if (!expectError) {
      throw error;
    }
    return error;
  }
}