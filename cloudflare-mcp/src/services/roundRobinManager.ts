import { logger } from '../utils/logger.js';
import type { CloudflareEnhancedDnsService} from './cloudflareEnhancedDnsService.js';
import { type EnhancedDnsRecord } from './cloudflareEnhancedDnsService.js';

export interface HealthCheckConfig {
  readonly enabled: boolean;
  readonly intervalMs: number;
  readonly timeoutMs: number;
  readonly retries: number;
  readonly method: 'tcp' | 'http' | 'https' | 'ping';
  readonly port?: number;
  readonly path?: string; // for HTTP checks
  readonly expectedStatus?: number; // for HTTP checks
  readonly expectedBody?: string; // for HTTP checks
}

export interface RoundRobinEndpoint {
  readonly id: string;
  readonly ipAddress: string;
  readonly weight: number; // 1-100, higher = more traffic
  readonly priority: number; // 1-10, lower = higher priority
  readonly healthCheck?: HealthCheckConfig;
  readonly metadata?: Record<string, unknown>;
  readonly region?: string; // for geographic routing
  readonly datacenter?: string;
}

export interface RoundRobinPool {
  readonly id: string;
  readonly name: string; // DNS name (e.g., api.acdev.host)
  readonly zone: string;
  readonly type: 'A' | 'AAAA';
  readonly ttl: number;
  readonly endpoints: RoundRobinEndpoint[];
  readonly strategy: 'weighted' | 'failover' | 'geographic' | 'random';
  readonly healthCheckDefaults?: HealthCheckConfig;
  readonly metadata?: Record<string, unknown>;
  readonly enabled: boolean;
  readonly createdAt: string;
  readonly updatedAt: string;
}

export interface HealthStatus {
  readonly endpointId: string;
  readonly healthy: boolean;
  readonly lastCheck: string;
  readonly responseTime?: number;
  readonly error?: string;
  readonly consecutiveFailures: number;
  readonly consecutiveSuccesses: number;
}

export interface PoolHealth {
  readonly poolId: string;
  readonly totalEndpoints: number;
  readonly healthyEndpoints: number;
  readonly unhealthyEndpoints: number;
  readonly lastUpdate: string;
  readonly endpoints: HealthStatus[];
}

export interface RoundRobinStats {
  readonly poolId: string;
  readonly requests: number;
  readonly bytesServed: number;
  readonly avgResponseTime: number;
  readonly errorRate: number;
  readonly endpointStats: Array<{
    readonly endpointId: string;
    readonly requests: number;
    readonly errors: number;
    readonly avgResponseTime: number;
  }>;
}

/**
 * Advanced Round Robin DNS Manager with Health Checking and Load Balancing
 */
export class RoundRobinManager {
  private pools = new Map<string, RoundRobinPool>();
  private healthStatus = new Map<string, Map<string, HealthStatus>>(); // poolId -> endpointId -> health
  private stats = new Map<string, RoundRobinStats>();
  private healthCheckIntervals = new Map<string, NodeJS.Timeout>();

  constructor(
    private readonly dnsService: CloudflareEnhancedDnsService,
    private readonly defaultHealthCheck: HealthCheckConfig = {
      enabled: true,
      intervalMs: 30000, // 30 seconds
      timeoutMs: 5000,
      retries: 3,
      method: 'tcp',
    }
  ) {
    logger.info('Round Robin Manager initialized');
  }

  /**
   * Create a new round robin pool
   */
  public async createPool(pool: Omit<RoundRobinPool, 'id' | 'createdAt' | 'updatedAt'>): Promise<RoundRobinPool> {
    const poolId = this.generateId();
    const now = new Date().toISOString();

    const newPool: RoundRobinPool = {
      id: poolId,
      createdAt: now,
      updatedAt: now,
      ...pool,
    };

    this.pools.set(poolId, newPool);

    if (newPool.enabled) {
      await this.activatePool(newPool);
    }

    logger.info('Created round robin pool', {
      poolId,
      name: newPool.name,
      zone: newPool.zone,
      endpointCount: newPool.endpoints.length,
    });

    return newPool;
  }

  /**
   * Update an existing pool
   */
  public async updatePool(poolId: string, updates: Partial<RoundRobinPool>): Promise<RoundRobinPool> {
    const existingPool = this.pools.get(poolId);
    if (!existingPool) {
      throw new Error(`Round robin pool ${poolId} not found`);
    }

    const updatedPool: RoundRobinPool = {
      ...existingPool,
      ...updates,
      id: poolId, // Ensure ID doesn't change
      createdAt: existingPool.createdAt, // Preserve created time
      updatedAt: new Date().toISOString(),
    };

    this.pools.set(poolId, updatedPool);

    // Reactivate if enabled
    if (updatedPool.enabled) {
      await this.activatePool(updatedPool);
    } else {
      await this.deactivatePool(poolId);
    }

    logger.info('Updated round robin pool', { poolId, name: updatedPool.name });
    return updatedPool;
  }

  /**
   * Delete a pool and clean up DNS records
   */
  public async deletePool(poolId: string): Promise<void> {
    const pool = this.pools.get(poolId);
    if (!pool) {
      throw new Error(`Round robin pool ${poolId} not found`);
    }

    await this.deactivatePool(poolId);

    // Remove DNS records
    try {
      await this.dnsService.deleteDnsRecord({
        zone: pool.zone,
        name: pool.name,
        type: pool.type,
        force: true,
      });
    } catch (error) {
      logger.warn('Failed to clean up DNS records for deleted pool', { poolId, error });
    }

    this.pools.delete(poolId);
    this.healthStatus.delete(poolId);
    this.stats.delete(poolId);

    logger.info('Deleted round robin pool', { poolId, name: pool.name });
  }

  /**
   * Get pool by ID
   */
  public getPool(poolId: string): RoundRobinPool | undefined {
    return this.pools.get(poolId);
  }

  /**
   * List all pools
   */
  public listPools(filter?: { zone?: string; enabled?: boolean }): RoundRobinPool[] {
    let pools = Array.from(this.pools.values());

    if (filter?.zone) {
      pools = pools.filter(pool => pool.zone === filter.zone);
    }

    if (filter?.enabled !== undefined) {
      pools = pools.filter(pool => pool.enabled === filter.enabled);
    }

    return pools.sort((a, b) => a.name.localeCompare(b.name));
  }

  /**
   * Get health status for a pool
   */
  public getPoolHealth(poolId: string): PoolHealth | undefined {
    const pool = this.pools.get(poolId);
    const healthMap = this.healthStatus.get(poolId);

    if (!pool || !healthMap) {
      return undefined;
    }

    const endpoints = Array.from(healthMap.values());
    const healthyCount = endpoints.filter(e => e.healthy).length;

    return {
      poolId,
      totalEndpoints: endpoints.length,
      healthyEndpoints: healthyCount,
      unhealthyEndpoints: endpoints.length - healthyCount,
      lastUpdate: new Date().toISOString(),
      endpoints,
    };
  }

  /**
   * Get statistics for a pool
   */
  public getPoolStats(poolId: string): RoundRobinStats | undefined {
    return this.stats.get(poolId);
  }

  /**
   * Manually trigger health checks for a pool
   */
  public async runHealthChecks(poolId: string): Promise<PoolHealth> {
    const pool = this.pools.get(poolId);
    if (!pool) {
      throw new Error(`Pool ${poolId} not found`);
    }

    await this.performHealthChecks(pool);

    const health = this.getPoolHealth(poolId);
    if (!health) {
      throw new Error(`Failed to get health status after checks for pool ${poolId}`);
    }

    return health;
  }

  /**
   * Get optimal endpoints based on strategy and health
   */
  public getActiveEndpoints(poolId: string): RoundRobinEndpoint[] {
    const pool = this.pools.get(poolId);
    const healthMap = this.healthStatus.get(poolId);

    if (!pool || !healthMap) {
      return [];
    }

    // Filter to healthy endpoints
    const healthyEndpoints = pool.endpoints.filter(endpoint => {
      const health = healthMap.get(endpoint.id);
      return health?.healthy ?? true; // Assume healthy if no health data
    });

    if (healthyEndpoints.length === 0) {
      logger.warn('No healthy endpoints available for pool', { poolId });
      return [];
    }

    // Apply strategy
    switch (pool.strategy) {
      case 'failover':
        return this.getFailoverEndpoints(healthyEndpoints);
      case 'weighted':
        return this.getWeightedEndpoints(healthyEndpoints);
      case 'geographic':
        return this.getGeographicEndpoints(healthyEndpoints);
      case 'random':
        return this.getRandomEndpoints(healthyEndpoints);
      default:
        return healthyEndpoints;
    }
  }

  /**
   * Activate a pool (create DNS records and start health checks)
   */
  private async activatePool(pool: RoundRobinPool): Promise<void> {
    logger.info('Activating round robin pool', { poolId: pool.id, name: pool.name });

    // Stop existing health checks
    await this.deactivatePool(pool.id);

    // Initialize health status
    const healthMap = new Map<string, HealthStatus>();
    for (const endpoint of pool.endpoints) {
      healthMap.set(endpoint.id, {
        endpointId: endpoint.id,
        healthy: true, // Assume healthy initially
        lastCheck: new Date().toISOString(),
        consecutiveFailures: 0,
        consecutiveSuccesses: 0,
      });
    }
    this.healthStatus.set(pool.id, healthMap);

    // Initialize stats
    this.stats.set(pool.id, {
      poolId: pool.id,
      requests: 0,
      bytesServed: 0,
      avgResponseTime: 0,
      errorRate: 0,
      endpointStats: pool.endpoints.map(endpoint => ({
        endpointId: endpoint.id,
        requests: 0,
        errors: 0,
        avgResponseTime: 0,
      })),
    });

    // Start health checking
    if (pool.healthCheckDefaults?.enabled ?? this.defaultHealthCheck.enabled) {
      const interval = setInterval(
        () => this.performHealthChecks(pool).catch(error =>
          logger.error('Health check failed', { poolId: pool.id, error })
        ),
        pool.healthCheckDefaults?.intervalMs ?? this.defaultHealthCheck.intervalMs
      );
      this.healthCheckIntervals.set(pool.id, interval);
    }

    // Create initial DNS records
    await this.updateDnsRecords(pool);
  }

  /**
   * Deactivate a pool (stop health checks)
   */
  private async deactivatePool(poolId: string): Promise<void> {
    const interval = this.healthCheckIntervals.get(poolId);
    if (interval) {
      clearInterval(interval);
      this.healthCheckIntervals.delete(poolId);
    }

    logger.info('Deactivated round robin pool', { poolId });
  }

  /**
   * Perform health checks for all endpoints in a pool
   */
  private async performHealthChecks(pool: RoundRobinPool): Promise<void> {
    const healthMap = this.healthStatus.get(pool.id);
    if (!healthMap) return;

    const checks = pool.endpoints.map(endpoint =>
      this.checkEndpointHealth(endpoint, pool.healthCheckDefaults)
    );

    const results = await Promise.allSettled(checks);

    let healthChanged = false;
    for (let i = 0; i < pool.endpoints.length; i++) {
      const endpoint = pool.endpoints[i];
      const result = results[i];
      const previousHealth = healthMap.get(endpoint.id);

      let newHealth: HealthStatus;

      if (result.status === 'fulfilled' && result.value.healthy) {
        newHealth = {
          endpointId: endpoint.id,
          healthy: true,
          lastCheck: new Date().toISOString(),
          responseTime: result.value.responseTime,
          consecutiveFailures: 0,
          consecutiveSuccesses: (previousHealth?.consecutiveSuccesses ?? 0) + 1,
        };
      } else {
        const error = result.status === 'rejected' ? result.reason : result.value.error;
        newHealth = {
          endpointId: endpoint.id,
          healthy: false,
          lastCheck: new Date().toISOString(),
          error: String(error),
          consecutiveFailures: (previousHealth?.consecutiveFailures ?? 0) + 1,
          consecutiveSuccesses: 0,
        };
      }

      // Check if health status changed
      if (previousHealth?.healthy !== newHealth.healthy) {
        healthChanged = true;
        logger.info('Endpoint health changed', {
          poolId: pool.id,
          endpointId: endpoint.id,
          ipAddress: endpoint.ipAddress,
          healthy: newHealth.healthy,
          error: newHealth.error,
        });
      }

      healthMap.set(endpoint.id, newHealth);
    }

    // Update DNS records if health changed
    if (healthChanged) {
      await this.updateDnsRecords(pool);
    }
  }

  /**
   * Check health of a single endpoint
   */
  private async checkEndpointHealth(
    endpoint: RoundRobinEndpoint,
    defaults?: HealthCheckConfig
  ): Promise<{ healthy: boolean; responseTime?: number; error?: string }> {
    const healthCheck = endpoint.healthCheck ?? defaults ?? this.defaultHealthCheck;

    if (!healthCheck.enabled) {
      return { healthy: true };
    }

    const startTime = Date.now();

    try {
      switch (healthCheck.method) {
        case 'tcp':
          await this.tcpCheck(endpoint.ipAddress, healthCheck.port ?? 80, healthCheck.timeoutMs);
          break;
        case 'http':
          await this.httpCheck(endpoint.ipAddress, healthCheck, false);
          break;
        case 'https':
          await this.httpCheck(endpoint.ipAddress, healthCheck, true);
          break;
        case 'ping':
          await this.pingCheck(endpoint.ipAddress, healthCheck.timeoutMs);
          break;
        default:
          throw new Error(`Unknown health check method: ${healthCheck.method}`);
      }

      const responseTime = Date.now() - startTime;
      return { healthy: true, responseTime };
    } catch (error) {
      return { healthy: false, error: String(error) };
    }
  }

  /**
   * TCP health check
   */
  private async tcpCheck(ip: string, port: number, timeoutMs: number): Promise<void> {
    const net = await import('net');

    return new Promise((resolve, reject) => {
      const socket = new net.Socket();
      const timeout = setTimeout(() => {
        socket.destroy();
        reject(new Error(`TCP check timeout after ${timeoutMs}ms`));
      }, timeoutMs);

      socket.on('connect', () => {
        clearTimeout(timeout);
        socket.destroy();
        resolve();
      });

      socket.on('error', (error) => {
        clearTimeout(timeout);
        reject(error);
      });

      socket.connect(port, ip);
    });
  }

  /**
   * HTTP/HTTPS health check
   */
  private async httpCheck(ip: string, config: HealthCheckConfig, https: boolean): Promise<void> {
    const protocol = https ? 'https:' : 'http:';
    const port = config.port ?? (https ? 443 : 80);
    const path = config.path ?? '/';

    const url = `${protocol}//${ip}:${port}${path}`;

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), config.timeoutMs);

    try {
      const response = await fetch(url, {
        signal: controller.signal,
        headers: {
          'User-Agent': 'CloudflareMCP-HealthCheck/1.0',
        },
      });

      clearTimeout(timeout);

      if (config.expectedStatus && response.status !== config.expectedStatus) {
        throw new Error(`Expected status ${config.expectedStatus}, got ${response.status}`);
      }

      if (config.expectedBody) {
        const body = await response.text();
        if (!body.includes(config.expectedBody)) {
          throw new Error(`Response body does not contain expected text: ${config.expectedBody}`);
        }
      }
    } catch (error) {
      clearTimeout(timeout);
      throw error;
    }
  }

  /**
   * Ping health check (simplified)
   */
  private async pingCheck(ip: string, timeoutMs: number): Promise<void> {
    // Note: This is a simplified ping check using TCP to port 80
    // Real ICMP ping would require root privileges
    await this.tcpCheck(ip, 80, timeoutMs);
  }

  /**
   * Update DNS records based on current pool state and health
   */
  private async updateDnsRecords(pool: RoundRobinPool): Promise<void> {
    const activeEndpoints = this.getActiveEndpoints(pool.id);

    if (activeEndpoints.length === 0) {
      logger.warn('No active endpoints for DNS update', { poolId: pool.id });
      return;
    }

    // Delete existing records for this name
    try {
      await this.dnsService.deleteDnsRecord({
        zone: pool.zone,
        name: pool.name,
        type: pool.type,
        force: true,
      });
    } catch (error) {
      // Ignore if no records exist
      logger.debug('No existing records to delete', { poolId: pool.id });
    }

    // Create new records for active endpoints
    for (const endpoint of activeEndpoints) {
      await this.dnsService.upsertDnsRecord({
        zone: pool.zone,
        type: pool.type,
        name: pool.name,
        content: endpoint.ipAddress,
        ttl: pool.ttl,
        comment: `RoundRobin-${pool.id}-${endpoint.id}`,
      });
    }

    logger.info('Updated DNS records for round robin pool', {
      poolId: pool.id,
      name: pool.name,
      activeEndpoints: activeEndpoints.length,
    });
  }

  /**
   * Strategy implementations
   */
  private getFailoverEndpoints(endpoints: RoundRobinEndpoint[]): RoundRobinEndpoint[] {
    // Return only the highest priority healthy endpoint
    return endpoints
      .sort((a, b) => a.priority - b.priority)
      .slice(0, 1);
  }

  private getWeightedEndpoints(endpoints: RoundRobinEndpoint[]): RoundRobinEndpoint[] {
    // For DNS, we can't do true weighted routing, so distribute based on weight
    const weighted: RoundRobinEndpoint[] = [];
    for (const endpoint of endpoints) {
      const count = Math.max(1, Math.floor(endpoint.weight / 10));
      for (let i = 0; i < count; i++) {
        weighted.push(endpoint);
      }
    }
    return weighted;
  }

  private getGeographicEndpoints(endpoints: RoundRobinEndpoint[]): RoundRobinEndpoint[] {
    // Group by region, return one from each region
    const byRegion = new Map<string, RoundRobinEndpoint[]>();
    for (const endpoint of endpoints) {
      const region = endpoint.region ?? 'default';
      if (!byRegion.has(region)) {
        byRegion.set(region, []);
      }
      byRegion.get(region)!.push(endpoint);
    }

    const result: RoundRobinEndpoint[] = [];
    for (const regionEndpoints of byRegion.values()) {
      result.push(regionEndpoints[0]); // Take first from each region
    }
    return result;
  }

  private getRandomEndpoints(endpoints: RoundRobinEndpoint[]): RoundRobinEndpoint[] {
    // Shuffle the array
    const shuffled = [...endpoints];
    for (let i = shuffled.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
    }
    return shuffled;
  }

  private generateId(): string {
    return `rr-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  }

  /**
   * Cleanup resources
   */
  public async shutdown(): Promise<void> {
    for (const interval of this.healthCheckIntervals.values()) {
      clearInterval(interval);
    }
    this.healthCheckIntervals.clear();
    logger.info('Round Robin Manager shut down');
  }
}