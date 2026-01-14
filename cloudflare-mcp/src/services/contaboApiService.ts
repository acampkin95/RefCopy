import { logger } from '../utils/logger.js';
import { v4 as uuidv4 } from 'uuid';

// Contabo API Types and Interfaces

export interface ContaboInstance {
  readonly tenantId: string;
  readonly customerId: string;
  readonly instanceId: number;
  readonly displayName?: string;
  readonly createdDate: Date;
  readonly imageId: string;
  readonly productId: string;
  readonly region: string;
  readonly addOns: Array<{
    readonly id: number;
    readonly quantity: number;
  }>;
  readonly osType: string;
  readonly status: 'running' | 'stopped' | 'installing' | 'error' | 'starting' | 'stopping';
  readonly sshKeys: number[];
  readonly ipConfig?: {
    readonly v4: {
      readonly ip: string;
      readonly netmask: string;
      readonly gateway: string;
    };
    readonly v6?: {
      readonly ip: string;
      readonly netmask: string;
      readonly gateway: string;
    };
  };
  readonly macAddress?: string;
  readonly ramMb?: number;
  readonly cpuCores?: number;
  readonly diskGb?: number;
}

export interface ContaboSnapshot {
  readonly tenantId: string;
  readonly customerId: string;
  readonly snapshotId: string;
  readonly instanceId: number;
  readonly name: string;
  readonly description?: string;
  readonly createdDate: Date;
  readonly autoDeleteDate?: Date;
  readonly imageId: string;
  readonly imageSize: string;
}

export interface ContaboVip {
  readonly tenantId: string;
  readonly customerId: string;
  readonly ip: string;
  readonly resourceType: 'instances' | 'bare-metal';
  readonly resourceId: number;
  readonly resourceDisplayName: string;
  readonly assignedDate?: Date;
  readonly datacenterName?: string;
}

export interface ContaboAuditEntry {
  readonly tenantId: string;
  readonly customerId: string;
  readonly id: number;
  readonly instanceId: number;
  readonly action: string;
  readonly username: string;
  readonly timestamp: Date;
  readonly changedBy: string;
  readonly requestId: string;
  readonly traceId?: string;
  readonly changes?: Record<string, unknown>;
}

export interface ContaboProduct {
  readonly productId: string;
  readonly name: string;
  readonly description: string;
  readonly productType: string;
  readonly specifications: {
    readonly cpuCores: number;
    readonly cpuThreads: number;
    readonly cpuFrequency: string;
    readonly ramMb: number;
    readonly diskGb: number;
    readonly networkSpeedMbps: number;
  };
  readonly prices: Array<{
    readonly period: string;
    readonly price: number;
    readonly currency: string;
  }>;
}

export interface ContaboImage {
  readonly imageId: string;
  readonly tenantId: string;
  readonly customerId: string;
  readonly name: string;
  readonly description?: string;
  readonly url?: string;
  readonly sizeMb: number;
  readonly uploadedDate: Date;
  readonly osType: string;
  readonly version: string;
  readonly format: 'iso' | 'qcow2';
  readonly status: 'pending' | 'uploading' | 'uploaded' | 'error';
  readonly errorMessage?: string;
  readonly standardImage: boolean;
}

export interface ContaboApiConfig {
  readonly clientId: string;
  readonly clientSecret: string;
  readonly apiUser?: string;
  readonly apiPassword?: string;
  readonly baseUrl: string;
  readonly authUrl: string;
  readonly timeout: number;
}

export interface InstanceCreateRequest {
  readonly imageId: string;
  readonly productId: string;
  readonly region: string;
  readonly sshKeys?: number[];
  readonly rootPassword?: number; // secretId
  readonly userData?: string; // cloud-init script
  readonly displayName?: string;
  readonly defaultUser?: string;
  readonly addOns?: Array<{
    readonly id: number;
    readonly quantity: number;
  }>;
  readonly applicationId?: number;
  readonly period?: number;
}

export interface InstanceActionRequest {
  readonly instanceId: number;
  readonly action: 'start' | 'stop' | 'restart' | 'shutdown' | 'rescue';
  readonly rootPassword?: number; // For rescue mode
  readonly sshKeys?: number[]; // For rescue mode
  readonly userData?: string; // For rescue mode cloud-init
}

export interface ContaboHealthStatus {
  readonly overall: 'healthy' | 'degraded' | 'critical';
  readonly instances: Array<{
    readonly instance: ContaboInstance;
    readonly status: 'healthy' | 'degraded' | 'unhealthy';
    readonly issues?: string[];
    readonly tailscaleIntegration?: {
      readonly connected: boolean;
      readonly tailscaleDevice?: string;
      readonly ipMatch: boolean;
    };
  }>;
  readonly summary: {
    readonly total: number;
    readonly running: number;
    readonly stopped: number;
    readonly error: number;
    readonly tailscaleLinked: number;
  };
}

/**
 * Contabo API Service for comprehensive VPS infrastructure management
 * Integrates with your existing Tailscale mesh for unified cloud management
 */
export class ContaboApiService {
  private readonly config: ContaboApiConfig;
  private accessToken: string | null = null;
  private tokenExpiresAt: Date | null = null;
  private instanceCache = new Map<number, ContaboInstance>();
  private lastInstanceRefresh: Date | null = null;
  private readonly instanceCacheSeconds = 60; // Cache instances for 60 seconds

  constructor(config: Partial<ContaboApiConfig> & { clientId: string; clientSecret: string }) {
    this.config = {
      clientId: config.clientId,
      clientSecret: config.clientSecret,
      apiUser: config.apiUser,
      apiPassword: config.apiPassword,
      baseUrl: config.baseUrl || 'https://api.contabo.com/v1',
      authUrl: config.authUrl || 'https://auth.contabo.com/auth/realms/contabo/protocol/openid-connect/token',
      timeout: config.timeout || 30000
    };

    logger.info('Contabo API service initialized', {
      clientId: this.config.clientId,
      baseUrl: this.config.baseUrl,
      hasApiCredentials: !!(this.config.apiUser && this.config.apiPassword)
    });
  }

  /**
   * Authenticate with Contabo API using OAuth2 client credentials or password flow
   */
  private async authenticate(): Promise<string> {
    if (this.accessToken && this.tokenExpiresAt && this.tokenExpiresAt.getTime() > Date.now() + 60000) {
      return this.accessToken;
    }

    try {
      const body = new URLSearchParams();

      if (this.config.apiUser && this.config.apiPassword) {
        // Password flow for API user
        body.append('grant_type', 'password');
        body.append('client_id', this.config.clientId);
        body.append('client_secret', this.config.clientSecret);
        body.append('username', this.config.apiUser);
        body.append('password', this.config.apiPassword);
      } else {
        // Client credentials flow
        body.append('grant_type', 'client_credentials');
        body.append('client_id', this.config.clientId);
        body.append('client_secret', this.config.clientSecret);
      }

      const response = await fetch(this.config.authUrl, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
        body,
        signal: AbortSignal.timeout(this.config.timeout)
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`Authentication failed (${response.status}): ${errorText}`);
      }

      const tokenData = await response.json();
      if (!tokenData.access_token || typeof tokenData.access_token !== 'string') {
        throw new Error('Invalid token response: missing access_token');
      }
      this.accessToken = tokenData.access_token;

      // Set expiration with 5-minute buffer
      const expiresIn = tokenData.expires_in || 3600;
      this.tokenExpiresAt = new Date(Date.now() + (expiresIn - 300) * 1000);

      logger.info('Contabo API authentication successful', {
        expiresAt: this.tokenExpiresAt.toISOString(),
        tokenType: tokenData.token_type
      });

      if (!this.accessToken) {
        throw new Error('Authentication failed: no access token received');
      }
      return this.accessToken;

    } catch (error) {
      logger.error('Contabo API authentication failed', {
        error: error instanceof Error ? error.message : String(error),
        authUrl: this.config.authUrl
      });
      throw error;
    }
  }

  /**
   * Get all compute instances with caching
   */
  public async getInstances(refresh = false): Promise<ContaboInstance[]> {
    if (!refresh && this.instanceCache.size > 0 && this.lastInstanceRefresh) {
      const cacheAge = Date.now() - this.lastInstanceRefresh.getTime();
      if (cacheAge < this.instanceCacheSeconds * 1000) {
        return Array.from(this.instanceCache.values());
      }
    }

    try {
      const response = await this.makeApiRequest('/compute/instances');
      const instances = response.data.map(this.transformInstance);

      // Update cache
      this.instanceCache.clear();
      instances.forEach((instance: ContaboInstance) => {
        this.instanceCache.set(instance.instanceId, instance);
      });
      this.lastInstanceRefresh = new Date();

      logger.info('Instances refreshed from Contabo API', {
        instanceCount: instances.length,
        runningInstances: instances.filter((i: ContaboInstance) => i.status === 'running').length
      });

      return instances;

    } catch (error) {
      logger.error('Failed to fetch instances from Contabo API', {
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get specific instance by ID
   */
  public async getInstance(instanceId: number): Promise<ContaboInstance | null> {
    try {
      const response = await this.makeApiRequest(`/compute/instances/${instanceId}`);
      const instance = this.transformInstance(response.data[0]);

      // Update cache
      this.instanceCache.set(instance.instanceId, instance);

      return instance;

    } catch (error) {
      if (error instanceof Error && error.message.includes('404')) {
        return null;
      }
      logger.error('Failed to get instance details', {
        instanceId,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Create a new compute instance
   */
  public async createInstance(request: InstanceCreateRequest): Promise<{ instanceId: number; createdDate: Date }> {
    try {
      const response = await this.makeApiRequest('/compute/instances', {
        method: 'POST',
        body: JSON.stringify(request)
      });

      const result = {
        instanceId: response.data[0].instanceId,
        createdDate: new Date(response.data[0].createdDate)
      };

      logger.info('Instance created successfully', {
        instanceId: result.instanceId,
        imageId: request.imageId,
        productId: request.productId,
        region: request.region
      });

      // Clear cache to force refresh
      this.instanceCache.clear();

      return result;

    } catch (error) {
      logger.error('Failed to create instance', {
        request,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Perform action on instance (start, stop, restart, shutdown, rescue)
   */
  public async performInstanceAction(request: InstanceActionRequest): Promise<void> {
    try {
      const endpoint = `/compute/instances/${request.instanceId}/actions/${request.action}`;
      const body: any = {};

      // Rescue mode requires additional parameters
      if (request.action === 'rescue') {
        if (request.rootPassword) {
          body.rootPassword = request.rootPassword;
        }
        if (request.sshKeys) {
          body.sshKeys = request.sshKeys;
        }
        if (request.userData) {
          body.userData = request.userData;
        }
      }

      const options: RequestInit = {
        method: 'POST'
      };

      if (Object.keys(body).length > 0) {
        options.body = JSON.stringify(body);
      }

      await this.makeApiRequest(endpoint, options);

      logger.info('Instance action performed successfully', {
        instanceId: request.instanceId,
        action: request.action
      });

      // Remove from cache to force refresh on next get
      this.instanceCache.delete(request.instanceId);

    } catch (error) {
      logger.error('Failed to perform instance action', {
        request,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Update instance (e.g., display name)
   */
  public async updateInstance(instanceId: number, updates: { displayName?: string }): Promise<void> {
    try {
      await this.makeApiRequest(`/compute/instances/${instanceId}`, {
        method: 'PATCH',
        body: JSON.stringify(updates)
      });

      logger.info('Instance updated successfully', { instanceId, updates });

      // Remove from cache to force refresh
      this.instanceCache.delete(instanceId);

    } catch (error) {
      logger.error('Failed to update instance', {
        instanceId,
        updates,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Cancel/delete instance
   */
  public async cancelInstance(instanceId: number): Promise<void> {
    try {
      await this.makeApiRequest(`/compute/instances/${instanceId}`, {
        method: 'POST' // Special POST for cancellation
      });

      logger.warn('Instance canceled', { instanceId });

      // Remove from cache
      this.instanceCache.delete(instanceId);

    } catch (error) {
      logger.error('Failed to cancel instance', {
        instanceId,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get instance snapshots
   */
  public async getSnapshots(instanceId?: number): Promise<ContaboSnapshot[]> {
    try {
      let endpoint = '/compute/snapshots';
      if (instanceId) {
        // Note: API might need query parameter for filtering by instance
        endpoint += `?instanceId=${instanceId}`;
      }

      const response = await this.makeApiRequest(endpoint);
      return response.data.map(this.transformSnapshot);

    } catch (error) {
      logger.error('Failed to fetch snapshots', {
        instanceId,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Create instance snapshot
   */
  public async createSnapshot(instanceId: number, name: string, description?: string): Promise<{ snapshotId: string }> {
    try {
      const request = {
        instanceId,
        name,
        description
      };

      const response = await this.makeApiRequest('/compute/snapshots', {
        method: 'POST',
        body: JSON.stringify(request)
      });

      logger.info('Snapshot created successfully', {
        instanceId,
        snapshotId: response.data[0].snapshotId,
        name
      });

      return { snapshotId: response.data[0].snapshotId };

    } catch (error) {
      logger.error('Failed to create snapshot', {
        instanceId,
        name,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Restore instance from snapshot
   */
  public async restoreSnapshot(snapshotId: string, instanceId: number): Promise<void> {
    try {
      await this.makeApiRequest(`/compute/snapshots/${snapshotId}/restore`, {
        method: 'POST',
        body: JSON.stringify({ instanceId })
      });

      logger.info('Instance restored from snapshot', { snapshotId, instanceId });

      // Clear cache
      this.instanceCache.delete(instanceId);

    } catch (error) {
      logger.error('Failed to restore snapshot', {
        snapshotId,
        instanceId,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get VIPs (Virtual IPs)
   */
  public async getVips(): Promise<ContaboVip[]> {
    try {
      const response = await this.makeApiRequest('/vips');
      return response.data.map(this.transformVip);

    } catch (error) {
      logger.error('Failed to fetch VIPs', {
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Assign VIP to instance
   */
  public async assignVip(vipIp: string, instanceId: number): Promise<void> {
    try {
      await this.makeApiRequest(`/vips/${vipIp}/instances/${instanceId}`, {
        method: 'POST'
      });

      logger.info('VIP assigned to instance', { vipIp, instanceId });

    } catch (error) {
      logger.error('Failed to assign VIP', {
        vipIp,
        instanceId,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get audit logs for instances
   */
  public async getInstanceAudits(instanceId?: number, limit = 50): Promise<ContaboAuditEntry[]> {
    try {
      let endpoint = '/compute/instances/audits';
      if (instanceId) {
        endpoint += `?instanceId=${instanceId}`;
      }
      endpoint += `${instanceId ? '&' : '?'}limit=${limit}`;

      const response = await this.makeApiRequest(endpoint);
      return response.data.map(this.transformAuditEntry);

    } catch (error) {
      logger.error('Failed to fetch audit logs', {
        instanceId,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get available products for new instances
   */
  public async getProducts(): Promise<ContaboProduct[]> {
    try {
      const response = await this.makeApiRequest('/compute/products');
      return response.data.map(this.transformProduct);

    } catch (error) {
      logger.error('Failed to fetch products', {
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get available images
   */
  public async getImages(): Promise<ContaboImage[]> {
    try {
      const response = await this.makeApiRequest('/compute/images');
      return response.data.map(this.transformImage);

    } catch (error) {
      logger.error('Failed to fetch images', {
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get comprehensive health status with Tailscale integration analysis
   */
  public async getHealthStatus(tailscaleDevices?: Array<{ name: string; ips: string[] }>): Promise<ContaboHealthStatus> {
    try {
      const instances = await this.getInstances();
      const vips = await this.getVips();

      const instanceStatuses: Array<{
        instance: ContaboInstance;
        status: 'healthy' | 'degraded' | 'unhealthy';
        issues: string[];
        tailscaleIntegration?: { connected: boolean; tailscaleDevice?: string; ipMatch: boolean };
      }> = [];

      let healthyCount = 0;
      let degradedCount = 0;
      let runningCount = 0;
      let stoppedCount = 0;
      let errorCount = 0;
      let tailscaleLinkedCount = 0;

      for (const instance of instances) {
        const instanceStatus = {
          instance,
          status: 'healthy' as 'healthy' | 'degraded' | 'unhealthy',
          issues: [] as string[],
          tailscaleIntegration: undefined as { connected: boolean; tailscaleDevice?: string; ipMatch: boolean } | undefined
        };

        // Check basic health
        if (instance.status === 'error') {
          instanceStatus.status = 'unhealthy';
          instanceStatus.issues.push('Instance in error state');
          errorCount++;
        } else if (instance.status === 'running') {
          runningCount++;
          healthyCount++;
        } else if (instance.status === 'stopped') {
          instanceStatus.status = 'degraded';
          instanceStatus.issues.push('Instance is stopped');
          stoppedCount++;
          degradedCount++;
        }

        // Check Tailscale integration if devices provided
        if (tailscaleDevices && instance.ipConfig?.v4.ip) {
          const matchingDevice = tailscaleDevices.find(device =>
            device.ips.includes(instance.ipConfig!.v4.ip) ||
            instance.displayName?.includes(device.name)
          );

          if (matchingDevice) {
            const ipMatch = matchingDevice.ips.includes(instance.ipConfig.v4.ip);
            instanceStatus.tailscaleIntegration = {
              connected: true,
              tailscaleDevice: matchingDevice.name,
              ipMatch
            };
            tailscaleLinkedCount++;

            if (!ipMatch) {
              instanceStatus.issues.push('IP mismatch with Tailscale device');
              if (instanceStatus.status === 'healthy') {
                instanceStatus.status = 'degraded';
                degradedCount++;
                healthyCount--;
              }
            }
          } else {
            instanceStatus.tailscaleIntegration = {
              connected: false,
              ipMatch: false
            };
            instanceStatus.issues.push('No Tailscale integration found');
          }
        }

        instanceStatuses.push(instanceStatus);
      }

      // Determine overall health
      const totalInstances = instances.length;
      let overallHealth: 'healthy' | 'degraded' | 'critical';
      if (totalInstances === 0) {
        overallHealth = 'healthy';
      } else {
        const healthyPercentage = healthyCount / totalInstances;
        if (healthyPercentage >= 0.8) {
          overallHealth = 'healthy';
        } else if (healthyPercentage >= 0.5) {
          overallHealth = 'degraded';
        } else {
          overallHealth = 'critical';
        }
      }

      // Create the final health status object
      const healthStatus: ContaboHealthStatus = {
        overall: overallHealth,
        instances: instanceStatuses,
        summary: {
          total: instances.length,
          running: runningCount,
          stopped: stoppedCount,
          error: errorCount,
          tailscaleLinked: tailscaleLinkedCount
        }
      };

      return healthStatus;

    } catch (error) {
      logger.error('Failed to get health status', {
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  // Private helper methods

  private async makeApiRequest(endpoint: string, options: RequestInit = {}): Promise<any> {
    const accessToken = await this.authenticate();
    const url = `${this.config.baseUrl}${endpoint}`;

    const requestId = uuidv4();

    const defaultOptions: RequestInit = {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${accessToken}`,
        'Content-Type': 'application/json',
        'x-request-id': requestId,
        ...options.headers
      },
      signal: AbortSignal.timeout(this.config.timeout)
    };

    const finalOptions = { ...defaultOptions, ...options };

    logger.debug('Contabo API request', {
      method: finalOptions.method,
      endpoint,
      requestId,
      hasBody: !!finalOptions.body
    });

    const response = await fetch(url, finalOptions);

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`Contabo API error (${response.status}): ${errorText}`);
    }

    const contentType = response.headers.get('content-type');
    if (contentType?.includes('application/json')) {
      return await response.json();
    } else {
      return await response.text();
    }
  }

  private transformInstance(apiInstance: any): ContaboInstance {
    return {
      tenantId: apiInstance.tenantId,
      customerId: apiInstance.customerId,
      instanceId: apiInstance.instanceId,
      displayName: apiInstance.displayName,
      createdDate: new Date(apiInstance.createdDate),
      imageId: apiInstance.imageId,
      productId: apiInstance.productId,
      region: apiInstance.region,
      addOns: apiInstance.addOns || [],
      osType: apiInstance.osType,
      status: apiInstance.status,
      sshKeys: apiInstance.sshKeys || [],
      ipConfig: apiInstance.ipConfig,
      macAddress: apiInstance.macAddress,
      ramMb: apiInstance.ramMb,
      cpuCores: apiInstance.cpuCores,
      diskGb: apiInstance.diskGb
    };
  }

  private transformSnapshot(apiSnapshot: any): ContaboSnapshot {
    return {
      tenantId: apiSnapshot.tenantId,
      customerId: apiSnapshot.customerId,
      snapshotId: apiSnapshot.snapshotId,
      instanceId: apiSnapshot.instanceId,
      name: apiSnapshot.name,
      description: apiSnapshot.description,
      createdDate: new Date(apiSnapshot.createdDate),
      autoDeleteDate: apiSnapshot.autoDeleteDate ? new Date(apiSnapshot.autoDeleteDate) : undefined,
      imageId: apiSnapshot.imageId,
      imageSize: apiSnapshot.imageSize
    };
  }

  private transformVip(apiVip: any): ContaboVip {
    return {
      tenantId: apiVip.tenantId,
      customerId: apiVip.customerId,
      ip: apiVip.ip,
      resourceType: apiVip.resourceType,
      resourceId: apiVip.resourceId,
      resourceDisplayName: apiVip.resourceDisplayName,
      assignedDate: apiVip.assignedDate ? new Date(apiVip.assignedDate) : undefined,
      datacenterName: apiVip.datacenterName
    };
  }

  private transformAuditEntry(apiAudit: any): ContaboAuditEntry {
    return {
      tenantId: apiAudit.tenantId,
      customerId: apiAudit.customerId,
      id: apiAudit.id,
      instanceId: apiAudit.instanceId,
      action: apiAudit.action,
      username: apiAudit.username,
      timestamp: new Date(apiAudit.timestamp),
      changedBy: apiAudit.changedBy,
      requestId: apiAudit.requestId,
      traceId: apiAudit.traceId,
      changes: apiAudit.changes
    };
  }

  private transformProduct(apiProduct: any): ContaboProduct {
    return {
      productId: apiProduct.productId,
      name: apiProduct.name,
      description: apiProduct.description,
      productType: apiProduct.productType,
      specifications: {
        cpuCores: apiProduct.cpuCores,
        cpuThreads: apiProduct.cpuThreads,
        cpuFrequency: apiProduct.cpuFrequency,
        ramMb: apiProduct.ramMb,
        diskGb: apiProduct.diskGb,
        networkSpeedMbps: apiProduct.networkSpeedMbps
      },
      prices: apiProduct.prices || []
    };
  }

  private transformImage(apiImage: any): ContaboImage {
    return {
      imageId: apiImage.imageId,
      tenantId: apiImage.tenantId,
      customerId: apiImage.customerId,
      name: apiImage.name,
      description: apiImage.description,
      url: apiImage.url,
      sizeMb: apiImage.sizeMb,
      uploadedDate: new Date(apiImage.uploadedDate),
      osType: apiImage.osType,
      version: apiImage.version,
      format: apiImage.format,
      status: apiImage.status,
      errorMessage: apiImage.errorMessage,
      standardImage: apiImage.standardImage
    };
  }

  public async cleanup(): Promise<void> {
    this.instanceCache.clear();
    this.lastInstanceRefresh = null;
    this.accessToken = null;
    this.tokenExpiresAt = null;
    logger.info('Contabo API service cleanup completed');
  }
}