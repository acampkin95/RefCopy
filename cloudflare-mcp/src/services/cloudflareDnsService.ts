import { logger } from '../utils/logger.js';

export interface CloudflareDnsServiceOptions {
  readonly apiToken: string;
  readonly apiEmail?: string;
  readonly accountId: string;
  readonly zoneId: string;
  readonly baseHostname: string;
  readonly defaultTtl: number;
  readonly proxied: boolean;
}

export interface DnsUpsertRequest {
  readonly macAddress: string;
  readonly agentName: string;
  readonly dnsLabel?: string;
  readonly ipAddress: string;
  readonly metadata?: Record<string, unknown>;
  readonly ttl?: number;
  readonly comment?: string;
}

export interface DnsUpdateResult {
  readonly hostname: string;
  readonly recordId: string;
  readonly type: 'A' | 'AAAA';
  readonly changed: boolean;
}

export interface DnsRecord {
  readonly id: string;
  readonly name: string;
  readonly type: 'A' | 'AAAA' | 'CNAME' | 'TXT';
  readonly content: string;
  readonly ttl: number;
  readonly proxied?: boolean;
}

export interface DnsListOptions {
  readonly name?: string;
  readonly type?: string;
}

export class CloudflareDnsService {
  private readonly options: CloudflareDnsServiceOptions;
  private readonly isApiKey: boolean;

  public constructor(options: CloudflareDnsServiceOptions) {
    this.options = options;
    // API Keys are 37 chars, API Tokens are 40+ chars
    this.isApiKey = options.apiToken.length === 37;
  }

  private getAuthHeaders(): Record<string, string> {
    if (this.isApiKey) {
      if (!this.options.apiEmail) {
        throw new Error('API Key requires apiEmail to be set');
      }
      return {
        'X-Auth-Email': this.options.apiEmail,
        'X-Auth-Key': this.options.apiToken,
      };
    } else {
      return {
        Authorization: `Bearer ${this.options.apiToken}`,
      };
    }
  }

  public async listRecords(options?: DnsListOptions): Promise<DnsRecord[]> {
    logger.debug('Listing DNS records', { options });

    const url = new URL(
      `https://api.cloudflare.com/client/v4/zones/${this.options.zoneId}/dns_records`
    );

    if (options?.name) {
      url.searchParams.set('name', options.name);
    }
    if (options?.type) {
      url.searchParams.set('type', options.type);
    }

    const response = await fetch(url.toString(), {
      method: 'GET',
      headers: {
        ...this.getAuthHeaders(),
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      const error = await response.text();
      logger.error('Failed to list DNS records', { error, status: response.status });
      throw new Error(`Failed to list DNS records: ${error}`);
    }

    const data = (await response.json()) as {
      result: DnsRecord[];
      success: boolean;
    };

    if (!data.success) {
      logger.error('Cloudflare API returned error', { data });
      throw new Error('Failed to list DNS records');
    }

    return data.result;
  }

  public async ensureRecord(request: DnsUpsertRequest): Promise<DnsUpdateResult> {
    logger.info('Ensuring DNS record', { agentName: request.agentName });

    const hostname = this.buildHostname(request);
    const ipVersion = request.ipAddress.includes(':') ? 'AAAA' as const : 'A' as const;
    const ttl = request.ttl ?? this.options.defaultTtl;

    const existingRecords = await this.listRecords({
      name: hostname,
      type: ipVersion,
    });

    const payload = {
      type: ipVersion,
      name: hostname,
      content: request.ipAddress,
      ttl,
      proxied: this.options.proxied,
      comment: request.comment,
    };

    if (existingRecords.length === 0) {
      logger.info('Creating new DNS record', { hostname });

      const response = await fetch(
        `https://api.cloudflare.com/client/v4/zones/${this.options.zoneId}/dns_records`,
        {
          method: 'POST',
          headers: {
            ...this.getAuthHeaders(),
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(payload),
        }
      );

      if (!response.ok) {
        const error = await response.text();
        logger.error('Failed to create DNS record', { error, status: response.status });
        throw new Error(`Failed to create DNS record: ${error}`);
      }

      const data = (await response.json()) as {
        result: { id: string };
        success: boolean;
      };

      if (!data.success) {
        logger.error('Cloudflare API returned error', { data });
        throw new Error('Failed to create DNS record');
      }

      return {
        hostname,
        recordId: data.result.id,
        type: ipVersion,
        changed: true,
      };
    }

    const existingRecord = existingRecords[0];

    if (
      existingRecord.content === request.ipAddress &&
      existingRecord.ttl === ttl &&
      existingRecord.proxied === this.options.proxied
    ) {
      logger.info('DNS record is up to date', { hostname });
      return {
        hostname,
        recordId: existingRecord.id,
        type: ipVersion,
        changed: false,
      };
    }

    logger.info('Updating DNS record', { hostname });

    const response = await fetch(
      `https://api.cloudflare.com/client/v4/zones/${this.options.zoneId}/dns_records/${existingRecord.id}`,
      {
        method: 'PUT',
        headers: {
          ...this.getAuthHeaders(),
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
      }
    );

    if (!response.ok) {
      const error = await response.text();
      logger.error('Failed to update DNS record', { error, status: response.status });
      throw new Error(`Failed to update DNS record: ${error}`);
    }

    const data = (await response.json()) as {
      result: { id: string };
      success: boolean;
    };

    if (!data.success) {
      logger.error('Cloudflare API returned error', { data });
      throw new Error('Failed to update DNS record');
    }

    return {
      hostname,
      recordId: data.result.id,
      type: ipVersion,
      changed: true,
    };
  }

  public async deleteRecord(recordId: string): Promise<void> {
    logger.info('Deleting DNS record', { recordId });

    const response = await fetch(
      `https://api.cloudflare.com/client/v4/zones/${this.options.zoneId}/dns_records/${recordId}`,
      {
        method: 'DELETE',
        headers: this.getAuthHeaders(),
      }
    );

    if (!response.ok) {
      const error = await response.text();
      logger.error('Failed to delete DNS record', { error, status: response.status });
      throw new Error(`Failed to delete DNS record: ${error}`);
    }

    const data = (await response.json()) as { success: boolean };

    if (!data.success) {
      logger.error('Cloudflare API returned error', { data });
      throw new Error('Failed to delete DNS record');
    }
  }

  private buildHostname(request: DnsUpsertRequest): string {
    const label = request.dnsLabel ?? request.agentName;
    return `${label}.${this.options.baseHostname}`;
  }

  public async resolveHostname(hostname: string): Promise<string | null> {
    try {
      const records = await this.listRecords({ name: hostname });
      if (records.length > 0) {
        return records[0].content;
      }
      return null;
    } catch (error) {
      logger.error('Failed to resolve hostname', { hostname, error });
      return null;
    }
  }

  public async markOffline(hostname: string | null): Promise<void> {
    if (!hostname) {
      return;
    }

    logger.info('Marking hostname as offline', { hostname });
  }
}
