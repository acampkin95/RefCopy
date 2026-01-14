import { registerTools } from '../../src/tools/registerTools.js';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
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
} from '../utils/testHelpers.js';
import type { MockMcpServer, MockToolDependencies } from '../utils/testHelpers.js';

describe('MCP Tools Registration', () => {
  let mockServer: MockMcpServer;
  let mockDeps: MockToolDependencies;

  beforeAll(() => {
    setupTestEnvironment();
  });

  afterAll(() => {
    teardownTestEnvironment();
  });

  beforeEach(() => {
    mockServer = createMockMcpServer();
    mockDeps = createMockDependencies();
  });

  describe('Tool Registration', () => {
    it('registers all expected tools', () => {
      registerTools(mockServer as unknown as McpServer, mockDeps);

      expect(mockServer.registerTool).toHaveBeenCalledTimes(8);

      const toolNames = mockServer.registeredTools.map(t => t.name);
      expect(toolNames).toEqual([
        'cloudflare.dns.list',
        'cloudflare.dns.upsert',
        'cloudflare.dns.delete',
        'mesh.registry.list',
        'mesh.registry.get',
        'mesh.registry.authorize-mac',
        'panel.snapshot',
        'panel.logs.query',
      ]);
    });

    it('registers tools with proper descriptions', () => {
      registerTools(mockServer as unknown as McpServer, mockDeps);

      const dnsListTool = mockServer.registeredTools.find(t => t.name === 'cloudflare.dns.list');
      expect(dnsListTool?.description).toBe('List DNS records managed by the Cloudflare MCP zone');

      const upsertTool = mockServer.registeredTools.find(t => t.name === 'cloudflare.dns.upsert');
      expect(upsertTool?.description).toBe('Create or update an A/AAAA record for an MCP agent');
    });

    it('registers tools with valid input schemas', () => {
      registerTools(mockServer as unknown as McpServer, mockDeps);

      mockServer.registeredTools.forEach(tool => {
        expect(tool.inputSchema).toBeDefined();
        expect(typeof tool.handler).toBe('function');
      });
    });
  });

  describe('DNS Tools', () => {
    beforeEach(() => {
      registerTools(mockServer as unknown as McpServer, mockDeps);
    });

    describe('cloudflare.dns.list', () => {
      const getListHandler = () =>
        mockServer.registeredTools.find(t => t.name === 'cloudflare.dns.list')!.handler;

      it('lists all DNS records when no filters provided', async () => {
        mockDeps.dnsService.listRecords.mockResolvedValue(sampleDnsRecords);

        const result = await executeToolSafely(getListHandler(), {});

        expect(mockDeps.dnsService.listRecords).toHaveBeenCalledWith({
          name: undefined,
          type: undefined,
        });
        expect(result.structuredContent.records).toEqual(sampleDnsRecords);
      });

      it('filters records by name when provided', async () => {
        const filteredRecords = [sampleDnsRecords[0]];
        mockDeps.dnsService.listRecords.mockResolvedValue(filteredRecords);

        const result = await executeToolSafely(getListHandler(), {
          name: 'test-agent.acdev.host'
        });

        expect(mockDeps.dnsService.listRecords).toHaveBeenCalledWith({
          name: 'test-agent.acdev.host',
          type: undefined,
        });
        expect(result.structuredContent.records).toEqual(filteredRecords);
      });

      it('filters records by type when provided', async () => {
        const filteredRecords = [sampleDnsRecords[1]];
        mockDeps.dnsService.listRecords.mockResolvedValue(filteredRecords);

        const result = await executeToolSafely(getListHandler(), {
          type: 'AAAA'
        });

        expect(mockDeps.dnsService.listRecords).toHaveBeenCalledWith({
          name: undefined,
          type: 'AAAA',
        });
        expect(result.structuredContent.records).toEqual(filteredRecords);
      });

      it('handles DNS service errors gracefully', async () => {
        mockDeps.dnsService.listRecords.mockRejectedValue(new Error('Cloudflare API error'));

        const result = await executeToolSafely(getListHandler(), {}, true);

        validateErrorResponse(result);
        expect(result.structuredContent.error).toContain('Cloudflare API error');
      });
    });

    describe('cloudflare.dns.upsert', () => {
      const getUpsertHandler = () =>
        mockServer.registeredTools.find(t => t.name === 'cloudflare.dns.upsert')!.handler;

      it('creates DNS record for new agent', async () => {
        const dnsResult = {
          hostname: 'new-agent.acdev.host',
          recordId: 'new-record-123',
          type: 'A' as const,
          changed: true
        };
        mockDeps.dnsService.ensureRecord.mockResolvedValue(dnsResult);
        mockDeps.registry.markDnsUpdate.mockResolvedValue();

        const args = {
          agentName: 'new-agent',
          macAddress: 'cc:dd:ee:ff:00:11',
          ipAddress: '192.168.1.200',
          dnsLabel: 'new-agent',
          ttl: 600,
        };

        const result = await executeToolSafely(getUpsertHandler(), args);

        expect(mockDeps.dnsService.ensureRecord).toHaveBeenCalledWith({
          agentName: 'new-agent',
          dnsLabel: 'new-agent',
          macAddress: 'cc:dd:ee:ff:00:11',
          ipAddress: '192.168.1.200',
          ttl: 600,
          metadata: undefined,
        });

        expect(mockDeps.registry.markDnsUpdate).toHaveBeenCalledWith('new-agent');
        expect(result.structuredContent.dnsResult).toEqual(dnsResult);
      });

      it('uses agentName as dnsLabel when not provided', async () => {
        const dnsResult = {
          hostname: 'auto-label-agent.acdev.host',
          recordId: 'new-record-123',
          type: 'A' as const,
          changed: true
        };
        mockDeps.dnsService.ensureRecord.mockResolvedValue(dnsResult);
        mockDeps.registry.markDnsUpdate.mockResolvedValue();

        const args = {
          agentName: 'auto-label-agent',
          macAddress: 'cc:dd:ee:ff:00:22',
          ipAddress: '192.168.1.201',
        };

        await executeToolSafely(getUpsertHandler(), args);

        expect(mockDeps.dnsService.ensureRecord).toHaveBeenCalledWith({
          agentName: 'auto-label-agent',
          dnsLabel: 'auto-label-agent',
          macAddress: 'cc:dd:ee:ff:00:22',
          ipAddress: '192.168.1.201',
          ttl: undefined,
          metadata: undefined,
        });
      });

      it('validates input parameters', async () => {
        const invalidArgs = {
          agentName: 'ab', // Too short
          macAddress: 'invalid',
          ipAddress: 'not-an-ip',
        };

        const result = await executeToolSafely(getUpsertHandler(), invalidArgs, true);
        validateErrorResponse(result);
      });
    });

    describe('cloudflare.dns.delete', () => {
      const getDeleteHandler = () =>
        mockServer.registeredTools.find(t => t.name === 'cloudflare.dns.delete')!.handler;

      it('deletes record by ID', async () => {
        mockDeps.dnsService.deleteRecord.mockResolvedValue();

        const result = await executeToolSafely(getDeleteHandler(), {
          recordId: 'rec_123456'
        });

        expect(mockDeps.dnsService.deleteRecord).toHaveBeenCalledWith('rec_123456');
        expect(result.content[0].text).toContain('Deleted record rec_123456');
      });

      it('deletes records by name', async () => {
        mockDeps.dnsService.listRecords.mockResolvedValue(sampleDnsRecords.slice(0, 1));
        mockDeps.dnsService.deleteRecord.mockResolvedValue();

        const result = await executeToolSafely(getDeleteHandler(), {
          name: 'test-agent.acdev.host'
        });

        expect(mockDeps.dnsService.listRecords).toHaveBeenCalledWith({
          name: 'test-agent.acdev.host'
        });
        expect(mockDeps.dnsService.deleteRecord).toHaveBeenCalledWith('rec_1234567890abcdef');
        expect(result.content[0].text).toContain('Deleted 1 record(s)');
      });

      it('handles no records found for name', async () => {
        mockDeps.dnsService.listRecords.mockResolvedValue([]);

        const result = await executeToolSafely(getDeleteHandler(), {
          name: 'nonexistent.acdev.host'
        });

        expect(result.content[0].text).toContain('No records found');
      });

      it('requires either recordId or name', async () => {
        const result = await executeToolSafely(getDeleteHandler(), {}, true);
        validateErrorResponse(result);
      });
    });
  });

  describe('Mesh Registry Tools', () => {
    beforeEach(() => {
      registerTools(mockServer as unknown as McpServer, mockDeps);
    });

    describe('mesh.registry.list', () => {
      const getListHandler = () =>
        mockServer.registeredTools.find(t => t.name === 'mesh.registry.list')!.handler;

      it('lists all registered agents', async () => {
        mockDeps.registry.listAgents.mockResolvedValue(sampleMeshAgents);

        const result = await executeToolSafely(getListHandler(), {});

        expect(mockDeps.registry.listAgents).toHaveBeenCalled();
        expect(result.structuredContent.agents).toEqual(sampleMeshAgents);
      });

      it('handles empty agent list', async () => {
        mockDeps.registry.listAgents.mockResolvedValue([]);

        const result = await executeToolSafely(getListHandler(), {});

        expect(result.structuredContent.agents).toEqual([]);
        expect(result.content[0].text).toContain('Mesh Agents');
        expect(result.content[0].text).toContain('[]');
      });
    });

    describe('mesh.registry.get', () => {
      const getAgentHandler = () =>
        mockServer.registeredTools.find(t => t.name === 'mesh.registry.get')!.handler;

      it('retrieves specific agent by name', async () => {
        mockDeps.registry.getAgent.mockResolvedValue(sampleMeshAgents[0]);

        const result = await executeToolSafely(getAgentHandler(), {
          agentName: 'test-agent'
        });

        expect(mockDeps.registry.getAgent).toHaveBeenCalledWith('test-agent');
        expect(result.structuredContent.agent).toEqual(sampleMeshAgents[0]);
      });

      it('handles agent not found', async () => {
        mockDeps.registry.getAgent.mockResolvedValue(undefined);

        const result = await executeToolSafely(getAgentHandler(), {
          agentName: 'nonexistent-agent'
        });

        expect(result.content[0].text).toContain('Agent nonexistent-agent not found');
        expect(result.isError).toBe(true);
      });
    });

    describe('mesh.registry.authorize-mac', () => {
      const getAuthorizeHandler = () =>
        mockServer.registeredTools.find(t => t.name === 'mesh.registry.authorize-mac')!.handler;

      it('authorizes pending MAC address change', async () => {
        const authorizedRecord = { ...sampleMeshAgents[0], authorizationStatus: 'approved' as const };
        mockDeps.heartbeatService.authorizePendingMac.mockResolvedValue(authorizedRecord);

        const result = await executeToolSafely(getAuthorizeHandler(), {
          agentName: 'test-agent',
          adminToken: 'admin-token-123'
        });

        expect(mockDeps.heartbeatService.authorizePendingMac).toHaveBeenCalledWith(
          'test-agent',
          'admin-token-123'
        );
        expect(result.structuredContent.record).toEqual(authorizedRecord);
      });
    });
  });

  describe('Panel Tools', () => {
    beforeEach(() => {
      registerTools(mockServer as unknown as McpServer, mockDeps);
    });

    describe('panel.snapshot', () => {
      const getSnapshotHandler = () =>
        mockServer.registeredTools.find(t => t.name === 'panel.snapshot')!.handler;

      it('generates admin panel snapshot', async () => {
        mockDeps.registry.listAgents.mockResolvedValue(sampleMeshAgents);

        const result = await executeToolSafely(getSnapshotHandler(), {
          includeTimeline: true,
          maxEntries: 100
        });

        expect(mockDeps.registry.listAgents).toHaveBeenCalled();
        expect(mockDeps.updatePanelMetrics).toHaveBeenCalledWith(sampleMeshAgents);
        expect(result.structuredContent.overview).toBeDefined();
      });

      it('uses default parameters when not provided', async () => {
        mockDeps.registry.listAgents.mockResolvedValue([]);

        const result = await executeToolSafely(getSnapshotHandler(), {});

        expect(result).toBeDefined();
        validateToolResponse(result);
      });
    });

    describe('panel.logs.query', () => {
      const getLogsHandler = () =>
        mockServer.registeredTools.find(t => t.name === 'panel.logs.query')!.handler;

      it('queries log entries with filters', async () => {
        const mockLogResults = {
          entries: [
            {
              id: 1,
              service: 'test-service',
              nodeId: 'test-node',
              level: 'info' as const,
              category: 'system' as const,
              message: 'Test log',
              firstSeen: new Date().toISOString(),
              lastSeen: new Date().toISOString(),
              repeatCount: 0,
              tags: [],
              investigationStatus: 'pending' as const,
              payloadSize: { compressed: 0, raw: 100 },
            },
          ],
        };
        mockDeps.logIngestor.query.mockReturnValue(mockLogResults);

        const result = await executeToolSafely(getLogsHandler(), {
          service: 'test-service',
          level: 'info',
          limit: 10
        });

        expect(mockDeps.logIngestor.query).toHaveBeenCalledWith({
          service: 'test-service',
          nodeId: undefined,
          category: undefined,
          level: 'info',
          search: undefined,
          limit: 10,
          includePayload: undefined,
          tags: undefined,
        });
        expect(result.structuredContent.entries).toEqual(mockLogResults.entries);
      });

      it('uses default limit when not provided', async () => {
        mockDeps.logIngestor.query.mockReturnValue({ entries: [] });

        await executeToolSafely(getLogsHandler(), {});

        expect(mockDeps.logIngestor.query).toHaveBeenCalledWith(
          expect.objectContaining({ limit: 50 })
        );
      });
    });
  });
});