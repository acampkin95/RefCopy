/**
 * Helper utilities for integration testing
 */

/**
 * Creates a mock fetch function for API testing
 */
export function createMockFetch(): jest.MockedFunction<typeof fetch> {
  const mockFetch = jest.fn() as jest.MockedFunction<typeof fetch>;
  global.fetch = mockFetch;
  return mockFetch;
}

/**
 * Creates a mock Cloudflare API response
 */
export function mockCloudflareResponse(data: {
  result?: any;
  success: boolean;
  errors?: Array<{ code: number; message: string }>;
  messages?: Array<{ code: number; message: string }>;
}): Response {
  const jsonData = JSON.stringify(data);
  const response = {
    ok: data.success,
    status: data.success ? 200 : 400,
    statusText: data.success ? 'OK' : 'Bad Request',
    headers: new Headers({
      'Content-Type': 'application/json',
    }),
    json: jest.fn().mockResolvedValue(data),
    text: jest.fn().mockResolvedValue(jsonData),
  } as unknown as Response;

  return response;
}

/**
 * Creates a mock PostgreSQL pool for database testing
 */
export function createMockPostgresPool() {
  const mockClient = {
    query: jest.fn(),
    release: jest.fn(),
  };

  const mockPool = {
    connect: jest.fn().mockResolvedValue(mockClient),
    query: jest.fn(),
    end: jest.fn(),
    totalCount: 10,
    idleCount: 5,
    waitingCount: 0,
    on: jest.fn(), // Add event listener support
  };

  return { mockPool, mockClient };
}

/**
 * Creates a mock Redis client for Redis testing
 */
export function createMockRedisClient() {
  return {
    ping: jest.fn().mockResolvedValue('PONG'),
    info: jest.fn().mockResolvedValue('redis_version:7.0.0\r\nuptime_in_seconds:3600'),
    memory: jest.fn().mockResolvedValue({
      'used_memory': 1048576,
      'used_memory_human': '1.00M',
      'used_memory_peak': 2097152,
    }),
    slowlog: jest.fn().mockResolvedValue([]),
    client: {
      list: jest.fn().mockResolvedValue('id=123 addr=127.0.0.1:12345'),
    },
    dbsize: jest.fn().mockResolvedValue(100),
    bgsave: jest.fn().mockResolvedValue('Background saving started'),
    flushdb: jest.fn().mockResolvedValue('OK'),
    disconnect: jest.fn().mockResolvedValue(undefined),
    status: 'ready',
  };
}

/**
 * Creates sample test data for mesh agents
 */
export function createSampleAgentData() {
  return {
    agentName: 'test-agent-001',
    macAddress: '00:11:22:33:44:55',
    ipAddress: '192.168.1.100',
    hostname: 'test-machine',
    dnsLabel: 'test-agent-001',
    serviceRole: 'worker',
    metadata: { version: '1.0.0', environment: 'test' },
  };
}

/**
 * Creates sample DNS record data
 */
export function createSampleDnsRecords() {
  return [
    {
      id: 'rec_test_001',
      name: 'agent-001.test.example.com',
      type: 'A' as const,
      content: '192.168.1.100',
      ttl: 300,
      proxied: false,
    },
    {
      id: 'rec_test_002',
      name: 'agent-002.test.example.com',
      type: 'AAAA' as const,
      content: '2001:db8::1',
      ttl: 300,
      proxied: false,
    },
  ];
}

/**
 * Helper to wait for async operations in tests
 */
export function waitForAsync(ms: number = 0): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms));
}

/**
 * Helper to create environment variables for testing
 */
export function setTestEnvironment(overrides: Record<string, string> = {}) {
  const defaults = {
    NODE_ENV: 'test',
    CLOUDFLARE_API_TOKEN: 'test-token-123',
    CLOUDFLARE_ACCOUNT_ID: 'test-account-123',
    CLOUDFLARE_ZONE_ID: 'test-zone-123',
    CLOUDFLARE_BASE_HOSTNAME: 'test.example.com',
    POSTGRES_HOST: 'localhost',
    POSTGRES_PORT: '5432',
    POSTGRES_USER: 'test_user',
    POSTGRES_PASSWORD: 'test_password',
    POSTGRES_DB: 'test_db',
    REDIS_HOST: 'localhost',
    REDIS_PORT: '6379',
    REDIS_PASSWORD: '',
    REDIS_DB: '0',
  };

  Object.assign(process.env, defaults, overrides);
}

/**
 * Helper to clean up test environment
 */
export function cleanupTestEnvironment(keys: string[] = []) {
  const defaultKeys = [
    'NODE_ENV',
    'CLOUDFLARE_API_TOKEN',
    'CLOUDFLARE_ACCOUNT_ID',
    'CLOUDFLARE_ZONE_ID',
    'CLOUDFLARE_BASE_HOSTNAME',
    'POSTGRES_HOST',
    'POSTGRES_PORT',
    'POSTGRES_USER',
    'POSTGRES_PASSWORD',
    'POSTGRES_DB',
    'REDIS_HOST',
    'REDIS_PORT',
    'REDIS_PASSWORD',
    'REDIS_DB',
  ];

  [...defaultKeys, ...keys].forEach(key => {
    delete process.env[key];
  });
}

/**
 * Mock date helper for consistent test timing
 */
export function mockCurrentTime(isoString: string = '2025-01-01T12:00:00.000Z') {
  const mockDate = new Date(isoString);
  const OriginalDate = Date;
  jest.spyOn(global, 'Date')
    .mockImplementation((...args: unknown[]) => {
      if (!args || args.length === 0) {
        return mockDate;
      }
      return new (OriginalDate as any)(...args);
    });

  (Date as any).now = jest.fn(() => mockDate.getTime());
  return mockDate;
}