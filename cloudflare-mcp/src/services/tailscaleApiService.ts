import { logger } from '../utils/logger.js';

// Your Tailscale infrastructure from CLAUDE.md, now enhanced with API integration
export interface TailscaleDevice {
  readonly id: string;
  readonly nodeId: string;
  readonly name: string;
  readonly hostname: string;
  readonly machineKey: string;
  readonly nodeKey: string;
  readonly ips: string[];
  readonly ipv6: string[];
  readonly includes: string[];
  readonly excludes: string[];
  readonly online: boolean;
  readonly lastSeen: Date;
  readonly expires: Date;
  readonly keyExpiryDisabled: boolean;
  readonly blocksIncomingConnections: boolean;
  readonly enabledRoutes: string[];
  readonly advertisedRoutes: string[];
  readonly clientVersion: string;
  readonly created: Date;
  readonly updated: Date;
  readonly os: string;
  readonly user: string;
  readonly tailnetLockKey?: string;
  readonly isExitNode: boolean;
  readonly exitNodeOption: boolean;
  readonly tags: string[];
}

export interface TailscaleDnsRecord {
  readonly fqdn: string;
  readonly type: string;
  readonly value: string;
  readonly nameserver: string;
}

export interface TailscaleACLPolicy {
  readonly version: string;
  readonly hosts: Record<string, string>;
  readonly groups: Record<string, string[]>;
  readonly acls: Array<{
    action: string;
    src: string[];
    dst: string[];
    proto?: string;
  }>;
  readonly ssh?: Array<{
    action: string;
    src: string[];
    dst: string[];
    users: string[];
  }>;
  readonly nodeAttrs?: Array<{
    target: string[];
    attr: string[];
  }>;
}

export interface TailscaleApiConfig {
  readonly apiKey: string;
  readonly tailnet: string; // Your tailnet ID (extracted from domain)
  readonly baseUrl: string;
  readonly timeout: number;
}

export interface DeviceAuthStatus {
  readonly device: TailscaleDevice;
  readonly status: 'online' | 'offline' | 'expired' | 'needs-approval';
  readonly sshAccessible: boolean;
  readonly latency?: number;
  readonly lastConnectivityTest?: Date;
}

/**
 * Tailscale API Service for your mesh management
 * Integrates with your actual Tailscale infrastructure using your API key
 */
export class TailscaleApiService {
  private readonly config: TailscaleApiConfig;
  private deviceCache = new Map<string, TailscaleDevice>();
  private lastDeviceRefresh: Date | null = null;
  private readonly deviceCacheSeconds = 30; // Cache devices for 30 seconds

  constructor(config: Partial<TailscaleApiConfig> & { apiKey: string }) {
    this.config = {
      apiKey: config.apiKey,
      tailnet: config.tailnet || this.extractTailnetFromDomain('tail4da6b7.ts.net'),
      baseUrl: config.baseUrl || 'https://api.tailscale.com/api/v2',
      timeout: config.timeout || 30000
    };

    logger.info('Tailscale API service initialized', {
      tailnet: this.config.tailnet,
      baseUrl: this.config.baseUrl
    });
  }

  /**
   * Get all devices in your Tailscale mesh with real-time status
   */
  public async getDevices(refresh = false): Promise<TailscaleDevice[]> {
    if (!refresh && this.deviceCache.size > 0 && this.lastDeviceRefresh) {
      const cacheAge = Date.now() - this.lastDeviceRefresh.getTime();
      if (cacheAge < this.deviceCacheSeconds * 1000) {
        return Array.from(this.deviceCache.values());
      }
    }

    try {
      const response = await this.makeApiRequest(`/tailnet/${this.config.tailnet}/devices`);
      const devices = response.devices.map(this.transformDevice);

      // Update cache
      this.deviceCache.clear();
      devices.forEach((device: TailscaleDevice) => {
        this.deviceCache.set(device.id, device);
      });
      this.lastDeviceRefresh = new Date();

      logger.info('Devices refreshed from Tailscale API', {
        deviceCount: devices.length,
        onlineDevices: devices.filter((d: TailscaleDevice) => d.online).length
      });

      return devices;

    } catch (error) {
      logger.error('Failed to fetch devices from Tailscale API', {
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get specific device by hostname (e.g., 'acdev-vmi01')
   */
  public async getDevice(hostname: string): Promise<TailscaleDevice | null> {
    const devices = await this.getDevices();
    return devices.find(d => d.name === hostname || d.hostname.startsWith(hostname)) || null;
  }

  /**
   * Get devices matching your SSH infrastructure (acdev-* pattern)
   */
  public async getAcdevNodes(): Promise<TailscaleDevice[]> {
    const devices = await this.getDevices();
    return devices.filter(d =>
      d.name.startsWith('acdev-') ||
      d.hostname.includes('acdev-')
    ).sort((a, b) => a.name.localeCompare(b.name));
  }

  /**
   * Get comprehensive mesh status with SSH integration readiness
   */
  public async getMeshStatus(): Promise<{
    overview: {
      totalDevices: number;
      onlineDevices: number;
      offlineDevices: number;
      expiringDevices: number;
      sshReadyDevices: number;
    };
    devices: DeviceAuthStatus[];
    meshHealth: 'healthy' | 'degraded' | 'critical';
  }> {
    const devices = await this.getDevices();
    const now = Date.now();

    const deviceStatuses: DeviceAuthStatus[] = devices.map(device => {
      const expiresIn = device.expires.getTime() - now;
      const isExpiring = expiresIn < 7 * 24 * 60 * 60 * 1000; // 7 days
      const isExpired = expiresIn <= 0;

      let status: DeviceAuthStatus['status'];
      if (isExpired) {
        status = 'expired';
      } else if (!device.online) {
        status = 'offline';
      } else {
        status = 'online';
      }

      // SSH accessibility heuristics based on your infrastructure
      const sshAccessible = device.online &&
                           !device.blocksIncomingConnections &&
                           device.name.startsWith('acdev-');

      return {
        device,
        status,
        sshAccessible,
        lastConnectivityTest: undefined
      };
    });

    const onlineDevices = deviceStatuses.filter(d => d.status === 'online').length;
    const totalDevices = devices.length;
    const sshReadyDevices = deviceStatuses.filter(d => d.sshAccessible).length;

    let meshHealth: 'healthy' | 'degraded' | 'critical';
    const onlinePercentage = totalDevices > 0 ? (onlineDevices / totalDevices) : 1;
    if (onlinePercentage >= 0.9) {
      meshHealth = 'healthy';
    } else if (onlinePercentage >= 0.5) {
      meshHealth = 'degraded';
    } else {
      meshHealth = 'critical';
    }

    return {
      overview: {
        totalDevices,
        onlineDevices,
        offlineDevices: totalDevices - onlineDevices,
        expiringDevices: deviceStatuses.filter(d => {
          const expiresIn = d.device.expires.getTime() - now;
          return expiresIn < 7 * 24 * 60 * 60 * 1000 && expiresIn > 0;
        }).length,
        sshReadyDevices
      },
      devices: deviceStatuses,
      meshHealth
    };
  }

  /**
   * Get current ACL policy for your tailnet
   */
  public async getACLPolicy(): Promise<TailscaleACLPolicy> {
    try {
      const response = await this.makeApiRequest(`/tailnet/${this.config.tailnet}/acl`);
      return response as TailscaleACLPolicy;
    } catch (error) {
      logger.error('Failed to fetch ACL policy', {
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Update ACL policy (use with caution!)
   */
  public async updateACLPolicy(policy: TailscaleACLPolicy, etag?: string): Promise<void> {
    try {
      const headers: Record<string, string> = {
        'Content-Type': 'application/json'
      };

      if (etag) {
        headers['If-Match'] = etag;
      }

      await this.makeApiRequest(`/tailnet/${this.config.tailnet}/acl`, {
        method: 'POST',
        headers,
        body: JSON.stringify(policy)
      });

      logger.info('ACL policy updated successfully');
    } catch (error) {
      logger.error('Failed to update ACL policy', {
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Set device routes (subnet router configuration)
   */
  public async setDeviceRoutes(deviceId: string, routes: string[]): Promise<void> {
    try {
      await this.makeApiRequest(`/device/${deviceId}/routes`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ routes })
      });

      logger.info('Device routes updated', { deviceId, routes });
    } catch (error) {
      logger.error('Failed to update device routes', {
        deviceId,
        routes,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Enable/disable exit node for a device
   */
  public async setExitNode(deviceId: string, enabled: boolean): Promise<void> {
    try {
      const device = Array.from(this.deviceCache.values()).find(d => d.id === deviceId);
      if (!device) {
        throw new Error(`Device ${deviceId} not found in cache`);
      }

      const currentRoutes = device.advertisedRoutes || [];
      const exitNodeRoutes = ['0.0.0.0/0', '::/0'];

      let newRoutes: string[];
      if (enabled) {
        // Add exit node routes if not present
        newRoutes = [...new Set([...currentRoutes, ...exitNodeRoutes])];
      } else {
        // Remove exit node routes
        newRoutes = currentRoutes.filter(route => !exitNodeRoutes.includes(route));
      }

      await this.setDeviceRoutes(deviceId, newRoutes);

      logger.info('Exit node configuration updated', {
        deviceId,
        deviceName: device.name,
        enabled
      });
    } catch (error) {
      logger.error('Failed to configure exit node', {
        deviceId,
        enabled,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Delete device from tailnet
   */
  public async deleteDevice(deviceId: string): Promise<void> {
    try {
      await this.makeApiRequest(`/device/${deviceId}`, {
        method: 'DELETE'
      });

      // Remove from cache
      this.deviceCache.delete(deviceId);

      logger.info('Device deleted from tailnet', { deviceId });
    } catch (error) {
      logger.error('Failed to delete device', {
        deviceId,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Approve a pending device
   */
  public async approveDevice(deviceId: string): Promise<void> {
    try {
      await this.makeApiRequest(`/device/${deviceId}/authorized`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ authorized: true })
      });

      logger.info('Device approved', { deviceId });
    } catch (error) {
      logger.error('Failed to approve device', {
        deviceId,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get DNS records for your tailnet
   */
  public async getDnsRecords(): Promise<TailscaleDnsRecord[]> {
    try {
      const response = await this.makeApiRequest(`/tailnet/${this.config.tailnet}/dns/nameservers`);

      // Transform response to our format
      return (response.dns || []).map((record: any) => ({
        fqdn: record.fqdn,
        type: record.type || 'A',
        value: record.value,
        nameserver: record.nameserver || 'tailscale'
      }));
    } catch (error) {
      logger.error('Failed to fetch DNS records', {
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Cross-reference API devices with your static SSH node configuration
   */
  public validateInfrastructureConsistency(): {
    matches: Array<{ apiDevice: TailscaleDevice; sshNode: string }>;
    apiOnly: TailscaleDevice[];
    sshOnly: string[];
    inconsistencies: Array<{ device: string; issue: string }>;
  } {
    // Your static SSH nodes from CLAUDE.md
    const sshNodes = {
      'acdev-vmi01': { ip: '100.99.250.110', hostname: 'acdev-vmi01.tail4da6b7.ts.net' },
      'acdev-vmi02d': { ip: '100.77.216.28', hostname: 'acdev-vmi02d.tail4da6b7.ts.net' },
      'acdev-vmi03': { ip: '100.65.22.46', hostname: 'acdev-vmi03.tail4da6b7.ts.net' },
      'acdev-vmi04': { ip: '100.115.36.115', hostname: 'acdev-vmi04.tail4da6b7.ts.net' },
      'acdev-node01': { ip: '100.118.170.115', hostname: 'acdev-node01.tail4da6b7.ts.net' },
      'acdev-node02': { ip: '100.86.129.15', hostname: 'acdev-node02.tail4da6b7.ts.net' }
    };

    const apiDevices = Array.from(this.deviceCache.values());
    const matches: Array<{ apiDevice: TailscaleDevice; sshNode: string }> = [];
    const inconsistencies: Array<{ device: string; issue: string }> = [];

    // Find matches and inconsistencies
    for (const [sshNodeName, sshNodeConfig] of Object.entries(sshNodes)) {
      const apiDevice = apiDevices.find(d =>
        d.name === sshNodeName ||
        d.hostname.startsWith(sshNodeName) ||
        d.ips.includes(sshNodeConfig.ip)
      );

      if (apiDevice) {
        matches.push({ apiDevice, sshNode: sshNodeName });

        // Check for IP inconsistencies
        if (!apiDevice.ips.includes(sshNodeConfig.ip)) {
          inconsistencies.push({
            device: sshNodeName,
            issue: `IP mismatch: SSH config has ${sshNodeConfig.ip}, API has ${apiDevice.ips.join(', ')}`
          });
        }

        // Check for hostname inconsistencies
        if (apiDevice.hostname !== sshNodeConfig.hostname) {
          inconsistencies.push({
            device: sshNodeName,
            issue: `Hostname mismatch: SSH config has ${sshNodeConfig.hostname}, API has ${apiDevice.hostname}`
          });
        }
      }
    }

    const matchedSshNodes = matches.map(m => m.sshNode);
    const matchedApiDeviceIds = matches.map(m => m.apiDevice.id);

    const apiOnly = apiDevices.filter(d => !matchedApiDeviceIds.includes(d.id));
    const sshOnly = Object.keys(sshNodes).filter(node => !matchedSshNodes.includes(node));

    return { matches, apiOnly, sshOnly, inconsistencies };
  }

  // Private helper methods

  private async makeApiRequest(endpoint: string, options: RequestInit = {}): Promise<any> {
    const url = `${this.config.baseUrl}${endpoint}`;

    const defaultOptions: RequestInit = {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${this.config.apiKey}`,
        'Accept': 'application/json',
        ...options.headers
      },
      signal: AbortSignal.timeout(this.config.timeout)
    };

    const finalOptions = { ...defaultOptions, ...options };

    logger.debug('Tailscale API request', {
      method: finalOptions.method,
      endpoint,
      hasBody: !!finalOptions.body
    });

    const response = await fetch(url, finalOptions);

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`Tailscale API error (${response.status}): ${errorText}`);
    }

    const contentType = response.headers.get('content-type');
    if (contentType?.includes('application/json')) {
      return await response.json();
    } else {
      return await response.text();
    }
  }

  private transformDevice(apiDevice: any): TailscaleDevice {
    return {
      id: apiDevice.id,
      nodeId: apiDevice.nodeId || apiDevice.nodeKey,
      name: apiDevice.name,
      hostname: apiDevice.hostname,
      machineKey: apiDevice.machineKey,
      nodeKey: apiDevice.nodeKey,
      ips: apiDevice.addresses || [],
      ipv6: (apiDevice.addresses || []).filter((ip: string) => ip.includes(':')),
      includes: apiDevice.enabledRoutes || [],
      excludes: [],
      online: apiDevice.online || false,
      lastSeen: new Date(apiDevice.lastSeen || Date.now()),
      expires: new Date(apiDevice.keyExpiryDisabled ? Date.now() + 365*24*60*60*1000 : apiDevice.expires),
      keyExpiryDisabled: apiDevice.keyExpiryDisabled || false,
      blocksIncomingConnections: apiDevice.blocksIncomingConnections || false,
      enabledRoutes: apiDevice.enabledRoutes || [],
      advertisedRoutes: apiDevice.advertisedRoutes || [],
      clientVersion: apiDevice.clientVersion || '',
      created: new Date(apiDevice.created || Date.now()),
      updated: new Date(apiDevice.lastSeen || Date.now()),
      os: apiDevice.os || '',
      user: apiDevice.user || '',
      tailnetLockKey: apiDevice.tailnetLockKey,
      isExitNode: (apiDevice.advertisedRoutes || []).includes('0.0.0.0/0'),
      exitNodeOption: apiDevice.exitNodeOption || false,
      tags: apiDevice.tags || []
    };
  }

  private extractTailnetFromDomain(domain: string): string {
    // Extract tailnet ID from tail4da6b7.ts.net format
    const match = domain.match(/^tail([a-f0-9]+)\.ts\.net$/);
    return match ? match[1] : domain;
  }

  public async cleanup(): Promise<void> {
    this.deviceCache.clear();
    this.lastDeviceRefresh = null;
    logger.info('Tailscale API service cleanup completed');
  }
}