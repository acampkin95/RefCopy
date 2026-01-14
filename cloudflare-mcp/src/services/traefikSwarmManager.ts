import { logger } from '../utils/logger.js';
import type { CloudflareEnhancedDnsService } from './cloudflareEnhancedDnsService.js';
import type { RoundRobinManager } from './roundRobinManager.js';
import Docker from 'dockerode';

export interface TraefikService {
  readonly id: string;
  readonly name: string;
  readonly domain: string;
  readonly protocol: 'http' | 'https' | 'tcp' | 'udp';
  readonly port: number;
  readonly replicas: number;
  readonly healthCheck?: {
    readonly path?: string;
    readonly interval?: string;
    readonly timeout?: string;
    readonly retries?: number;
  };
  readonly loadBalancer?: {
    readonly method: 'roundrobin' | 'wrr' | 'drr';
    readonly sticky?: boolean;
  };
  readonly middleware?: string[];
  readonly tls?: {
    readonly enabled: boolean;
    readonly certResolver?: string;
    readonly domains?: string[];
  };
  readonly labels: Record<string, string>;
  readonly networks: string[];
  readonly constraints?: string[];
  readonly placement?: {
    readonly constraints?: string[];
    readonly preferences?: string[];
  };
}

export interface SwarmNode {
  readonly id: string;
  readonly hostname: string;
  readonly address: string;
  readonly role: 'manager' | 'worker';
  readonly status: 'ready' | 'down' | 'unknown';
  readonly availability: 'active' | 'pause' | 'drain';
  readonly platform: {
    readonly architecture: string;
    readonly os: string;
  };
  readonly resources: {
    readonly nanoCpus: number;
    readonly memoryBytes: number;
  };
  readonly labels: Record<string, string>;
}

export interface SwarmService {
  readonly id: string;
  readonly name: string;
  readonly mode: 'replicated' | 'global';
  readonly replicas?: number;
  readonly image: string;
  readonly ports: Array<{
    readonly protocol: 'tcp' | 'udp';
    readonly targetPort: number;
    readonly publishedPort?: number;
    readonly publishMode: 'ingress' | 'host';
  }>;
  readonly networks: string[];
  readonly labels: Record<string, string>;
  readonly constraints?: string[];
  readonly healthCheck?: {
    readonly test: string[];
    readonly interval: number;
    readonly timeout: number;
    readonly retries: number;
    readonly startPeriod: number;
  };
  readonly updateConfig?: {
    readonly parallelism: number;
    readonly delay: number;
    readonly failureAction: 'pause' | 'continue' | 'rollback';
    readonly monitor: number;
    readonly maxFailureRatio: number;
    readonly order: 'stop-first' | 'start-first';
  };
}

export interface TraefikConfig {
  readonly api: {
    readonly dashboard: boolean;
    readonly insecure?: boolean;
    readonly debug?: boolean;
  };
  readonly entryPoints: Record<string, {
    readonly address: string;
    readonly http?: {
      readonly redirections?: {
        readonly entrypoint?: {
          readonly to: string;
          readonly scheme: string;
          readonly permanent?: boolean;
        };
      };
    };
  }>;
  readonly providers: {
    readonly docker: {
      readonly endpoint: string;
      readonly swarmMode: boolean;
      readonly exposedByDefault: boolean;
      readonly network?: string;
      readonly swarmModeRefreshSeconds?: number;
    };
    readonly file?: {
      readonly filename?: string;
      readonly directory?: string;
      readonly watch?: boolean;
    };
  };
  readonly certificatesResolvers?: Record<string, {
    readonly acme: {
      readonly email: string;
      readonly storage: string;
      readonly caServer?: string;
      readonly httpChallenge?: {
        readonly entryPoint: string;
      };
      readonly dnsChallenge?: {
        readonly provider: string;
        readonly delayBeforeCheck?: number;
        readonly resolvers?: string[];
      };
    };
  }>;
  readonly log?: {
    readonly level: 'DEBUG' | 'INFO' | 'WARN' | 'ERROR';
    readonly filePath?: string;
  };
  readonly accessLog?: {
    readonly filePath?: string;
    readonly format?: 'json' | 'common';
  };
}

export interface ServiceDiscoveryConfig {
  readonly swarmEndpoint: string;
  readonly traefikNetwork: string;
  readonly defaultDomain: string;
  readonly sslEmail: string;
  readonly certResolver: string;
  readonly middlewares: {
    readonly auth?: {
      readonly basicAuth?: string;
      readonly digestAuth?: string;
      readonly forwardAuth?: string;
    };
    readonly rateLimit?: {
      readonly burst?: number;
      readonly average?: number;
      readonly period?: string;
    };
    readonly compress?: {
      readonly excludedContentTypes?: string[];
    };
    readonly headers?: {
      readonly customRequestHeaders?: Record<string, string>;
      readonly customResponseHeaders?: Record<string, string>;
    };
  };
}

/**
 * Traefik Docker Swarm High Availability Manager
 * Provides service discovery, load balancing, and automatic SSL management
 */
export class TraefikSwarmManager {
  private services = new Map<string, TraefikService>();
  private swarmNodes = new Map<string, SwarmNode>();
  private discoveryInterval?: NodeJS.Timeout;
  private docker: Docker;

  constructor(
    private readonly dnsService: CloudflareEnhancedDnsService,
    private readonly roundRobinManager: RoundRobinManager,
    private readonly config: ServiceDiscoveryConfig
  ) {
    // Initialize Docker client with Swarm endpoint
    this.docker = new Docker({
      host: config.swarmEndpoint.includes('://')
        ? config.swarmEndpoint.split('://')[1].split(':')[0]
        : config.swarmEndpoint.split(':')[0],
      port: config.swarmEndpoint.includes(':')
        ? parseInt(config.swarmEndpoint.split(':').pop() || '2376')
        : 2376,
      protocol: config.swarmEndpoint.startsWith('https') ? 'https' : 'http',
    });

    logger.info('Traefik Swarm Manager initialized', {
      swarmEndpoint: config.swarmEndpoint,
      traefikNetwork: config.traefikNetwork,
      defaultDomain: config.defaultDomain,
    });
  }

  /**
   * Start service discovery and monitoring
   */
  public async start(): Promise<void> {
    logger.info('Starting Traefik service discovery');

    // Initial discovery
    await this.discoverServices();
    await this.discoverNodes();

    // Set up periodic discovery
    this.discoveryInterval = setInterval(async () => {
      try {
        await this.discoverServices();
        await this.discoverNodes();
      } catch (error) {
        logger.error('Service discovery error', { error });
      }
    }, 30000); // Every 30 seconds

    logger.info('Traefik service discovery started');
  }

  /**
   * Stop service discovery
   */
  public async stop(): Promise<void> {
    if (this.discoveryInterval) {
      clearInterval(this.discoveryInterval);
      this.discoveryInterval = undefined;
    }
    logger.info('Traefik service discovery stopped');
  }

  /**
   * Generate Traefik configuration
   */
  public generateTraefikConfig(overrides?: Partial<TraefikConfig>): TraefikConfig {
    const baseConfig: TraefikConfig = {
      api: {
        dashboard: true,
        insecure: false,
        debug: false,
      },
      entryPoints: {
        web: {
          address: ':80',
          http: {
            redirections: {
              entrypoint: {
                to: 'websecure',
                scheme: 'https',
                permanent: true,
              },
            },
          },
        },
        websecure: {
          address: ':443',
        },
        traefik: {
          address: ':8080',
        },
      },
      providers: {
        docker: {
          endpoint: this.config.swarmEndpoint,
          swarmMode: true,
          exposedByDefault: false,
          network: this.config.traefikNetwork,
          swarmModeRefreshSeconds: 15,
        },
      },
      certificatesResolvers: {
        [this.config.certResolver]: {
          acme: {
            email: this.config.sslEmail,
            storage: '/letsencrypt/acme.json',
            dnsChallenge: {
              provider: 'cloudflare',
              delayBeforeCheck: 0,
              resolvers: ['1.1.1.1:53', '8.8.8.8:53'],
            },
          },
        },
      },
      log: {
        level: 'INFO',
        filePath: '/var/log/traefik.log',
      },
      accessLog: {
        filePath: '/var/log/access.log',
        format: 'json',
      },
    };

    return { ...baseConfig, ...overrides };
  }

  /**
   * Create Docker Swarm service with Traefik labels
   */
  public async createService(service: Omit<TraefikService, 'id' | 'labels'>): Promise<TraefikService> {
    const serviceId = this.generateServiceId();
    const labels = this.generateTraefikLabels(service);

    const traefikService: TraefikService = {
      id: serviceId,
      labels,
      ...service,
    };

    this.services.set(serviceId, traefikService);

    // Create DNS records if domain specified
    if (service.domain) {
      await this.createDnsForService(traefikService);
    }

    // Deploy to swarm
    await this.deploySwarmService(traefikService);

    logger.info('Created Traefik service', {
      serviceId,
      name: service.name,
      domain: service.domain,
      protocol: service.protocol,
    });

    return traefikService;
  }

  /**
   * Update existing service
   */
  public async updateService(serviceId: string, updates: Partial<TraefikService>): Promise<TraefikService> {
    const existingService = this.services.get(serviceId);
    if (!existingService) {
      throw new Error(`Service ${serviceId} not found`);
    }

    const updatedService: TraefikService = {
      ...existingService,
      ...updates,
      id: serviceId, // Preserve ID
      labels: this.generateTraefikLabels({ ...existingService, ...updates }),
    };

    this.services.set(serviceId, updatedService);

    // Update DNS if domain changed
    if (updatedService.domain !== existingService.domain) {
      if (existingService.domain) {
        await this.cleanupDnsForService(existingService);
      }
      if (updatedService.domain) {
        await this.createDnsForService(updatedService);
      }
    }

    // Update swarm service
    await this.updateSwarmService(updatedService);

    logger.info('Updated Traefik service', { serviceId, name: updatedService.name });
    return updatedService;
  }

  /**
   * Delete service and cleanup
   */
  public async deleteService(serviceId: string): Promise<void> {
    const service = this.services.get(serviceId);
    if (!service) {
      throw new Error(`Service ${serviceId} not found`);
    }

    // Cleanup DNS
    if (service.domain) {
      await this.cleanupDnsForService(service);
    }

    // Remove from swarm
    await this.removeSwarmService(service);

    this.services.delete(serviceId);

    logger.info('Deleted Traefik service', { serviceId, name: service.name });
  }

  /**
   * Get service health status
   */
  public async getServiceHealth(serviceId: string): Promise<{
    readonly service: TraefikService;
    readonly healthy: boolean;
    readonly replicas: {
      readonly desired: number;
      readonly running: number;
      readonly healthy: number;
    };
    readonly nodes: Array<{
      readonly nodeId: string;
      readonly hostname: string;
      readonly status: string;
    }>;
  } | null> {
    const service = this.services.get(serviceId);
    if (!service) {
      return null;
    }

    // Get service status from Docker API
    const swarmService = await this.getSwarmServiceStatus(service.name);
    if (!swarmService) {
      return {
        service,
        healthy: false,
        replicas: { desired: 0, running: 0, healthy: 0 },
        nodes: [],
      };
    }

    // Get task information
    const tasks = await this.getSwarmServiceTasks(service.name);
    const runningTasks = tasks.filter(task => task.state === 'running');
    const healthyTasks = tasks.filter(task => task.state === 'running' && task.healthy !== false);

    const nodes = runningTasks.map(task => ({
      nodeId: task.nodeId,
      hostname: this.swarmNodes.get(task.nodeId)?.hostname ?? 'unknown',
      status: task.state,
    }));

    return {
      service,
      healthy: healthyTasks.length > 0,
      replicas: {
        desired: service.replicas,
        running: runningTasks.length,
        healthy: healthyTasks.length,
      },
      nodes,
    };
  }

  /**
   * List all managed services
   */
  public listServices(filter?: { domain?: string; protocol?: string }): TraefikService[] {
    let services = Array.from(this.services.values());

    if (filter?.domain) {
      services = services.filter(s => s.domain.includes(filter.domain!));
    }

    if (filter?.protocol) {
      services = services.filter(s => s.protocol === filter.protocol);
    }

    return services.sort((a, b) => a.name.localeCompare(b.name));
  }

  /**
   * Get Swarm cluster status
   */
  public async getClusterStatus(): Promise<{
    readonly nodes: SwarmNode[];
    readonly services: number;
    readonly healthy: boolean;
    readonly leaders: number;
    readonly workers: number;
  }> {
    const nodes = Array.from(this.swarmNodes.values());
    const activeNodes = nodes.filter(node => node.status === 'ready');
    const leaders = activeNodes.filter(node => node.role === 'manager').length;
    const workers = activeNodes.filter(node => node.role === 'worker').length;

    return {
      nodes: nodes,
      services: this.services.size,
      healthy: activeNodes.length > nodes.length / 2, // Majority healthy
      leaders,
      workers,
    };
  }

  /**
   * Scale service replicas
   */
  public async scaleService(serviceId: string, replicas: number): Promise<void> {
    const service = this.services.get(serviceId);
    if (!service) {
      throw new Error(`Service ${serviceId} not found`);
    }

    await this.updateService(serviceId, { replicas });
    logger.info('Scaled service', { serviceId, name: service.name, replicas });
  }

  /**
   * Generate Traefik labels for a service
   */
  private generateTraefikLabels(service: Partial<TraefikService> & { name: string; domain?: string; protocol: string; port: number }): Record<string, string> {
    const labels: Record<string, string> = {
      'traefik.enable': 'true',
      'traefik.docker.network': this.config.traefikNetwork,
    };

    if (service.domain) {
      const serviceName = service.name.replace(/[^a-zA-Z0-9]/g, '');

      if (service.protocol === 'http' || service.protocol === 'https') {
        // HTTP/HTTPS service
        labels[`traefik.http.routers.${serviceName}.rule`] = `Host(\`${service.domain}\`)`;
        labels[`traefik.http.routers.${serviceName}.entrypoints`] = service.protocol === 'https' ? 'websecure' : 'web';
        labels[`traefik.http.services.${serviceName}.loadbalancer.server.port`] = String(service.port);

        // Enable TLS if HTTPS
        if (service.protocol === 'https' || service.tls?.enabled) {
          labels[`traefik.http.routers.${serviceName}.tls`] = 'true';
          if (service.tls?.certResolver || this.config.certResolver) {
            labels[`traefik.http.routers.${serviceName}.tls.certresolver`] = service.tls?.certResolver || this.config.certResolver;
          }
        }

        // Add middlewares
        if (service.middleware && service.middleware.length > 0) {
          labels[`traefik.http.routers.${serviceName}.middlewares`] = service.middleware.join(',');
        }

        // Configure load balancer
        if (service.loadBalancer) {
          if (service.loadBalancer.method !== 'roundrobin') {
            labels[`traefik.http.services.${serviceName}.loadbalancer.method`] = service.loadBalancer.method;
          }
          if (service.loadBalancer.sticky) {
            labels[`traefik.http.services.${serviceName}.loadbalancer.sticky.cookie`] = 'true';
          }
        }

        // Health check
        if (service.healthCheck?.path) {
          labels[`traefik.http.services.${serviceName}.loadbalancer.healthcheck.path`] = service.healthCheck.path;
          if (service.healthCheck.interval) {
            labels[`traefik.http.services.${serviceName}.loadbalancer.healthcheck.interval`] = service.healthCheck.interval;
          }
        }
      } else {
        // TCP/UDP service
        labels[`traefik.tcp.routers.${serviceName}.rule`] = `HostSNI(\`${service.domain}\`)`;
        labels[`traefik.tcp.routers.${serviceName}.entrypoints`] = 'websecure';
        labels[`traefik.tcp.services.${serviceName}.loadbalancer.server.port`] = String(service.port);

        if (service.tls?.enabled) {
          labels[`traefik.tcp.routers.${serviceName}.tls`] = 'true';
          if (service.tls.certResolver || this.config.certResolver) {
            labels[`traefik.tcp.routers.${serviceName}.tls.certresolver`] = service.tls.certResolver || this.config.certResolver;
          }
        }
      }
    }

    return labels;
  }

  /**
   * Create DNS records for a service
   */
  private async createDnsForService(service: TraefikService): Promise<void> {
    if (!service.domain) return;

    // Extract zone from domain
    const domainParts = service.domain.split('.');
    if (domainParts.length < 2) {
      throw new Error(`Invalid domain: ${service.domain}`);
    }

    const zone = domainParts.slice(-2).join('.');

    // Get Traefik node IPs
    const traefikNodes = await this.getTraefikNodeIps();

    if (traefikNodes.length === 0) {
      logger.warn('No Traefik nodes found for DNS creation', { domain: service.domain });
      return;
    }

    // Create round robin pool for the service
    await this.roundRobinManager.createPool({
      name: service.domain,
      zone,
      type: 'A',
      ttl: 300,
      strategy: 'weighted',
      enabled: true,
      endpoints: traefikNodes.map((ip, index) => ({
        id: `traefik-node-${index}`,
        ipAddress: ip,
        weight: 100,
        priority: 1,
        healthCheck: {
          enabled: true,
          intervalMs: 30000,
          timeoutMs: 5000,
          retries: 3,
          method: 'tcp',
          port: service.protocol === 'https' ? 443 : 80,
        },
      })),
    });

    logger.info('Created DNS for Traefik service', {
      domain: service.domain,
      zone,
      nodeCount: traefikNodes.length,
    });
  }

  /**
   * Cleanup DNS records for a service
   */
  private async cleanupDnsForService(service: TraefikService): Promise<void> {
    if (!service.domain) return;

    const domainParts = service.domain.split('.');
    const zone = domainParts.slice(-2).join('.');

    try {
      await this.dnsService.deleteDnsRecord({
        zone,
        name: service.domain,
        force: true,
      });
      logger.info('Cleaned up DNS for service', { domain: service.domain });
    } catch (error) {
      logger.warn('Failed to cleanup DNS for service', { domain: service.domain, error });
    }
  }

  /**
   * Discover services from Docker Swarm
   */
  private async discoverServices(): Promise<void> {
    try {
      logger.debug('Discovering Swarm services');
      const services = await this.docker.listServices();

      for (const service of services) {
        const spec = service.Spec;
        if (!spec || !service.ID) continue;

        // Check if service has Traefik labels
        const labels = spec.Labels || {};
        const hasTraefikLabels = Object.keys(labels).some(key => key.startsWith('traefik.'));

        if (hasTraefikLabels) {
          const traefikService: TraefikService = {
            id: service.ID,
            name: spec.Name || 'unknown',
            domain: this.extractDomainFromLabels(labels),
            protocol: this.extractProtocolFromLabels(labels),
            port: this.extractPortFromLabels(labels),
            replicas: spec.Mode?.Replicated?.Replicas || 1,
            labels,
            networks: spec.Networks?.map((n: any) => n.Target || '') || [],
            constraints: spec.TaskTemplate?.Placement?.Constraints || [],
          };

          this.services.set(service.ID, traefikService);
        }
      }

      logger.debug(`Discovered ${services.length} Swarm services, ${this.services.size} with Traefik labels`);
    } catch (error) {
      logger.error('Failed to discover Swarm services', { error });
      throw error;
    }
  }

  /**
   * Discover nodes from Docker Swarm
   */
  private async discoverNodes(): Promise<void> {
    try {
      logger.debug('Discovering Swarm nodes');
      const nodes = await this.docker.listNodes();

      for (const node of nodes) {
        if (!node.ID || !node.Spec) continue;

        const swarmNode: SwarmNode = {
          id: node.ID,
          hostname: node.Description?.Hostname || 'unknown',
          address: node.Status?.Addr || 'unknown',
          role: node.Spec.Role as 'manager' | 'worker',
          status: node.Status?.State as 'ready' | 'down' | 'unknown' || 'unknown',
          availability: node.Spec.Availability as 'active' | 'pause' | 'drain' || 'active',
          platform: {
            architecture: node.Description?.Platform?.Architecture || 'unknown',
            os: node.Description?.Platform?.OS || 'unknown',
          },
          resources: {
            nanoCpus: node.Description?.Resources?.NanoCPUs || 0,
            memoryBytes: node.Description?.Resources?.MemoryBytes || 0,
          },
          labels: node.Spec.Labels || {},
        };

        this.swarmNodes.set(node.ID, swarmNode);
      }

      logger.debug(`Discovered ${nodes.length} Swarm nodes`);
    } catch (error) {
      logger.error('Failed to discover Swarm nodes', { error });
      throw error;
    }
  }

  /**
   * Deploy service to Docker Swarm
   */
  private async deploySwarmService(service: TraefikService): Promise<void> {
    try {
      logger.info('Deploying service to Swarm', { name: service.name });

      const serviceSpec = {
        Name: service.name,
        TaskTemplate: {
          ContainerSpec: {
            Image: 'nginx:alpine', // Default image, should be configurable
            Labels: service.labels,
          },
          Placement: {
            Constraints: service.constraints || [],
          },
          Networks: service.networks.map(network => ({
            Target: network,
          })),
        },
        Mode: {
          Replicated: {
            Replicas: service.replicas,
          },
        },
        Labels: service.labels,
        EndpointSpec: {
          Ports: [{
            Protocol: 'tcp' as 'tcp' | 'udp' | 'sctp',
            TargetPort: service.port,
            PublishedPort: service.port,
            PublishMode: 'ingress' as 'ingress' | 'host',
          }],
        },
      };

      await this.docker.createService(serviceSpec);
      logger.info('Successfully deployed service to Swarm', { name: service.name, id: service.id });
    } catch (error) {
      logger.error('Failed to deploy service to Swarm', { name: service.name, error });
      throw error;
    }
  }

  /**
   * Update Docker Swarm service
   */
  private async updateSwarmService(service: TraefikService): Promise<void> {
    try {
      logger.info('Updating Swarm service', { name: service.name });

      const dockerService = this.docker.getService(service.id);
      const serviceInfo = await dockerService.inspect();

      const updatedSpec = {
        ...serviceInfo.Spec,
        TaskTemplate: {
          ...serviceInfo.Spec.TaskTemplate,
          ContainerSpec: {
            ...serviceInfo.Spec.TaskTemplate.ContainerSpec,
            Labels: service.labels,
          },
          Placement: {
            Constraints: service.constraints || [],
          },
          Networks: service.networks.map(network => ({
            Target: network,
          })),
        },
        Mode: {
          Replicated: {
            Replicas: service.replicas,
          },
        },
        Labels: service.labels,
        EndpointSpec: {
          Ports: [{
            Protocol: 'tcp' as 'tcp' | 'udp' | 'sctp',
            TargetPort: service.port,
            PublishedPort: service.port,
            PublishMode: 'ingress' as 'ingress' | 'host',
          }],
        },
      };

      await dockerService.update({
        version: serviceInfo.Version.Index,
        ...updatedSpec,
      });

      logger.info('Successfully updated Swarm service', { name: service.name, id: service.id });
    } catch (error) {
      logger.error('Failed to update Swarm service', { name: service.name, error });
      throw error;
    }
  }

  /**
   * Remove service from Docker Swarm
   */
  private async removeSwarmService(service: TraefikService): Promise<void> {
    try {
      logger.info('Removing service from Swarm', { name: service.name });

      const dockerService = this.docker.getService(service.id);
      await dockerService.remove();

      logger.info('Successfully removed service from Swarm', { name: service.name, id: service.id });
    } catch (error) {
      logger.error('Failed to remove service from Swarm', { name: service.name, error });
      throw error;
    }
  }

  /**
   * Get service status from Docker Swarm
   */
  private async getSwarmServiceStatus(serviceName: string): Promise<SwarmService | null> {
    try {
      const services = await this.docker.listServices({
        filters: { name: [serviceName] }
      });

      if (services.length === 0) {
        return null;
      }

      const service = services[0];
      const spec = service.Spec;
      if (!spec || !service.ID) return null;

      return {
        id: service.ID,
        name: spec.Name || serviceName,
        mode: spec.Mode?.Replicated ? 'replicated' : 'global',
        replicas: spec.Mode?.Replicated?.Replicas,
        image: (spec.TaskTemplate && 'ContainerSpec' in spec.TaskTemplate) ? spec.TaskTemplate.ContainerSpec?.Image || 'unknown' : 'unknown',
        ports: spec.EndpointSpec?.Ports?.map((port: any) => ({
          protocol: port.Protocol as 'tcp' | 'udp',
          targetPort: port.TargetPort,
          publishedPort: port.PublishedPort,
          publishMode: port.PublishMode as 'ingress' | 'host',
        })) || [],
        networks: spec.Networks?.map((n: any) => n.Target || '') || [],
        labels: spec.Labels || {},
        constraints: spec.TaskTemplate?.Placement?.Constraints || [],
      };
    } catch (error) {
      logger.error('Failed to get Swarm service status', { serviceName, error });
      return null;
    }
  }

  /**
   * Get service tasks from Docker Swarm
   */
  private async getSwarmServiceTasks(serviceName: string): Promise<Array<{
    readonly nodeId: string;
    readonly state: string;
    readonly healthy?: boolean;
  }>> {
    try {
      const tasks = await this.docker.listTasks({
        filters: { service: [serviceName] }
      });

      return tasks.map((task: any) => ({
        nodeId: task.NodeID || 'unknown',
        state: task.Status?.State || 'unknown',
        healthy: task.Status?.State === 'running',
      }));
    } catch (error) {
      logger.error('Failed to get Swarm service tasks', { serviceName, error });
      return [];
    }
  }

  /**
   * Get IPs of nodes running Traefik
   */
  private async getTraefikNodeIps(): Promise<string[]> {
    try {
      // Get Traefik service tasks to find which nodes are running it
      const traefikTasks = await this.docker.listTasks({
        filters: { service: ['traefik'] }
      });

      const nodeIps: string[] = [];

      for (const task of traefikTasks) {
        if (task.Status?.State === 'running' && task.NodeID) {
          const node = this.swarmNodes.get(task.NodeID);
          if (node && node.address && node.address !== 'unknown') {
            nodeIps.push(node.address);
          }
        }
      }

      // If no Traefik service found, return manager node IPs as fallback
      if (nodeIps.length === 0) {
        const managerNodes = Array.from(this.swarmNodes.values())
          .filter(node => node.role === 'manager' && node.status === 'ready');

        return managerNodes
          .map(node => node.address)
          .filter(address => address !== 'unknown');
      }

      return nodeIps;
    } catch (error) {
      logger.error('Failed to get Traefik node IPs', { error });
      // Fallback to configured endpoints if available
      return ['203.0.113.10', '203.0.113.11', '203.0.113.12'];
    }
  }

  private generateServiceId(): string {
    return `svc-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  }

  /**
   * Extract domain from Traefik labels
   */
  private extractDomainFromLabels(labels: Record<string, string>): string {
    // Look for Traefik router rule with Host()
    for (const [key, value] of Object.entries(labels)) {
      if (key.includes('.rule') && value.includes('Host(')) {
        const match = value.match(/Host\(`([^`]+)`\)/);
        if (match) {
          return match[1];
        }
      }
    }
    return 'unknown.domain';
  }

  /**
   * Extract protocol from Traefik labels
   */
  private extractProtocolFromLabels(labels: Record<string, string>): 'http' | 'https' | 'tcp' | 'udp' {
    // Check for HTTPS/TLS
    for (const key of Object.keys(labels)) {
      if (key.includes('.tls') && labels[key] === 'true') {
        return 'https';
      }
      if (key.includes('tcp.')) {
        return 'tcp';
      }
      if (key.includes('udp.')) {
        return 'udp';
      }
    }
    return 'http';
  }

  /**
   * Extract port from Traefik labels
   */
  private extractPortFromLabels(labels: Record<string, string>): number {
    // Look for load balancer port configuration
    for (const [key, value] of Object.entries(labels)) {
      if (key.includes('.loadbalancer.server.port')) {
        const port = parseInt(value, 10);
        if (!isNaN(port)) {
          return port;
        }
      }
    }
    return 80; // Default port
  }
}