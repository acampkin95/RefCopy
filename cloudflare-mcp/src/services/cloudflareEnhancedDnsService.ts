import { logger } from '../utils/logger.js';

// Support all DNS record types like the Python script
export type DnsRecordType =
  | 'A' | 'AAAA' | 'CNAME' | 'MX' | 'TXT' | 'NS' | 'SOA'
  | 'SRV' | 'PTR' | 'CAA' | 'HTTPS' | 'SVCB' | 'LOC' | 'SSHFP';

export interface CloudflareApiError {
  readonly code: number;
  readonly message: string;
}

export interface CloudflareResponse<T> {
  readonly success: boolean;
  readonly result: T;
  readonly errors: CloudflareApiError[];
  readonly messages: string[];
  readonly result_info?: {
    readonly page: number;
    readonly per_page: number;
    readonly count: number;
    readonly total_count: number;
    readonly total_pages: number;
  };
}

export interface Zone {
  readonly id: string;
  readonly name: string;
  readonly status: 'active' | 'pending' | 'initializing' | 'moved' | 'deleted';
  readonly development_mode: number;
  readonly name_servers: string[];
}

export interface EnhancedDnsRecord {
  readonly id: string;
  readonly zone_id: string;
  readonly zone_name: string;
  readonly name: string;
  readonly type: DnsRecordType;
  readonly content: string;
  readonly ttl: number;
  readonly proxied?: boolean;
  readonly locked?: boolean;
  readonly comment?: string;
  readonly created_on: string;
  readonly modified_on: string;
  readonly data?: Record<string, unknown>; // For complex record types like MX, SRV
}

export interface DnsListFilters {
  readonly name?: string;
  readonly type?: DnsRecordType;
  readonly content?: string;
  readonly proxied?: boolean;
  readonly page?: number;
  readonly perPage?: number;
}

export interface DnsUpsertOptions {
  readonly zone: string; // Zone name or ID
  readonly type: DnsRecordType;
  readonly name: string;
  readonly content: string;
  readonly ttl?: number | 'auto'; // Support Cloudflare auto TTL
  readonly proxied?: boolean;
  readonly comment?: string;
  readonly priority?: number; // For MX, SRV records
}

export interface DnsDeleteOptions {
  readonly zone: string; // Zone name or ID
  readonly recordId?: string;
  readonly name?: string;
  readonly type?: DnsRecordType;
  readonly force?: boolean; // Skip confirmation prompts
}

export interface CloudflareEnhancedDnsServiceOptions {
  readonly apiToken: string;
  readonly apiEmail?: string;
  readonly accountId?: string;
  readonly defaultTtl?: number;
  readonly defaultProxied?: boolean;
}

export class CloudflareEnhancedDnsService {
  private readonly options: CloudflareEnhancedDnsServiceOptions;
  private readonly isApiKey: boolean;
  private readonly baseUrl = 'https://api.cloudflare.com/client/v4';
  private zoneCache = new Map<string, Zone>();

  public constructor(options: CloudflareEnhancedDnsServiceOptions) {
    this.options = options;
    // API Keys are 37 chars, API Tokens are 40+ chars
    this.isApiKey = options.apiToken.length === 37;

    if (this.isApiKey && !options.apiEmail) {
      throw new Error('API Key requires apiEmail to be set');
    }
  }

  private getAuthHeaders(): Record<string, string> {
    const baseHeaders = {
      'Content-Type': 'application/json',
      'User-Agent': 'cloudflare-mcp/1.0.0',
    };

    if (this.isApiKey) {
      return {
        ...baseHeaders,
        'X-Auth-Email': this.options.apiEmail!,
        'X-Auth-Key': this.options.apiToken,
      };
    } else {
      return {
        ...baseHeaders,
        Authorization: `Bearer ${this.options.apiToken}`,
      };
    }
  }

  private async makeRequest<T>(
    path: string,
    method: 'GET' | 'POST' | 'PUT' | 'DELETE' = 'GET',
    body?: Record<string, unknown>,
    params?: Record<string, string>
  ): Promise<CloudflareResponse<T>> {
    const url = new URL(`${this.baseUrl}${path}`);

    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined) {
          url.searchParams.set(key, value);
        }
      });
    }

    const requestOptions: RequestInit = {
      method,
      headers: this.getAuthHeaders(),
    };

    if (body && method !== 'GET') {
      requestOptions.body = JSON.stringify(body);
    }

    try {
      const response = await fetch(url.toString(), requestOptions);

      if (!response.ok) {
        const errorText = await response.text();
        logger.error('Cloudflare API request failed', {
          status: response.status,
          statusText: response.statusText,
          error: errorText,
          path,
          method
        });
        throw new Error(`HTTP ${response.status}: ${errorText}`);
      }

      const data = await response.json() as CloudflareResponse<T>;

      if (!data.success) {
        const errorMessage = data.errors.map(e => `[${e.code}] ${e.message}`).join('; ');
        logger.error('Cloudflare API returned errors', {
          errors: data.errors,
          path,
          method
        });
        throw new Error(`Cloudflare API Error: ${errorMessage}`);
      }

      return data;
    } catch (error) {
      if (error instanceof Error) {
        logger.error('Request to Cloudflare API failed', {
          message: error.message,
          path,
          method
        });
        throw error;
      }
      throw new Error(`Unknown error during API request to ${path}`);
    }
  }

  /**
   * Get zone ID by name (with caching)
   */
  public async getZoneId(zoneName: string): Promise<string> {
    // Check if it's already a zone ID (32-character hex string)
    if (/^[a-f0-9]{32}$/i.test(zoneName)) {
      return zoneName;
    }

    // Check cache first
    const cachedZone = Array.from(this.zoneCache.values()).find(z => z.name === zoneName);
    if (cachedZone) {
      return cachedZone.id;
    }

    logger.debug('Looking up zone ID for zone name', { zoneName });

    const response = await this.makeRequest<Zone[]>('/zones', 'GET', undefined, {
      name: zoneName,
      status: 'active',
    });

    const zones = response.result.filter(z => z.name === zoneName && z.status === 'active');

    if (zones.length === 0) {
      throw new Error(`No active zone found for name: ${zoneName}`);
    }

    if (zones.length > 1) {
      logger.warn('Multiple zones found for name', { zoneName, count: zones.length });
    }

    const zone = zones[0];
    this.zoneCache.set(zone.id, zone);

    logger.debug('Found zone ID', { zoneName, zoneId: zone.id });
    return zone.id;
  }

  /**
   * List all zones accessible to this API token
   */
  public async listZones(): Promise<Zone[]> {
    logger.debug('Listing all accessible zones');

    const response = await this.makeRequest<Zone[]>('/zones', 'GET', undefined, {
      status: 'active',
      per_page: '50',
    });

    // Cache the zones
    response.result.forEach(zone => {
      this.zoneCache.set(zone.id, zone);
    });

    logger.debug('Found zones', { count: response.result.length });
    return response.result;
  }

  /**
   * List DNS records with flexible filtering (equivalent to Python list command)
   */
  public async listDnsRecords(
    zone: string,
    filters: DnsListFilters = {}
  ): Promise<{ records: EnhancedDnsRecord[]; totalCount: number; hasMore: boolean }> {
    const zoneId = await this.getZoneId(zone);

    logger.debug('Listing DNS records', {
      zone,
      zoneId,
      filters
    });

    const params: Record<string, string> = {
      per_page: String(filters.perPage || 100),
      page: String(filters.page || 1),
    };

    if (filters.name) params.name = filters.name;
    if (filters.type) params.type = filters.type;
    if (filters.content) params.content = filters.content;
    if (filters.proxied !== undefined) params.proxied = String(filters.proxied);

    const response = await this.makeRequest<EnhancedDnsRecord[]>(
      `/zones/${zoneId}/dns_records`,
      'GET',
      undefined,
      params
    );

    const records = response.result;
    const resultInfo = response.result_info;
    const totalCount = resultInfo?.total_count || records.length;
    const hasMore = resultInfo ? resultInfo.page < resultInfo.total_pages : false;

    logger.debug('Retrieved DNS records', {
      count: records.length,
      totalCount,
      hasMore
    });

    return { records, totalCount, hasMore };
  }

  /**
   * Create or update a DNS record (equivalent to Python upsert command)
   */
  public async upsertDnsRecord(options: DnsUpsertOptions): Promise<{
    record: EnhancedDnsRecord;
    action: 'created' | 'updated' | 'unchanged';
  }> {
    const zoneId = await this.getZoneId(options.zone);

    logger.info('Upserting DNS record', {
      zone: options.zone,
      type: options.type,
      name: options.name,
      content: options.content
    });

    // Check for existing records
    const existing = await this.listDnsRecords(options.zone, {
      name: options.name,
      type: options.type,
    });

    const ttl = options.ttl === 'auto' ? 1 : (options.ttl || this.options.defaultTtl || 300);
    const proxied = options.proxied ?? this.options.defaultProxied ?? false;

    const payload: Record<string, unknown> = {
      type: options.type,
      name: options.name,
      content: options.content,
      ttl,
    };

    // Only set proxied for proxiable record types
    const proxiableTypes: DnsRecordType[] = ['A', 'AAAA', 'CNAME'];
    if (proxiableTypes.includes(options.type)) {
      payload.proxied = proxied;
    }

    if (options.comment) {
      payload.comment = options.comment;
    }

    if (options.priority && ['MX', 'SRV'].includes(options.type)) {
      payload.priority = options.priority;
    }

    if (existing.records.length === 0) {
      // Create new record
      logger.info('Creating new DNS record', {
        name: options.name,
        type: options.type
      });

      const response = await this.makeRequest<EnhancedDnsRecord>(
        `/zones/${zoneId}/dns_records`,
        'POST',
        payload
      );

      return {
        record: response.result,
        action: 'created'
      };
    }

    const existingRecord = existing.records[0];

    // Check if update is needed
    const needsUpdate =
      existingRecord.content !== options.content ||
      existingRecord.ttl !== ttl ||
      (proxiableTypes.includes(options.type) && existingRecord.proxied !== proxied);

    if (!needsUpdate) {
      logger.info('DNS record is up to date', {
        name: options.name,
        type: options.type
      });
      return {
        record: existingRecord,
        action: 'unchanged'
      };
    }

    // Update existing record
    logger.info('Updating DNS record', {
      name: options.name,
      type: options.type,
      recordId: existingRecord.id
    });

    const response = await this.makeRequest<EnhancedDnsRecord>(
      `/zones/${zoneId}/dns_records/${existingRecord.id}`,
      'PUT',
      payload
    );

    return {
      record: response.result,
      action: 'updated'
    };
  }

  /**
   * Delete DNS record(s) (equivalent to Python delete command)
   */
  public async deleteDnsRecord(options: DnsDeleteOptions): Promise<{
    deletedRecords: EnhancedDnsRecord[];
    deletedCount: number;
  }> {
    const zoneId = await this.getZoneId(options.zone);

    logger.info('Deleting DNS record(s)', {
      zone: options.zone,
      recordId: options.recordId,
      name: options.name,
      type: options.type,
      force: options.force
    });

    let recordsToDelete: EnhancedDnsRecord[] = [];

    if (options.recordId) {
      // Delete by specific record ID
      const response = await this.makeRequest<EnhancedDnsRecord>(
        `/zones/${zoneId}/dns_records/${options.recordId}`,
        'GET'
      );
      recordsToDelete = [response.result];
    } else if (options.name) {
      // Delete by name and optionally type
      const existing = await this.listDnsRecords(options.zone, {
        name: options.name,
        type: options.type,
      });
      recordsToDelete = existing.records;
    } else {
      throw new Error('Either recordId or name must be specified for deletion');
    }

    if (recordsToDelete.length === 0) {
      logger.info('No DNS records found to delete', {
        name: options.name,
        type: options.type
      });
      return { deletedRecords: [], deletedCount: 0 };
    }

    // Safety check: if not forced, require explicit confirmation for multiple records
    if (!options.force && recordsToDelete.length > 1) {
      const warning = `Found ${recordsToDelete.length} records to delete. Use force: true to proceed.`;
      logger.warn(warning, {
        records: recordsToDelete.map(r => ({ id: r.id, name: r.name, type: r.type, content: r.content }))
      });
      throw new Error(warning);
    }

    const deletedRecords: EnhancedDnsRecord[] = [];

    // Delete each record
    for (const record of recordsToDelete) {
      logger.info('Deleting DNS record', {
        id: record.id,
        name: record.name,
        type: record.type,
        content: record.content
      });

      await this.makeRequest(
        `/zones/${zoneId}/dns_records/${record.id}`,
        'DELETE'
      );

      deletedRecords.push(record);
    }

    logger.info('Successfully deleted DNS records', {
      count: deletedRecords.length
    });

    return {
      deletedRecords,
      deletedCount: deletedRecords.length
    };
  }

  /**
   * Format records for table display (like Python script)
   */
  public formatRecordsAsTable(records: EnhancedDnsRecord[]): string {
    if (records.length === 0) {
      return 'No records found.';
    }

    const headers = ['ID', 'Type', 'Name', 'Content', 'TTL', 'Proxied'];
    const rows: string[][] = [];

    // Add header row
    rows.push(headers);

    // Add data rows
    for (const record of records) {
      rows.push([
        record.id.substring(0, 8), // Short ID like Python script
        record.type,
        record.name,
        record.content,
        record.ttl === 1 ? 'auto' : String(record.ttl),
        record.proxied ? 'true' : (record.proxied === false ? 'false' : '-')
      ]);
    }

    // Calculate column widths
    const columnWidths = headers.map((_, colIndex) =>
      Math.max(...rows.map(row => row[colIndex]?.length || 0))
    );

    // Format table
    const formatRow = (row: string[]) =>
      row.map((cell, i) => cell.padEnd(columnWidths[i])).join('  ');

    const output: string[] = [];
    output.push(formatRow(rows[0])); // Header
    output.push(columnWidths.map(width => '-'.repeat(width)).join('  ')); // Separator
    output.push(...rows.slice(1).map(formatRow)); // Data rows

    return output.join('\n');
  }

  /**
   * Backward compatibility: maintain the original agent-focused methods
   */
  public async ensureRecord(request: {
    readonly agentName: string;
    readonly macAddress: string;
    readonly dnsLabel?: string;
    readonly ipAddress: string;
    readonly metadata?: Record<string, unknown>;
    readonly ttl?: number;
    readonly comment?: string;
  }): Promise<{
    readonly hostname: string;
    readonly recordId: string;
    readonly type: 'A' | 'AAAA';
    readonly changed: boolean;
  }> {
    // This assumes we're working with the first available zone or a default zone
    const zones = await this.listZones();
    if (zones.length === 0) {
      throw new Error('No accessible zones found for agent record management');
    }

    const zone = zones[0]; // Use first available zone
    const hostname = `${request.dnsLabel || request.agentName}.${zone.name}`;
    const recordType: 'A' | 'AAAA' = request.ipAddress.includes(':') ? 'AAAA' : 'A';

    const result = await this.upsertDnsRecord({
      zone: zone.name,
      type: recordType,
      name: hostname,
      content: request.ipAddress,
      ttl: request.ttl,
      comment: request.comment,
    });

    return {
      hostname,
      recordId: result.record.id,
      type: recordType,
      changed: result.action !== 'unchanged',
    };
  }
}