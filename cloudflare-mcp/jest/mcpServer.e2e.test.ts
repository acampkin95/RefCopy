import { registerTools } from '../src/tools/registerTools';
import {
  createMockMcpServer,
  createMockDependencies,
  sampleDnsRecords,
  sampleMeshAgents,
  validateToolResponse,
  validateErrorResponse,
  executeToolSafely,
  setupTestEnvironment,
  teardownTestEnvironment,
} from './utils/testHelpers';

describe('MCP Server E2E Tests', () => {
  let mockServer: ReturnType<typeof createMockMcpServer>;
  let mockDeps: ReturnType<typeof createMockDependencies>;

  beforeAll(() => {
    setupTestEnvironment();
  });

  afterAll(() => {
    teardownTestEnvironment();
  });

  beforeEach(() => {
    mockServer = createMockMcpServer();
    mockDeps = createMockDependencies();

    // Setup default mock responses
    mockDeps.dnsService.listRecords.mockResolvedValue(sampleDnsRecords);
    mockDeps.registry.listAgents.mockResolvedValue(sampleMeshAgents);
    mockDeps.structuredThinking.getTimeline.mockReturnValue([]);
    mockDeps.structuredThinking.generateReport.mockReturnValue({
      format: 'json' as const,
      content: 'Test report',
      diagnostics: {
        stageCoverage: { planning: 0, execution: 0, review: 0 },
        missingStages: [],
        lastUpdated: new Date().toISOString(),
        staleEntries: [],
        highImportancePending: [],
        sourceSummaries: [],
        tagCloud: {},
        totalThoughts: 0,
      },
      summary: {
        timeline: [],
        stageTally: {},
        tags: {},
        importanceBreakdown: {},
        progress: {
          total: 0,
          completed: 0,
          remaining: 0,
          percentage: 0,
        },
        relatedThoughts: [],
        summary: 'Test summary',
        branchInsights: [],
        feedbackSignals: [],
      },
      timeline: [],
    });
    mockDeps.logIngestor.query.mockReturnValue({
      entries: [],
      nextCursor: undefined,
    });
  });

  describe('Tool Registration', () => {
    it('should register all 8 MCP tools', () => {
      registerTools(mockServer as any, mockDeps);

      expect(mockServer.registerTool).toHaveBeenCalledTimes(8);
      expect(mockServer.registeredTools).toHaveLength(8);

      const toolNames = mockServer.registeredTools.map((t) => t.name);
      expect(toolNames).toContain('cloudflare.dns.list');
      expect(toolNames).toContain('cloudflare.dns.upsert');
      expect(toolNames).toContain('cloudflare.dns.delete');
      expect(toolNames).toContain('mesh.registry.list');
      expect(toolNames).toContain('mesh.registry.get');
      expect(toolNames).toContain('mesh.registry.authorize-mac');
      expect(toolNames).toContain('panel.snapshot');
      expect(toolNames).toContain('panel.logs.query');
    });

    it('should register tools with proper descriptions', () => {
      registerTools(mockServer as any, mockDeps);

      mockServer.registeredTools.forEach((tool) => {
        expect(tool.name).toBeDefined();
        expect(tool.description).toBeDefined();
        expect(tool.description.length).toBeGreaterThan(0);
        expect(tool.inputSchema).toBeDefined();
      });
    });
  });

  describe('Cloudflare DNS Tools', () => {
    beforeEach(() => {
      registerTools(mockServer as any, mockDeps);
    });

    describe('cloudflare.dns.list', () => {
      it('should list all DNS records when no filters provided', async () => {
        const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.list');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, {});
        validateToolResponse(result);

        expect(mockDeps.dnsService.listRecords).toHaveBeenCalledWith({});
        expect(result.structuredContent).toHaveProperty('records');
        expect(result.structuredContent.records).toEqual(sampleDnsRecords);
      });

      it('should filter DNS records by name when provided', async () => {
        const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.list');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, { name: 'test-agent' });
        validateToolResponse(result);

        expect(mockDeps.dnsService.listRecords).toHaveBeenCalledWith({
          name: 'test-agent',
        });
      });

      it('should filter DNS records by type when provided', async () => {
        const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.list');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, { type: 'A' });
        validateToolResponse(result);

        expect(mockDeps.dnsService.listRecords).toHaveBeenCalledWith({
          type: 'A',
        });
      });

      it('should handle errors gracefully', async () => {
        mockDeps.dnsService.listRecords.mockRejectedValue(new Error('API error'));

        const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.list');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, {}, true);
        validateErrorResponse(result);

        expect(result.structuredContent.error).toBe('API error');
        expect(result.structuredContent.tool).toBe('cloudflare.dns.list');
        expect(result.structuredContent.errorId).toBeDefined();
      });
    });

    describe('cloudflare.dns.upsert', () => {
      it('should create a new DNS record', async () => {
        const mockRecord = {
          hostname: 'new-agent.acdev.host',
          recordId: 'rec_new123',
          type: 'A' as const,
          changed: true,
        };
        mockDeps.dnsService.ensureRecord.mockResolvedValue(mockRecord);

        const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.upsert');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, {
          agentName: 'new-agent',
          macAddress: '00:11:22:33:44:55',
          ipAddress: '192.168.1.200',
        });
        validateToolResponse(result);

        expect(mockDeps.dnsService.ensureRecord).toHaveBeenCalledWith({
          agentName: 'new-agent',
          dnsLabel: 'new-agent',
          macAddress: '00:11:22:33:44:55',
          ipAddress: '192.168.1.200',
          ttl: undefined,
          metadata: undefined,
        });
        expect(mockDeps.registry.markDnsUpdate).toHaveBeenCalledWith('new-agent');
      });

      it('should use custom dnsLabel when provided', async () => {
        const mockRecord = { hostname: 'custom-label', recordId: 'rec_custom', type: 'A' as const, changed: true };
        mockDeps.dnsService.ensureRecord.mockResolvedValue(mockRecord);

        const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.upsert');
        expect(tool).toBeDefined();

        await executeToolSafely(tool!.handler, {
          agentName: 'test-agent',
          macAddress: '00:11:22:33:44:55',
          ipAddress: '192.168.1.200',
          dnsLabel: 'custom-label',
          ttl: 600,
        });

        expect(mockDeps.dnsService.ensureRecord).toHaveBeenCalledWith({
          agentName: 'test-agent',
          dnsLabel: 'custom-label',
          macAddress: '00:11:22:33:44:55',
          ipAddress: '192.168.1.200',
          ttl: 600,
          metadata: undefined,
        });
      });

      it('should handle errors gracefully', async () => {
        mockDeps.dnsService.ensureRecord.mockRejectedValue(new Error('Permission denied'));

        const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.upsert');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(
          tool!.handler,
          {
            agentName: 'test-agent',
            macAddress: '00:11:22:33:44:55',
            ipAddress: '192.168.1.200',
          },
          true
        );
        validateErrorResponse(result);

        expect(result.structuredContent.error).toBe('Permission denied');
      });
    });

    describe('cloudflare.dns.delete', () => {
      it('should delete a DNS record by ID', async () => {
        const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.delete');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, { recordId: 'rec_123456' });
        validateToolResponse(result);

        expect(mockDeps.dnsService.deleteRecord).toHaveBeenCalledWith('rec_123456');
      });

      it('should delete multiple records by name', async () => {
        mockDeps.dnsService.listRecords.mockResolvedValue([
          { id: 'rec_1', type: 'A' as const, name: 'test.example.com', content: '192.168.1.1', ttl: 300, proxied: false },
          { id: 'rec_2', type: 'AAAA' as const, name: 'test.example.com', content: '::1', ttl: 300, proxied: false },
        ]);

        const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.delete');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, { name: 'test.example.com' });
        validateToolResponse(result);

        expect(mockDeps.dnsService.listRecords).toHaveBeenCalledWith({ name: 'test.example.com' });
        expect(mockDeps.dnsService.deleteRecord).toHaveBeenCalledTimes(2);
        expect(mockDeps.dnsService.deleteRecord).toHaveBeenCalledWith('rec_1');
        expect(mockDeps.dnsService.deleteRecord).toHaveBeenCalledWith('rec_2');
      });

      it('should handle non-existent record gracefully', async () => {
        mockDeps.dnsService.listRecords.mockResolvedValue([]);

        const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.delete');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, { name: 'nonexistent.example.com' });
        validateToolResponse(result);

        expect(result.content[0].text).toContain('No records found');
      });
    });
  });

  describe('Mesh Registry Tools', () => {
    beforeEach(() => {
      registerTools(mockServer as any, mockDeps);
    });

    describe('mesh.registry.list', () => {
      it('should list all mesh agents', async () => {
        const tool = mockServer.registeredTools.find((t) => t.name === 'mesh.registry.list');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, {});
        validateToolResponse(result);

        expect(mockDeps.registry.listAgents).toHaveBeenCalled();
        expect(result.structuredContent.agents).toEqual(sampleMeshAgents);
      });
    });

    describe('mesh.registry.get', () => {
      it('should retrieve a specific agent by name', async () => {
        const agent = sampleMeshAgents[0];
        mockDeps.registry.getAgent.mockResolvedValue(agent);

        const tool = mockServer.registeredTools.find((t) => t.name === 'mesh.registry.get');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, { agentName: 'test-agent' });
        validateToolResponse(result);

        expect(mockDeps.registry.getAgent).toHaveBeenCalledWith('test-agent');
        expect(result.structuredContent.agent).toEqual(agent);
      });

      it('should return error for non-existent agent', async () => {
        mockDeps.registry.getAgent.mockResolvedValue(undefined);

        const tool = mockServer.registeredTools.find((t) => t.name === 'mesh.registry.get');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, { agentName: 'nonexistent' }, true);
        validateErrorResponse(result);

        expect(result.content[0].text).toContain('Agent nonexistent not found');
        expect(result.isError).toBe(true);
      });
    });

    describe('mesh.registry.authorize-mac', () => {
      it('should authorize a pending MAC address change', async () => {
        const authorizedAgent = { ...sampleMeshAgents[0], pendingMac: null };
        mockDeps.heartbeatService.authorizePendingMac.mockResolvedValue(authorizedAgent);

        const tool = mockServer.registeredTools.find((t) => t.name === 'mesh.registry.authorize-mac');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, {
          agentName: 'test-agent',
          adminToken: 'admin-token-123',
        });
        validateToolResponse(result);

        expect(mockDeps.heartbeatService.authorizePendingMac).toHaveBeenCalledWith(
          'test-agent',
          'admin-token-123'
        );
        expect(result.structuredContent.record).toEqual(authorizedAgent);
      });
    });
  });

  describe('Panel Tools', () => {
    beforeEach(() => {
      registerTools(mockServer as any, mockDeps);
    });

    describe('panel.snapshot', () => {
      it('should generate admin panel snapshot with default options', async () => {
        const mockOverview = {
          stats: {
            totalAgents: 2,
            activeAgents: 1,
            staleAgents: 1,
          },
          credentialPrintout: 'Test credentials',
        };

        // Mock the buildPanelOverview function
        jest.doMock('../src/services/adminPanelView', () => ({
          buildPanelOverview: jest.fn().mockReturnValue(mockOverview),
        }));

        const tool = mockServer.registeredTools.find((t) => t.name === 'panel.snapshot');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, {});
        validateToolResponse(result);

        expect(mockDeps.registry.listAgents).toHaveBeenCalled();
        expect(mockDeps.structuredThinking.getTimeline).toHaveBeenCalled();
        expect(mockDeps.structuredThinking.generateReport).toHaveBeenCalled();
        expect(result.structuredContent).toHaveProperty('overview');
        expect(result.structuredContent).toHaveProperty('structuredThoughts');
      });

      it('should respect includeTimeline and maxEntries options', async () => {
        const tool = mockServer.registeredTools.find((t) => t.name === 'panel.snapshot');
        expect(tool).toBeDefined();

        await executeToolSafely(tool!.handler, {
          includeTimeline: false,
          maxEntries: 25,
        });

        expect(mockDeps.structuredThinking.generateReport).toHaveBeenCalledWith([], {
          format: 'json',
          includeTimeline: false,
          maxEntries: 25,
        });
      });
    });

    describe('panel.logs.query', () => {
      it('should query logs with no filters', async () => {
        const now = new Date().toISOString();
        const mockLogEntries = [
          {
            id: 1,
            service: 'test-service',
            nodeId: 'node-1',
            level: 'error' as const,
            category: 'application' as const,
            message: 'Test error',
            firstSeen: now,
            lastSeen: now,
            repeatCount: 1,
            investigationStatus: 'pending' as const,
            tags: [],
            payloadSize: { compressed: 0, raw: 0 },
          },
        ];

        mockDeps.logIngestor.query.mockReturnValue({
          entries: mockLogEntries,
          nextCursor: undefined,
        });

        const tool = mockServer.registeredTools.find((t) => t.name === 'panel.logs.query');
        expect(tool).toBeDefined();

        const result = await executeToolSafely(tool!.handler, {});
        validateToolResponse(result);

        expect(mockDeps.logIngestor.query).toHaveBeenCalledWith({
          service: undefined,
          nodeId: undefined,
          category: undefined,
          level: undefined,
          search: undefined,
          limit: 50,
          includePayload: undefined,
          tags: undefined,
        });
        expect(result.structuredContent.totalEntries).toBe(1);
      });

      it('should filter logs by multiple criteria', async () => {
        const tool = mockServer.registeredTools.find((t) => t.name === 'panel.logs.query');
        expect(tool).toBeDefined();

        await executeToolSafely(tool!.handler, {
          service: 'test-service',
          nodeId: 'node-1',
          level: 'error',
          category: 'security',
          search: 'failed login',
          limit: 100,
          includePayload: true,
          tags: ['auth', 'security'],
        });

        expect(mockDeps.logIngestor.query).toHaveBeenCalledWith({
          service: 'test-service',
          nodeId: 'node-1',
          level: 'error',
          category: 'security',
          search: 'failed login',
          limit: 100,
          includePayload: true,
          tags: ['auth', 'security'],
        });
      });
    });
  });

  describe('Integration Scenarios', () => {
    beforeEach(() => {
      registerTools(mockServer as any, mockDeps);
    });

    it('should handle complete agent onboarding workflow', async () => {
      // 1. Register DNS record
      const upsertTool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.upsert');
      mockDeps.dnsService.ensureRecord.mockResolvedValue({
        hostname: 'new-agent.acdev.host',
        recordId: 'rec_onboarding',
        type: 'A' as const,
        changed: true,
      });

      const upsertResult = await executeToolSafely(upsertTool!.handler, {
        agentName: 'new-agent',
        macAddress: '00:11:22:33:44:55',
        ipAddress: '192.168.1.100',
        dnsLabel: 'new-agent',
      });
      validateToolResponse(upsertResult);

      // 2. Authorize MAC address change
      const authTool = mockServer.registeredTools.find((t) => t.name === 'mesh.registry.authorize-mac');
      mockDeps.heartbeatService.authorizePendingMac.mockResolvedValue({
        ...sampleMeshAgents[0],
        agentName: 'new-agent',
      });

      const authResult = await executeToolSafely(authTool!.handler, {
        agentName: 'new-agent',
        adminToken: 'admin-token-123',
      });
      validateToolResponse(authResult);

      // 3. Generate panel snapshot to verify registration
      const snapshotTool = mockServer.registeredTools.find((t) => t.name === 'panel.snapshot');

      const snapshotResult = await executeToolSafely(snapshotTool!.handler, {});
      validateToolResponse(snapshotResult);

      // Verify the workflow completed successfully
      expect(mockDeps.dnsService.ensureRecord).toHaveBeenCalled();
      expect(mockDeps.heartbeatService.authorizePendingMac).toHaveBeenCalled();
      expect(mockDeps.registry.listAgents).toHaveBeenCalled();
    });

    it('should handle agent health check workflow', async () => {
      // 1. List all agents
      const listTool = mockServer.registeredTools.find((t) => t.name === 'mesh.registry.list');

      const listResult = await executeToolSafely(listTool!.handler, {});
      validateToolResponse(listResult);

      // 2. Get specific agent details
      const getTool = mockServer.registeredTools.find((t) => t.name === 'mesh.registry.get');
      const agent = sampleMeshAgents[0];
      mockDeps.registry.getAgent.mockResolvedValue(agent);

      const getResult = await executeToolSafely(getTool!.handler, { agentName: 'test-agent' });
      validateToolResponse(getResult);

      // 3. Query logs for the agent
      const logsTool = mockServer.registeredTools.find((t) => t.name === 'panel.logs.query');

      const logsResult = await executeToolSafely(logsTool!.handler, {
        service: 'test-service',
        nodeId: agent.agentName,
      });
      validateToolResponse(logsResult);

      // Verify all checks completed
      expect(mockDeps.registry.listAgents).toHaveBeenCalled();
      expect(mockDeps.registry.getAgent).toHaveBeenCalledWith('test-agent');
      expect(mockDeps.logIngestor.query).toHaveBeenCalled();
    });

    it('should handle DNS maintenance workflow', async () => {
      // 1. List all DNS records
      const listTool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.list');

      const listResult = await executeToolSafely(listTool!.handler, {});
      validateToolResponse(listResult);

      // 2. Delete stale records
      const deleteTool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.delete');
      mockDeps.dnsService.listRecords.mockResolvedValue([
        { id: 'rec_stale', type: 'A' as const, name: 'stale.example.com', content: '192.168.1.1', ttl: 300, proxied: false },
      ]);

      const deleteResult = await executeToolSafely(deleteTool!.handler, {
        name: 'stale.example.com',
      });
      validateToolResponse(deleteResult);

      // Verify cleanup completed
      expect(mockDeps.dnsService.listRecords).toHaveBeenCalled();
      expect(mockDeps.dnsService.deleteRecord).toHaveBeenCalled();
    });
  });

  describe('Error Handling', () => {
    beforeEach(() => {
      registerTools(mockServer as any, mockDeps);
    });

    it('should generate unique error IDs for tracking', async () => {
      const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.list');
      mockDeps.dnsService.listRecords.mockRejectedValue(new Error('Test error'));

      const result1 = await executeToolSafely(tool!.handler, {}, true);
      const result2 = await executeToolSafely(tool!.handler, {}, true);

      expect(result1.structuredContent.errorId).not.toBe(result2.structuredContent.errorId);
      expect(result1.structuredContent.errorId).toMatch(/^err_\d+_[a-z0-9]+$/);
      expect(result2.structuredContent.errorId).toMatch(/^err_\d+_[a-z0-9]+$/);
    });

    it('should include all required error fields', async () => {
      const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.list');
      mockDeps.dnsService.listRecords.mockRejectedValue(new Error('API failure'));

      const result = await executeToolSafely(tool!.handler, {}, true);

      expect(result.structuredContent).toHaveProperty('error', 'API failure');
      expect(result.structuredContent).toHaveProperty('errorId');
      expect(result.structuredContent).toHaveProperty('tool', 'cloudflare.dns.list');
      expect(result.structuredContent).toHaveProperty('timestamp');
      expect(typeof result.structuredContent.timestamp).toBe('string');
    });

    it('should handle non-Error objects gracefully', async () => {
      const tool = mockServer.registeredTools.find((t) => t.name === 'cloudflare.dns.list');
      mockDeps.dnsService.listRecords.mockRejectedValue('String error');

      const result = await executeToolSafely(tool!.handler, {}, true);

      expect(result.structuredContent.error).toBe('String error');
    });
  });
});
