import { CloudflareDnsService, type CloudflareDnsServiceOptions, type DnsUpsertRequest } from '../../src/services/cloudflareDnsService.js';
import { createMockFetch, mockCloudflareResponse } from '../utils/integrationHelpers.js';

describe('CloudflareDnsService Integration', () => {
  let service: CloudflareDnsService;
  let mockFetch: jest.MockedFunction<typeof fetch>;

  const testOptions: CloudflareDnsServiceOptions = {
    apiToken: 'test-token-123',
    accountId: 'test-account-123',
    zoneId: 'test-zone-123',
    baseHostname: 'test.example.com',
    defaultTtl: 300,
    proxied: false,
  };

  beforeEach(() => {
    mockFetch = createMockFetch();
    service = new CloudflareDnsService(testOptions);
  });

  describe('DNS Record Operations', () => {
    describe('listRecords', () => {
      it('should retrieve DNS records with filtering', async () => {
        const mockRecords = [
          {
            id: 'rec_123',
            name: 'test-agent.test.example.com',
            type: 'A',
            content: '192.168.1.100',
            ttl: 300,
            proxied: false,
          },
        ];

        mockFetch.mockResolvedValueOnce(
          mockCloudflareResponse({ result: mockRecords, success: true })
        );

        const result = await service.listRecords({ name: 'test-agent.test.example.com' });

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/zones/test-zone-123/dns_records'),
          expect.objectContaining({
            method: 'GET',
            headers: expect.objectContaining({
              'Authorization': 'Bearer test-token-123',
            }),
          })
        );

        expect(result).toEqual(mockRecords);
      });

      it('should handle empty record lists', async () => {
        mockFetch.mockResolvedValueOnce(
          mockCloudflareResponse({ result: [], success: true })
        );

        const result = await service.listRecords();
        expect(result).toEqual([]);
      });

      it('should handle API errors gracefully', async () => {
        mockFetch.mockResolvedValueOnce(
          mockCloudflareResponse({
            success: false,
            errors: [{ code: 1001, message: 'DNS zone not found' }]
          })
        );

        await expect(service.listRecords()).rejects.toThrow('DNS zone not found');
      });
    });

    describe('ensureRecord', () => {
      const mockUpsertRequest: DnsUpsertRequest = {
        agentName: 'test-agent',
        macAddress: '00:11:22:33:44:55',
        ipAddress: '192.168.1.100',
        dnsLabel: 'test-agent',
        ttl: 300,
      };

      it('should create new DNS record when none exists', async () => {
        // Mock empty list (no existing records)
        mockFetch
          .mockResolvedValueOnce(mockCloudflareResponse({ result: [], success: true }))
          // Mock successful creation
          .mockResolvedValueOnce(
            mockCloudflareResponse({
              result: {
                id: 'new_rec_123',
                name: 'test-agent.test.example.com',
                type: 'A',
                content: '192.168.1.100',
              },
              success: true,
            })
          );

        const result = await service.ensureRecord(mockUpsertRequest);

        expect(result.changed).toBe(true);
        expect(result.recordId).toBe('new_rec_123');
        expect(result.hostname).toBe('test-agent.test.example.com');

        // Should call POST to create record
        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/zones/test-zone-123/dns_records'),
          expect.objectContaining({
            method: 'POST',
            body: expect.stringContaining('192.168.1.100'),
          })
        );
      });

      it('should update existing DNS record when IP changes', async () => {
        const existingRecord = {
          id: 'existing_rec_123',
          name: 'test-agent.test.example.com',
          type: 'A',
          content: '192.168.1.99', // Different IP
          ttl: 300,
        };

        // Mock existing record found
        mockFetch
          .mockResolvedValueOnce(mockCloudflareResponse({ result: [existingRecord], success: true }))
          // Mock successful update
          .mockResolvedValueOnce(
            mockCloudflareResponse({
              result: { ...existingRecord, content: '192.168.1.100' },
              success: true,
            })
          );

        const result = await service.ensureRecord(mockUpsertRequest);

        expect(result.changed).toBe(true);
        expect(result.recordId).toBe('existing_rec_123');

        // Should call PUT to update record
        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/zones/test-zone-123/dns_records/existing_rec_123'),
          expect.objectContaining({
            method: 'PUT',
            body: expect.stringContaining('192.168.1.100'),
          })
        );
      });

      it('should skip update when record is already correct', async () => {
        const existingRecord = {
          id: 'existing_rec_123',
          name: 'test-agent.test.example.com',
          type: 'A',
          content: '192.168.1.100', // Same IP
          ttl: 300,
          proxied: false, // Must match testOptions.proxied
        };

        mockFetch.mockResolvedValueOnce(
          mockCloudflareResponse({ result: [existingRecord], success: true })
        );

        const result = await service.ensureRecord(mockUpsertRequest);

        expect(result.changed).toBe(false);
        expect(result.recordId).toBe('existing_rec_123');

        // Should only call GET, not POST/PUT
        expect(mockFetch).toHaveBeenCalledTimes(1);
      });
    });

    describe('deleteRecord', () => {
      it('should delete DNS record by ID', async () => {
        mockFetch.mockResolvedValueOnce(
          mockCloudflareResponse({ result: { id: 'rec_123' }, success: true })
        );

        await service.deleteRecord('rec_123');

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/zones/test-zone-123/dns_records/rec_123'),
          expect.objectContaining({
            method: 'DELETE',
            headers: expect.objectContaining({
              'Authorization': 'Bearer test-token-123',
            }),
          })
        );
      });

      it('should handle deletion of non-existent records', async () => {
        mockFetch.mockResolvedValueOnce(
          mockCloudflareResponse({
            success: false,
            errors: [{ code: 81044, message: 'Record not found' }]
          })
        );

        await expect(service.deleteRecord('nonexistent_rec')).rejects.toThrow('Record not found');
      });
    });
  });

  describe('IPv6 Support', () => {
    it('should handle AAAA records for IPv6 addresses', async () => {
      const ipv6Request: DnsUpsertRequest = {
        agentName: 'test-agent-v6',
        macAddress: '00:11:22:33:44:55',
        ipAddress: '2001:db8::1',
        dnsLabel: 'test-agent-v6',
      };

      // Mock empty list, then successful creation
      mockFetch
        .mockResolvedValueOnce(mockCloudflareResponse({ result: [], success: true }))
        .mockResolvedValueOnce(
          mockCloudflareResponse({
            result: {
              id: 'aaaa_rec_123',
              name: 'test-agent-v6.test.example.com',
              type: 'AAAA',
              content: '2001:db8::1',
            },
            success: true,
          })
        );

      const result = await service.ensureRecord(ipv6Request);

      expect(result.type).toBe('AAAA');
      expect(result.changed).toBe(true);

      // Verify AAAA record creation
      expect(mockFetch).toHaveBeenCalledWith(
        expect.any(String),
        expect.objectContaining({
          method: 'POST',
          body: expect.stringContaining('"type":"AAAA"'),
        })
      );
    });
  });

  describe('Error Handling', () => {
    it('should handle network errors', async () => {
      mockFetch.mockRejectedValueOnce(new Error('Network connection failed'));

      await expect(service.listRecords()).rejects.toThrow('Network connection failed');
    });

    it('should handle invalid JSON responses', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: jest.fn().mockRejectedValueOnce(new Error('Invalid JSON')),
      } as any);

      await expect(service.listRecords()).rejects.toThrow('Invalid JSON');
    });

    it('should validate IP address format', async () => {
      const invalidRequest: DnsUpsertRequest = {
        agentName: 'test-agent',
        macAddress: '00:11:22:33:44:55',
        ipAddress: 'not-an-ip-address',
        dnsLabel: 'test-agent',
      };

      await expect(service.ensureRecord(invalidRequest)).rejects.toThrow();
    });
  });

  describe('Rate Limiting', () => {
    it('should handle Cloudflare rate limiting responses', async () => {
      const rateLimitResponse = {
        ok: false,
        status: 429,
        statusText: 'Too Many Requests',
        headers: new Headers({ 'Retry-After': '60' }),
        json: jest.fn().mockResolvedValue({
          success: false,
          errors: [{ code: 10013, message: 'Rate limit exceeded' }],
        }),
        text: jest.fn().mockResolvedValue(JSON.stringify({
          success: false,
          errors: [{ code: 10013, message: 'Rate limit exceeded' }],
        })),
      } as any;

      mockFetch.mockResolvedValueOnce(rateLimitResponse);

      await expect(service.listRecords()).rejects.toThrow('Rate limit exceeded');
    });
  });
});