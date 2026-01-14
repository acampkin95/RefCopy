import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { z } from 'zod';
import type {
  CloudflareEnhancedDnsService} from '../services/cloudflareEnhancedDnsService.js';
import {
  type DnsRecordType,
  type DnsListFilters,
  type DnsUpsertOptions,
  type DnsDeleteOptions,
  type EnhancedDnsRecord
} from '../services/cloudflareEnhancedDnsService.js';
import { logger } from '../utils/logger.js';

export interface EnhancedToolDependencies {
  readonly enhancedDnsService: CloudflareEnhancedDnsService;
}

// Supported DNS record types (from Python script)
const DNS_RECORD_TYPES: DnsRecordType[] = [
  'A', 'AAAA', 'CNAME', 'MX', 'TXT', 'NS', 'SOA',
  'SRV', 'PTR', 'CAA', 'HTTPS', 'SVCB', 'LOC', 'SSHFP'
];

const jsonBlock = (label: string, data: unknown): string => {
  const body = JSON.stringify(data, null, 2);
  return [`# ${label}`, '', '```json', body, '```'].join('\n');
};

const tableBlock = (label: string, content: string): string => {
  return [`# ${label}`, '', '```', content, '```'].join('\n');
};

// Schema shapes for enhanced DNS tools (following existing pattern)
const enhancedDnsListShape = {
  zone: z.string().min(1),
  type: z.enum(DNS_RECORD_TYPES as [DnsRecordType, ...DnsRecordType[]]).optional(),
  name: z.string().min(1).optional(),
  content: z.string().min(1).optional(),
  proxied: z.boolean().optional(),
  output: z.enum(['json', 'table']).default('table'),
  page: z.number().int().min(1).optional(),
  perPage: z.number().int().min(1).max(100).optional(),
};
const enhancedDnsListInput = z.object(enhancedDnsListShape);

const enhancedDnsUpsertShape = {
  zone: z.string().min(1),
  type: z.enum(DNS_RECORD_TYPES as [DnsRecordType, ...DnsRecordType[]]),
  name: z.string().min(1),
  content: z.string().min(1),
  ttl: z.union([z.number().int().min(1), z.literal('auto')]).optional(),
  proxied: z.boolean().optional(),
  comment: z.string().max(500).optional(),
  priority: z.number().int().min(0).max(65535).optional(),
};
const enhancedDnsUpsertInput = z.object(enhancedDnsUpsertShape);

const enhancedDnsDeleteShape = {
  zone: z.string().min(1),
  recordId: z.string().min(1).optional(),
  name: z.string().min(1).optional(),
  type: z.enum(DNS_RECORD_TYPES as [DnsRecordType, ...DnsRecordType[]]).optional(),
  force: z.boolean().default(false),
};
const enhancedDnsDeleteInput = z.object(enhancedDnsDeleteShape).superRefine((data, ctx) => {
  if (!data.recordId && !data.name) {
    ctx.addIssue({
      code: z.ZodIssueCode.custom,
      message: 'Either recordId or name must be provided',
      path: ['recordId'],
    });
  }
});

const zoneListShape = {
  output: z.enum(['json', 'table']).default('table'),
};
const zoneListInput = z.object(zoneListShape);

export function registerEnhancedTools(server: McpServer, deps: EnhancedToolDependencies): void {
  logger.info('Registering enhanced Cloudflare DNS management tools');

  // List zones
  server.registerTool(
    'cloudflare.zones.list',
    {
      description: 'List all accessible Cloudflare zones',
      inputSchema: zoneListShape,
    },
    async (args) => {
      const input = zoneListInput.parse(args ?? {});

      try {
        const zones = await deps.enhancedDnsService.listZones();

        if (input.output === 'json') {
          return {
            content: [{ type: 'text' as const, text: jsonBlock('Cloudflare Zones', zones) }],
            structuredContent: { zones, count: zones.length },
          };
        }

        // Table format
        const headers = ['Zone ID', 'Zone Name', 'Status', 'Name Servers'];
        const rows = zones.map(zone => [
          zone.id.substring(0, 8) + '...',
          zone.name,
          zone.status,
          zone.name_servers.slice(0, 2).join(', ') + (zone.name_servers.length > 2 ? '...' : '')
        ]);

        const columnWidths = [0, 1, 2, 3].map(col =>
          Math.max(headers[col].length, ...rows.map(row => row[col].length))
        );

        const formatRow = (cells: string[]) =>
          cells.map((cell, i) => cell.padEnd(columnWidths[i])).join('  ');

        const tableOutput = [
          formatRow(headers),
          columnWidths.map(w => '-'.repeat(w)).join('  '),
          ...rows.map(formatRow)
        ].join('\n');

        return {
          content: [{ type: 'text' as const, text: tableBlock('Cloudflare Zones', tableOutput) }],
          structuredContent: { zones, count: zones.length },
        };
      } catch (error) {
        logger.error('Failed to list zones', { error });
        return {
          content: [{
            type: 'text' as const,
            text: `Error listing zones: ${error instanceof Error ? error.message : String(error)}`
          }],
          isError: true,
        };
      }
    }
  );

  // Enhanced DNS list (equivalent to Python list command)
  server.registerTool(
    'cloudflare.dns.list-enhanced',
    {
      description: 'List DNS records with comprehensive filtering (equivalent to cf_dns.py list)',
      inputSchema: enhancedDnsListShape,
    },
    async (args) => {
      const input = enhancedDnsListInput.parse(args ?? {});

      try {
        const filters: DnsListFilters = {
          name: input.name,
          type: input.type,
          content: input.content,
          proxied: input.proxied,
          page: input.page,
          perPage: input.perPage,
        };

        const result = await deps.enhancedDnsService.listDnsRecords(input.zone, filters);

        if (input.output === 'json') {
          return {
            content: [{ type: 'text' as const, text: jsonBlock('DNS Records', result.records) }],
            structuredContent: {
              records: result.records,
              totalCount: result.totalCount,
              hasMore: result.hasMore,
              filters,
            },
          };
        }

        // Table format (like Python script)
        const tableOutput = deps.enhancedDnsService.formatRecordsAsTable(result.records);
        const summary = result.hasMore
          ? `\n\nShowing ${result.records.length} of ${result.totalCount} total records. Use page parameter for more.`
          : `\n\nTotal: ${result.records.length} records`;

        return {
          content: [{
            type: 'text' as const,
            text: tableBlock('DNS Records', tableOutput + summary)
          }],
          structuredContent: {
            records: result.records,
            totalCount: result.totalCount,
            hasMore: result.hasMore,
            filters,
          },
        };
      } catch (error) {
        logger.error('Failed to list DNS records', { error, zone: input.zone });
        return {
          content: [{
            type: 'text' as const,
            text: `Error listing DNS records: ${error instanceof Error ? error.message : String(error)}`
          }],
          isError: true,
        };
      }
    }
  );

  // Enhanced DNS upsert (equivalent to Python upsert command)
  server.registerTool(
    'cloudflare.dns.upsert-enhanced',
    {
      description: 'Create or update DNS record with full control (equivalent to cf_dns.py upsert)',
      inputSchema: enhancedDnsUpsertShape,
    },
    async (args) => {
      const input = enhancedDnsUpsertInput.parse(args ?? {});

      try {
        const options: DnsUpsertOptions = {
          zone: input.zone,
          type: input.type,
          name: input.name,
          content: input.content,
          ttl: input.ttl,
          proxied: input.proxied,
          comment: input.comment,
          priority: input.priority,
        };

        const result = await deps.enhancedDnsService.upsertDnsRecord(options);

        const actionMessage = {
          created: `Created new ${input.type} record for ${input.name}`,
          updated: `Updated ${input.type} record for ${input.name}`,
          unchanged: `${input.type} record for ${input.name} is already up to date`,
        }[result.action];

        return {
          content: [{
            type: 'text' as const,
            text: [
              actionMessage,
              jsonBlock('DNS Record Result', result.record)
            ].join('\n\n')
          }],
          structuredContent: {
            action: result.action,
            record: result.record,
          },
        };
      } catch (error) {
        logger.error('Failed to upsert DNS record', { error, input });
        return {
          content: [{
            type: 'text' as const,
            text: `Error upserting DNS record: ${error instanceof Error ? error.message : String(error)}`
          }],
          isError: true,
        };
      }
    }
  );

  // Enhanced DNS delete (equivalent to Python delete command)
  server.registerTool(
    'cloudflare.dns.delete-enhanced',
    {
      description: 'Delete DNS record(s) with safety controls (equivalent to cf_dns.py delete)',
      inputSchema: enhancedDnsDeleteShape,
    },
    async (args) => {
      const input = enhancedDnsDeleteInput.parse(args ?? {});

      try {
        const options: DnsDeleteOptions = {
          zone: input.zone,
          recordId: input.recordId,
          name: input.name,
          type: input.type,
          force: input.force,
        };

        const result = await deps.enhancedDnsService.deleteDnsRecord(options);

        if (result.deletedCount === 0) {
          return {
            content: [{
              type: 'text' as const,
              text: 'No DNS records found matching the criteria'
            }],
          };
        }

        const message = result.deletedCount === 1
          ? `Deleted 1 DNS record`
          : `Deleted ${result.deletedCount} DNS records`;

        return {
          content: [{
            type: 'text' as const,
            text: [
              message,
              jsonBlock('Deleted Records', result.deletedRecords)
            ].join('\n\n')
          }],
          structuredContent: {
            deletedCount: result.deletedCount,
            deletedRecords: result.deletedRecords,
          },
        };
      } catch (error) {
        logger.error('Failed to delete DNS record', { error, input });
        return {
          content: [{
            type: 'text' as const,
            text: `Error deleting DNS record: ${error instanceof Error ? error.message : String(error)}`
          }],
          isError: true,
        };
      }
    }
  );

  // DNS record type help
  server.registerTool(
    'cloudflare.dns.types',
    {
      description: 'List supported DNS record types and their descriptions',
      inputSchema: {},
    },
    async () => {
      const typeDescriptions = {
        'A': 'IPv4 address record',
        'AAAA': 'IPv6 address record',
        'CNAME': 'Canonical name (alias) record',
        'MX': 'Mail exchange record',
        'TXT': 'Text record (often used for verification)',
        'NS': 'Name server record',
        'SOA': 'Start of authority record',
        'SRV': 'Service location record',
        'PTR': 'Pointer record (reverse DNS)',
        'CAA': 'Certificate authority authorization',
        'HTTPS': 'HTTPS service binding',
        'SVCB': 'Service binding',
        'LOC': 'Location record',
        'SSHFP': 'SSH key fingerprint'
      };

      const typeList = DNS_RECORD_TYPES.map(type =>
        `${type.padEnd(8)} - ${typeDescriptions[type] || 'Specialized record type'}`
      ).join('\n');

      return {
        content: [{
          type: 'text' as const,
          text: [
            '# Supported DNS Record Types',
            '',
            typeList,
            '',
            '**Examples:**',
            '- A record: `{"zone": "acdev.host", "type": "A", "name": "api.acdev.host", "content": "203.0.113.10"}`',
            '- CNAME: `{"zone": "acdev.host", "type": "CNAME", "name": "www.acdev.host", "content": "acdev.host"}`',
            '- TXT: `{"zone": "acdev.host", "type": "TXT", "name": "acdev.host", "content": "v=spf1 include:_spf.google.com ~all"}`',
            '- MX: `{"zone": "acdev.host", "type": "MX", "name": "acdev.host", "content": "mail.acdev.host", "priority": 10}`'
          ].join('\n')
        }],
        structuredContent: {
          supportedTypes: DNS_RECORD_TYPES,
          descriptions: typeDescriptions,
        },
      };
    }
  );

  logger.info('Enhanced Cloudflare DNS tools registered successfully', {
    toolCount: 4,
    supportedRecordTypes: DNS_RECORD_TYPES.length
  });
}