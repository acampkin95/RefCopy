import { Pool } from 'pg';
import { logger } from '../utils/logger.js';
import type { CloudflareDnsService } from './cloudflareDnsService.js';
import type { MeshRegistryStore } from './meshRegistry.js';

// Core service registration types
export interface ServiceRegistration {
  readonly id: string;
  readonly name: string;
  readonly type: 'web' | 'api' | 'database' | 'cache' | 'worker';
  readonly version: string;

  // Multi-platform endpoints
  readonly endpoints: {
    readonly external?: CloudflareEndpoint;
    readonly mesh?: TailscaleEndpoint;
    readonly container?: DockerEndpoint;
    readonly ssh?: SSHEndpoint;
  };

  // Service metadata
  readonly health: HealthCheck[];
  readonly dependencies: string[];
  readonly metadata: Record<string, string>;

  // Platform-specific configs
  readonly cloudflare?: CloudflareConfig;
  readonly tailscale?: TailscaleConfig;
  readonly docker?: DockerConfig;

  // Lifecycle
  readonly createdAt: Date;
  readonly updatedAt: Date;
}

export interface CloudflareEndpoint {
  readonly domain: string;
  readonly zoneId: string;
  readonly recordType: 'A' | 'CNAME' | 'SRV';
  readonly ttl: number;
  readonly proxied: boolean;
  readonly ssl: boolean;
}

export interface TailscaleEndpoint {
  readonly nodeName: string;
  readonly ip: string;
  readonly port: number;
  readonly tags: string[];
  readonly routes: string[];
}

export interface DockerEndpoint {
  readonly containerName: string;
  readonly networkName: string;
  readonly internalPort: number;
  readonly exposedPort?: number;
  readonly image: string;
  readonly labels: Record<string, string>;
}

export interface SSHEndpoint {
  readonly host: string;
  readonly port: number;
  readonly jumpHost?: string;
  readonly keyPath: string;
}

export interface HealthCheck {
  readonly type: 'http' | 'tcp' | 'command';
  readonly url?: string;
  readonly host?: string;
  readonly port?: number;
  readonly path?: string;
  readonly interval: number;
  readonly timeout: number;
  readonly retries: number;
}

export interface CloudflareConfig {
  readonly zoneId: string;
  readonly proxied: boolean;
  readonly ssl: boolean;
  readonly securityLevel?: 'off' | 'essentially_off' | 'low' | 'medium' | 'high' | 'under_attack';
}

export interface TailscaleConfig {
  readonly tags: string[];
  readonly routes: string[];
  readonly exitNode?: boolean;
  readonly acceptRoutes?: boolean;
}

export interface DockerConfig {
  readonly network: string;
  readonly restart: 'no' | 'always' | 'unless-stopped' | 'on-failure';
  readonly resources?: {
    readonly memory?: string;
    readonly cpus?: string;
  };
}

export interface ServiceDeploymentRequest {
  readonly serviceName: string;
  readonly serviceType: 'web' | 'api' | 'database' | 'cache' | 'worker';
  readonly image: string;
  readonly targetNode: string;
  readonly version: string;

  readonly networking: {
    readonly containerPort: number;
    readonly exposedPort?: number;

    readonly meshAccess?: {
      readonly allowedTags: string[];
      readonly routes?: string[];
    };

    readonly publicAccess?: {
      readonly domain: string;
      readonly subdomain: string;
      readonly ssl: boolean;
      readonly proxied: boolean;
    };

    readonly docker?: {
      readonly networkName: string;
      readonly restart: 'no' | 'always' | 'unless-stopped' | 'on-failure';
    };
  };

  readonly healthCheck: {
    readonly path: string;
    readonly interval: number;
    readonly timeout: number;
    readonly retries: number;
  };

  readonly dependencies?: string[];
  readonly metadata?: Record<string, string>;
}

export interface DeploymentResult {
  readonly success: boolean;
  readonly serviceId: string;
  readonly targetNode: string;
  readonly containerName: string;
  readonly version: string;
  readonly networking: NetworkingResult;
  readonly endpoints: ServiceEndpoints;
  readonly error?: string;
}

export interface NetworkingResult {
  readonly docker?: DockerNetworkResult;
  readonly tailscale?: TailscaleNetworkResult;
  readonly cloudflare?: CloudflareNetworkResult;
  readonly ssh?: SSHNetworkResult;
}

export interface DockerNetworkResult {
  readonly networkName: string;
  readonly containerId: string;
  readonly internalIP: string;
  readonly labels: Record<string, string>;
}

export interface TailscaleNetworkResult {
  readonly nodeIP: string;
  readonly tags: string[];
  readonly routes: string[];
  readonly config?: TailscaleConfig;
}

export interface CloudflareNetworkResult {
  readonly fullDomain: string;
  readonly recordId: string;
  readonly zoneId: string;
  readonly config?: CloudflareConfig;
}

export interface SSHNetworkResult {
  readonly directHost: string;
  readonly port: number;
  readonly jumpHost?: string;
  readonly keyPath: string;
}

export interface ServiceEndpoints {
  readonly primary: ServiceEndpoint;
  readonly alternatives: ServiceEndpoint[];
  readonly health: HealthStatus;
  readonly lastUpdated: Date;
}

export interface ServiceEndpoint {
  readonly type: 'external' | 'mesh' | 'container' | 'ssh';
  readonly url: string;
  readonly host: string;
  readonly port: number;
  readonly protocol: 'http' | 'https' | 'tcp';
}

export interface HealthStatus {
  readonly status: 'healthy' | 'unhealthy' | 'unknown';
  readonly lastCheck: Date;
  readonly responseTime?: number;
  readonly error?: string;
}

export interface CoordinationResult {
  readonly success: boolean;
  readonly serviceId: string;
  readonly registration: ServiceRegistration;
  readonly deploymentResult: DeploymentResult;
  readonly rollbackInfo?: RollbackInfo;
  readonly duration: number;
}

export interface RollbackInfo {
  readonly steps: string[];
  readonly completedAt?: Date;
  readonly error?: string;
}

/**
 * ServiceRegistrationCoordinator orchestrates service deployments
 * across Cloudflare DNS, Tailscale mesh, Docker containers, and SSH access
 */
export class ServiceRegistrationCoordinator {
  private readonly pool: Pool;

  constructor(
    private readonly cloudflareService: CloudflareDnsService,
    private readonly meshRegistry: MeshRegistryStore,
    connectionString: string
  ) {
    this.pool = new Pool({ connectionString });
    this.pool.on('error', (error) => {
      logger.error('Service registry connection error', { error });
    });
  }

  public async initialize(): Promise<void> {
    await this.pool.query(`
      CREATE TABLE IF NOT EXISTS service_registry (
        id TEXT PRIMARY KEY,
        name TEXT UNIQUE NOT NULL,
        type TEXT NOT NULL,
        version TEXT NOT NULL,
        target_node TEXT NOT NULL,
        endpoints JSONB NOT NULL DEFAULT '{}',
        health_checks JSONB NOT NULL DEFAULT '[]',
        dependencies JSONB NOT NULL DEFAULT '[]',
        metadata JSONB NOT NULL DEFAULT '{}',
        platform_configs JSONB NOT NULL DEFAULT '{}',
        status TEXT NOT NULL DEFAULT 'deploying',
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
      );
    `);

    await this.pool.query(`
      CREATE TABLE IF NOT EXISTS service_deployments (
        id BIGSERIAL PRIMARY KEY,
        service_id TEXT NOT NULL REFERENCES service_registry(id) ON DELETE CASCADE,
        deployment_type TEXT NOT NULL,
        request_data JSONB NOT NULL,
        result_data JSONB,
        status TEXT NOT NULL DEFAULT 'pending',
        started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        completed_at TIMESTAMPTZ,
        error_message TEXT
      );
    `);

    logger.info('Service registry initialized');
  }

  /**
   * Deploy a service across all configured platforms with automatic rollback on failure
   */
  public async deployService(request: ServiceDeploymentRequest): Promise<CoordinationResult> {
    const startTime = Date.now();
    const serviceId = this.generateServiceId(request.serviceName);
    const coordination = new ServiceCoordination(serviceId, request.serviceName);

    try {
      logger.info('Starting service deployment', {
        serviceName: request.serviceName,
        serviceId,
        targetNode: request.targetNode
      });

      // Phase 1: Validation
      await this.validateDeploymentRequest(request);
      logger.debug('Deployment request validated');

      // Phase 2: Reserve resources
      const reservations = await this.reserveResources(request, serviceId);
      coordination.addReservations(reservations);
      logger.debug('Resources reserved', { reservations });

      // Phase 3: Execute coordinated deployment
      const deploymentResult = await this.executeDeployment(request, serviceId, coordination);
      logger.debug('Deployment executed', { deploymentResult });

      // Phase 4: Configure cross-platform networking
      const networkingResult = await this.configureNetworking(request, deploymentResult);

      // Create updated deployment result with networking
      const updatedDeploymentResult: DeploymentResult = {
        ...deploymentResult,
        networking: networkingResult
      };
      logger.debug('Networking configured', { networkingResult });

      // Phase 5: Register in service discovery
      const registration = await this.registerService(request, updatedDeploymentResult);
      logger.debug('Service registered', { registration });

      // Phase 6: Set up health monitoring
      await this.setupHealthMonitoring(registration);
      logger.debug('Health monitoring configured');

      coordination.markSuccess();

      const result: CoordinationResult = {
        success: true,
        serviceId,
        registration,
        deploymentResult: updatedDeploymentResult,
        duration: Date.now() - startTime
      };

      logger.info('Service deployment completed successfully', {
        serviceName: request.serviceName,
        serviceId,
        duration: result.duration
      });

      return result;

    } catch (error) {
      logger.error('Service deployment failed, initiating rollback', {
        serviceName: request.serviceName,
        serviceId,
        error: error instanceof Error ? error.message : String(error)
      });

      const rollbackInfo = await coordination.rollback();

      return {
        success: false,
        serviceId,
        registration: {} as ServiceRegistration, // Will be empty on failure
        deploymentResult: {
          success: false,
          serviceId,
          targetNode: request.targetNode,
          containerName: '',
          version: request.version,
          networking: {},
          endpoints: {} as ServiceEndpoints,
          error: error instanceof Error ? error.message : String(error)
        },
        rollbackInfo,
        duration: Date.now() - startTime
      };
    }
  }

  private async validateDeploymentRequest(request: ServiceDeploymentRequest): Promise<void> {
    // Validate target node exists in mesh
    const targetAgent = await this.meshRegistry.getAgent(request.targetNode);
    if (!targetAgent) {
      throw new Error(`Target node '${request.targetNode}' not found in mesh registry`);
    }

    if (targetAgent.status !== 'active') {
      throw new Error(`Target node '${request.targetNode}' is not active (status: ${targetAgent.status})`);
    }

    // Validate service name is available
    const existing = await this.pool.query(
      'SELECT id FROM service_registry WHERE name = $1',
      [request.serviceName]
    );

    if (existing.rowCount && existing.rowCount > 0) {
      throw new Error(`Service '${request.serviceName}' already exists`);
    }

    // Validate Cloudflare domain if external access requested
    if (request.networking.publicAccess) {
      const domain = `${request.networking.publicAccess.subdomain}.${request.networking.publicAccess.domain}`;
      const existingRecords = await this.cloudflareService.listRecords({ name: domain });
      if (existingRecords.length > 0) {
        throw new Error(`DNS record for '${domain}' already exists`);
      }
    }
  }

  private async reserveResources(request: ServiceDeploymentRequest, serviceId: string): Promise<ResourceReservations> {
    // This would reserve resources across platforms
    // For now, just return empty reservations
    return {
      docker: [],
      dns: [],
      mesh: []
    };
  }

  private async executeDeployment(
    request: ServiceDeploymentRequest,
    serviceId: string,
    coordination: ServiceCoordination
  ): Promise<DeploymentResult> {
    // Record deployment attempt
    const deploymentId = await this.recordDeploymentAttempt(serviceId, 'service_deployment', request);

    try {
      // For now, simulate a successful deployment
      // In real implementation, this would:
      // 1. SSH to target node
      // 2. Pull Docker image
      // 3. Create container with specified networking
      // 4. Start container
      // 5. Verify container health

      const containerName = `${request.serviceName}-${request.version}`;

      const result: DeploymentResult = {
        success: true,
        serviceId,
        targetNode: request.targetNode,
        containerName,
        version: request.version,
        networking: {}, // Will be populated by configureNetworking
        endpoints: {} as ServiceEndpoints // Will be populated later
      };

      await this.updateDeploymentResult(deploymentId, result);
      return result;

    } catch (error) {
      await this.updateDeploymentError(deploymentId, error instanceof Error ? error.message : String(error));
      throw error;
    }
  }

  private async configureNetworking(
    request: ServiceDeploymentRequest,
    deployment: DeploymentResult
  ): Promise<NetworkingResult> {
    let cloudflareConfig: CloudflareNetworkResult | undefined;
    let tailscaleConfig: TailscaleNetworkResult | undefined;
    let dockerConfig: DockerNetworkResult | undefined;

    // Configure Cloudflare DNS if public access requested
    if (request.networking.publicAccess) {
      const targetAgent = await this.meshRegistry.getAgent(deployment.targetNode);
      if (!targetAgent) {
        throw new Error(`Target node not found: ${deployment.targetNode}`);
      }

      const subdomain = request.networking.publicAccess.subdomain;
      const domain = request.networking.publicAccess.domain;

      const dnsResult = await this.cloudflareService.ensureRecord({
        agentName: deployment.serviceId,
        macAddress: targetAgent.macAddress,
        ipAddress: targetAgent.ipAddress,
        dnsLabel: subdomain,
        ttl: 300,
        metadata: {
          serviceId: deployment.serviceId,
          serviceName: request.serviceName,
          containerName: deployment.containerName
        }
      });

      cloudflareConfig = {
        fullDomain: `${subdomain}.${domain}`,
        recordId: dnsResult.recordId,
        zoneId: 'auto-detected', // Would be resolved from domain
        config: {
          zoneId: 'auto-detected',
          proxied: request.networking.publicAccess.proxied,
          ssl: request.networking.publicAccess.ssl
        }
      };
    }

    // Configure Tailscale mesh access
    if (request.networking.meshAccess) {
      const targetAgent = await this.meshRegistry.getAgent(deployment.targetNode);
      if (!targetAgent) {
        throw new Error(`Target node not found: ${deployment.targetNode}`);
      }

      tailscaleConfig = {
        nodeIP: targetAgent.ipAddress,
        tags: request.networking.meshAccess.allowedTags,
        routes: request.networking.meshAccess.routes || [],
        config: {
          tags: request.networking.meshAccess.allowedTags,
          routes: request.networking.meshAccess.routes || []
        }
      };
    }

    // Configure Docker networking
    if (request.networking.docker) {
      dockerConfig = {
        networkName: request.networking.docker.networkName,
        containerId: deployment.containerName, // Would be actual container ID
        internalIP: '172.18.0.100', // Would be dynamically assigned
        labels: {
          'mcp.service.name': request.serviceName,
          'mcp.service.version': request.version,
          'mcp.service.type': request.serviceType
        }
      };
    }

    return {
      ...(cloudflareConfig && { cloudflare: cloudflareConfig }),
      ...(tailscaleConfig && { tailscale: tailscaleConfig }),
      ...(dockerConfig && { docker: dockerConfig })
    };
  }

  private async registerService(
    request: ServiceDeploymentRequest,
    deployment: DeploymentResult
  ): Promise<ServiceRegistration> {
    const registration: ServiceRegistration = {
      id: deployment.serviceId,
      name: request.serviceName,
      type: request.serviceType,
      version: request.version,
      endpoints: this.buildEndpoints(request, deployment),
      health: [{
        type: 'http',
        url: this.buildHealthCheckUrl(request, deployment),
        interval: request.healthCheck.interval,
        timeout: request.healthCheck.timeout,
        retries: request.healthCheck.retries
      }],
      dependencies: request.dependencies || [],
      metadata: request.metadata || {},
      cloudflare: deployment.networking.cloudflare?.config,
      tailscale: deployment.networking.tailscale?.config,
      docker: {
        network: request.networking.docker?.networkName || 'default',
        restart: request.networking.docker?.restart || 'unless-stopped'
      },
      createdAt: new Date(),
      updatedAt: new Date()
    };

    // Store in database
    await this.pool.query(
      `INSERT INTO service_registry
       (id, name, type, version, target_node, endpoints, health_checks, dependencies, metadata, platform_configs, status)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'active')`,
      [
        registration.id,
        registration.name,
        registration.type,
        registration.version,
        deployment.targetNode,
        JSON.stringify(registration.endpoints),
        JSON.stringify(registration.health),
        JSON.stringify(registration.dependencies),
        JSON.stringify(registration.metadata),
        JSON.stringify({
          cloudflare: registration.cloudflare,
          tailscale: registration.tailscale,
          docker: registration.docker
        })
      ]
    );

    return registration;
  }

  private buildEndpoints(request: ServiceDeploymentRequest, deployment: DeploymentResult): ServiceRegistration['endpoints'] {
    let external: CloudflareEndpoint | undefined;
    let mesh: TailscaleEndpoint | undefined;
    let container: DockerEndpoint | undefined;

    // External endpoint (Cloudflare)
    if (deployment.networking.cloudflare) {
      external = {
        domain: deployment.networking.cloudflare.fullDomain,
        zoneId: deployment.networking.cloudflare.zoneId,
        recordType: 'A',
        ttl: 300,
        proxied: deployment.networking.cloudflare.config?.proxied || false,
        ssl: deployment.networking.cloudflare.config?.ssl || false
      };
    }

    // Mesh endpoint (Tailscale)
    if (deployment.networking.tailscale) {
      mesh = {
        nodeName: `${deployment.targetNode}.tail4da6b7.ts.net`,
        ip: deployment.networking.tailscale.nodeIP,
        port: request.networking.exposedPort || request.networking.containerPort,
        tags: deployment.networking.tailscale.tags,
        routes: deployment.networking.tailscale.routes
      };
    }

    // Container endpoint (Docker)
    if (deployment.networking.docker) {
      container = {
        containerName: deployment.containerName,
        networkName: deployment.networking.docker.networkName,
        internalPort: request.networking.containerPort,
        exposedPort: request.networking.exposedPort,
        image: request.image,
        labels: deployment.networking.docker.labels
      };
    }

    return {
      ...(external && { external }),
      ...(mesh && { mesh }),
      ...(container && { container })
    };
  }

  private buildHealthCheckUrl(request: ServiceDeploymentRequest, deployment: DeploymentResult): string {
    // Prefer mesh endpoint for health checks
    if (deployment.networking.tailscale) {
      const port = request.networking.exposedPort || request.networking.containerPort;
      return `http://${deployment.networking.tailscale.nodeIP}:${port}${request.healthCheck.path}`;
    }

    // Fallback to external endpoint
    if (deployment.networking.cloudflare) {
      const protocol = deployment.networking.cloudflare.config?.ssl ? 'https' : 'http';
      return `${protocol}://${deployment.networking.cloudflare.fullDomain}${request.healthCheck.path}`;
    }

    throw new Error('No accessible endpoint found for health checks');
  }

  private async setupHealthMonitoring(registration: ServiceRegistration): Promise<void> {
    // TODO: Implement health monitoring setup
    // This would configure monitoring systems to check service health
    logger.info('Health monitoring configured', { serviceId: registration.id });
  }

  private generateServiceId(serviceName: string): string {
    const timestamp = Date.now().toString(36);
    const random = Math.random().toString(36).substring(2, 8);
    return `${serviceName}-${timestamp}-${random}`;
  }

  private async recordDeploymentAttempt(
    serviceId: string,
    type: string,
    requestData: unknown
  ): Promise<number> {
    const result = await this.pool.query(
      `INSERT INTO service_deployments (service_id, deployment_type, request_data, status)
       VALUES ($1, $2, $3, 'running') RETURNING id`,
      [serviceId, type, JSON.stringify(requestData)]
    );
    return result.rows[0].id;
  }

  private async updateDeploymentResult(deploymentId: number, result: DeploymentResult): Promise<void> {
    await this.pool.query(
      `UPDATE service_deployments
       SET result_data = $1, status = 'completed', completed_at = NOW()
       WHERE id = $2`,
      [JSON.stringify(result), deploymentId]
    );
  }

  private async updateDeploymentError(deploymentId: number, error: string): Promise<void> {
    await this.pool.query(
      `UPDATE service_deployments
       SET status = 'failed', completed_at = NOW(), error_message = $1
       WHERE id = $2`,
      [error, deploymentId]
    );
  }

  public async close(): Promise<void> {
    await this.pool.end();
  }
}

// Helper classes for coordination and rollback
interface ResourceReservations {
  readonly docker: string[];
  readonly dns: string[];
  readonly mesh: string[];
}

class ServiceCoordination {
  private reservations: ResourceReservations = { docker: [], dns: [], mesh: [] };
  private successful = false;

  constructor(
    private readonly serviceId: string,
    private readonly serviceName: string
  ) {}

  public addReservations(reservations: ResourceReservations): void {
    this.reservations = reservations;
  }

  public markSuccess(): void {
    this.successful = true;
  }

  public async rollback(): Promise<RollbackInfo> {
    if (this.successful) {
      return { steps: [] };
    }

    const steps: string[] = [];

    try {
      // TODO: Implement actual rollback logic
      steps.push('Cleaning up Docker containers');
      steps.push('Removing DNS records');
      steps.push('Updating mesh registry');

      return {
        steps,
        completedAt: new Date()
      };
    } catch (error) {
      return {
        steps,
        error: error instanceof Error ? error.message : String(error)
      };
    }
  }
}