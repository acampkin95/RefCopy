import { logger } from '../utils/logger.js';
import type { ServiceDeploymentRequest } from './serviceRegistrationCoordinator.js';
import type { MeshRegistryStore } from './meshRegistry.js';
import type { CloudflareDnsService } from './cloudflareDnsService.js';

export interface ValidationResult {
  readonly valid: boolean;
  readonly errors: ValidationError[];
  readonly warnings: ValidationWarning[];
  readonly suggestions: ValidationSuggestion[];
}

export interface ValidationError {
  readonly code: string;
  readonly message: string;
  readonly field?: string;
  readonly severity: 'error' | 'warning' | 'info';
}

export interface ValidationWarning {
  readonly code: string;
  readonly message: string;
  readonly field?: string;
  readonly recommendation?: string;
}

export interface ValidationSuggestion {
  readonly code: string;
  readonly message: string;
  readonly action?: string;
  readonly autoFixable?: boolean;
}

export interface ValidationContext {
  readonly meshRegistry: MeshRegistryStore;
  readonly cloudflareService: CloudflareDnsService;
  readonly strictMode: boolean;
}

/**
 * Comprehensive validation service for network operations and service deployments
 */
export class NetworkValidationService {
  constructor(private readonly context: ValidationContext) {}

  /**
   * Validates a complete service deployment request
   */
  public async validateServiceDeployment(request: ServiceDeploymentRequest): Promise<ValidationResult> {
    const result: ValidationResult = {
      valid: true,
      errors: [],
      warnings: [],
      suggestions: []
    };

    // Basic validation
    this.validateBasicServiceInfo(request, result);

    // Network validation
    await this.validateNetworkConfiguration(request, result);

    // Infrastructure validation
    await this.validateInfrastructureRequirements(request, result);

    // Security validation
    this.validateSecurityConfiguration(request, result);

    // Performance validation
    this.validatePerformanceConfiguration(request, result);

    // Create final result with calculated validity
    const finalResult: ValidationResult = {
      valid: result.errors.length === 0,
      errors: result.errors,
      warnings: result.warnings,
      suggestions: result.suggestions
    };

    logger.debug('Service deployment validation completed', {
      serviceName: request.serviceName,
      valid: finalResult.valid,
      errorCount: finalResult.errors.length,
      warningCount: finalResult.warnings.length
    });

    return finalResult;
  }

  /**
   * Validates basic service information
   */
  private validateBasicServiceInfo(request: ServiceDeploymentRequest, result: ValidationResult): void {
    // Service name validation
    if (!request.serviceName || request.serviceName.length === 0) {
      result.errors.push({
        code: 'SERVICE_NAME_REQUIRED',
        message: 'Service name is required',
        field: 'serviceName',
        severity: 'error'
      });
    } else if (!/^[a-z0-9-]+$/.test(request.serviceName)) {
      result.errors.push({
        code: 'SERVICE_NAME_INVALID',
        message: 'Service name must contain only lowercase letters, numbers, and hyphens',
        field: 'serviceName',
        severity: 'error'
      });
    } else if (request.serviceName.length > 63) {
      result.errors.push({
        code: 'SERVICE_NAME_TOO_LONG',
        message: 'Service name must be 63 characters or less',
        field: 'serviceName',
        severity: 'error'
      });
    }

    // Docker image validation
    if (!request.image || request.image.length === 0) {
      result.errors.push({
        code: 'IMAGE_REQUIRED',
        message: 'Docker image is required',
        field: 'image',
        severity: 'error'
      });
    } else if (!this.isValidDockerImageName(request.image)) {
      result.errors.push({
        code: 'IMAGE_INVALID',
        message: 'Invalid Docker image name format',
        field: 'image',
        severity: 'error'
      });
    }

    // Version validation
    if (request.version && !this.isValidSemanticVersion(request.version) && request.version !== 'latest') {
      result.warnings.push({
        code: 'VERSION_NOT_SEMANTIC',
        message: 'Version does not follow semantic versioning (recommended)',
        field: 'version',
        recommendation: 'Use semantic versioning format (e.g., 1.0.0) for better deployment tracking'
      });
    }

    // Service type validation
    const validTypes = ['web', 'api', 'database', 'cache', 'worker'];
    if (!validTypes.includes(request.serviceType)) {
      result.errors.push({
        code: 'SERVICE_TYPE_INVALID',
        message: `Service type must be one of: ${validTypes.join(', ')}`,
        field: 'serviceType',
        severity: 'error'
      });
    }
  }

  /**
   * Validates network configuration
   */
  private async validateNetworkConfiguration(
    request: ServiceDeploymentRequest,
    result: ValidationResult
  ): Promise<void> {
    const networking = request.networking;

    // Port validation
    if (networking.containerPort < 1 || networking.containerPort > 65535) {
      result.errors.push({
        code: 'CONTAINER_PORT_INVALID',
        message: 'Container port must be between 1 and 65535',
        field: 'networking.containerPort',
        severity: 'error'
      });
    }

    if (networking.exposedPort && (networking.exposedPort < 1 || networking.exposedPort > 65535)) {
      result.errors.push({
        code: 'EXPOSED_PORT_INVALID',
        message: 'Exposed port must be between 1 and 65535',
        field: 'networking.exposedPort',
        severity: 'error'
      });
    }

    // Well-known port warnings
    if (this.isWellKnownPort(networking.containerPort)) {
      result.warnings.push({
        code: 'WELL_KNOWN_PORT_USAGE',
        message: `Port ${networking.containerPort} is a well-known system port`,
        field: 'networking.containerPort',
        recommendation: 'Consider using ports above 1024 to avoid conflicts'
      });
    }

    // Public access validation
    if (networking.publicAccess) {
      await this.validatePublicAccessConfiguration(networking.publicAccess, result);
    }

    // Mesh access validation
    if (networking.meshAccess) {
      this.validateMeshAccessConfiguration(networking.meshAccess, result);
    }

    // Docker network validation
    if (networking.docker) {
      this.validateDockerNetworkConfiguration(networking.docker, result);
    }

    // Suggest mesh access if none configured
    if (!networking.meshAccess && !networking.publicAccess) {
      result.suggestions.push({
        code: 'SUGGEST_MESH_ACCESS',
        message: 'Consider enabling mesh access for internal service communication',
        action: 'Add meshAccess configuration to enable Tailscale mesh networking',
        autoFixable: false
      });
    }
  }

  /**
   * Validates public access (Cloudflare DNS) configuration
   */
  private async validatePublicAccessConfiguration(
    publicAccess: NonNullable<ServiceDeploymentRequest['networking']['publicAccess']>,
    result: ValidationResult
  ): Promise<void> {
    // Domain validation
    if (!this.isValidDomain(publicAccess.domain)) {
      result.errors.push({
        code: 'DOMAIN_INVALID',
        message: 'Invalid domain name format',
        field: 'networking.publicAccess.domain',
        severity: 'error'
      });
    }

    // Subdomain validation
    if (!this.isValidSubdomain(publicAccess.subdomain)) {
      result.errors.push({
        code: 'SUBDOMAIN_INVALID',
        message: 'Subdomain must contain only lowercase letters, numbers, and hyphens',
        field: 'networking.publicAccess.subdomain',
        severity: 'error'
      });
    }

    // Check for existing DNS records
    try {
      const fullDomain = `${publicAccess.subdomain}.${publicAccess.domain}`;
      const existingRecords = await this.context.cloudflareService.listRecords({ name: fullDomain });

      if (existingRecords.length > 0) {
        result.errors.push({
          code: 'DNS_RECORD_EXISTS',
          message: `DNS record for '${fullDomain}' already exists`,
          field: 'networking.publicAccess',
          severity: 'error'
        });
      }
    } catch (error) {
      result.warnings.push({
        code: 'DNS_VALIDATION_FAILED',
        message: 'Could not validate DNS record availability',
        field: 'networking.publicAccess',
        recommendation: 'Ensure Cloudflare credentials are valid and domain is managed by Cloudflare'
      });
    }

    // SSL recommendations
    if (!publicAccess.ssl && this.context.strictMode) {
      result.errors.push({
        code: 'SSL_REQUIRED_STRICT_MODE',
        message: 'SSL is required in strict security mode',
        field: 'networking.publicAccess.ssl',
        severity: 'error'
      });
    } else if (!publicAccess.ssl) {
      result.warnings.push({
        code: 'SSL_NOT_ENABLED',
        message: 'SSL is not enabled for public access',
        field: 'networking.publicAccess.ssl',
        recommendation: 'Enable SSL for security and SEO benefits'
      });
    }

    // Proxy recommendations
    if (publicAccess.ssl && !publicAccess.proxied) {
      result.suggestions.push({
        code: 'SUGGEST_CLOUDFLARE_PROXY',
        message: 'Consider enabling Cloudflare proxy for additional security and performance benefits',
        action: 'Set proxied: true to enable Cloudflare proxy features',
        autoFixable: true
      });
    }
  }

  /**
   * Validates mesh access (Tailscale) configuration
   */
  private validateMeshAccessConfiguration(
    meshAccess: NonNullable<ServiceDeploymentRequest['networking']['meshAccess']>,
    result: ValidationResult
  ): void {
    // Tags validation
    if (!meshAccess.allowedTags || meshAccess.allowedTags.length === 0) {
      result.warnings.push({
        code: 'NO_MESH_TAGS',
        message: 'No mesh access tags specified',
        field: 'networking.meshAccess.allowedTags',
        recommendation: 'Specify tags to control access via Tailscale ACLs'
      });
    }

    // Validate tag format
    for (const tag of meshAccess.allowedTags) {
      if (!tag.startsWith('tag:')) {
        result.errors.push({
          code: 'INVALID_TAG_FORMAT',
          message: `Tag '${tag}' must start with 'tag:' prefix`,
          field: 'networking.meshAccess.allowedTags',
          severity: 'error'
        });
      }
    }

    // Routes validation
    if (meshAccess.routes) {
      for (const route of meshAccess.routes) {
        if (!this.isValidCIDR(route)) {
          result.errors.push({
            code: 'INVALID_ROUTE_CIDR',
            message: `Route '${route}' is not a valid CIDR notation`,
            field: 'networking.meshAccess.routes',
            severity: 'error'
          });
        }
      }
    }
  }

  /**
   * Validates Docker network configuration
   */
  private validateDockerNetworkConfiguration(
    dockerConfig: NonNullable<ServiceDeploymentRequest['networking']['docker']>,
    result: ValidationResult
  ): void {
    // Network name validation
    if (!this.isValidDockerNetworkName(dockerConfig.networkName)) {
      result.errors.push({
        code: 'DOCKER_NETWORK_INVALID',
        message: 'Invalid Docker network name',
        field: 'networking.docker.networkName',
        severity: 'error'
      });
    }

    // Restart policy validation
    const validRestartPolicies = ['no', 'always', 'unless-stopped', 'on-failure'];
    if (!validRestartPolicies.includes(dockerConfig.restart)) {
      result.errors.push({
        code: 'DOCKER_RESTART_POLICY_INVALID',
        message: `Restart policy must be one of: ${validRestartPolicies.join(', ')}`,
        field: 'networking.docker.restart',
        severity: 'error'
      });
    }

    // Restart policy recommendations
    if (dockerConfig.restart === 'always') {
      result.warnings.push({
        code: 'RESTART_ALWAYS_WARNING',
        message: 'Restart policy "always" may cause issues during maintenance',
        field: 'networking.docker.restart',
        recommendation: 'Consider using "unless-stopped" for production services'
      });
    }
  }

  /**
   * Validates infrastructure requirements
   */
  private async validateInfrastructureRequirements(
    request: ServiceDeploymentRequest,
    result: ValidationResult
  ): Promise<void> {
    // Target node validation
    const validNodes = ['acdev-vmi01', 'acdev-vmi02d', 'acdev-vmi03', 'acdev-node01', 'acdev-node02'];
    if (!validNodes.includes(request.targetNode)) {
      result.errors.push({
        code: 'TARGET_NODE_INVALID',
        message: `Target node must be one of: ${validNodes.join(', ')}`,
        field: 'targetNode',
        severity: 'error'
      });
      return; // Can't validate further without valid node
    }

    // Check if target node is active in mesh
    try {
      const targetAgent = await this.context.meshRegistry.getAgent(request.targetNode);

      if (!targetAgent) {
        result.errors.push({
          code: 'TARGET_NODE_NOT_FOUND',
          message: `Target node '${request.targetNode}' not found in mesh registry`,
          field: 'targetNode',
          severity: 'error'
        });
      } else if (targetAgent.status !== 'active') {
        result.errors.push({
          code: 'TARGET_NODE_INACTIVE',
          message: `Target node '${request.targetNode}' is not active (status: ${targetAgent.status})`,
          field: 'targetNode',
          severity: 'error'
        });
      } else {
        // Check node capabilities based on name pattern
        this.validateNodeCapabilities(request.targetNode, request, result);

        // Check last heartbeat
        const lastHeartbeat = targetAgent.lastHeartbeat.getTime();
        const fiveMinutesAgo = Date.now() - 5 * 60 * 1000;

        if (lastHeartbeat < fiveMinutesAgo) {
          result.warnings.push({
            code: 'TARGET_NODE_STALE_HEARTBEAT',
            message: `Target node '${request.targetNode}' last heartbeat was ${Math.round((Date.now() - lastHeartbeat) / 60000)} minutes ago`,
            field: 'targetNode',
            recommendation: 'Verify node connectivity before deployment'
          });
        }
      }
    } catch (error) {
      result.warnings.push({
        code: 'MESH_REGISTRY_UNAVAILABLE',
        message: 'Could not validate target node in mesh registry',
        field: 'targetNode',
        recommendation: 'Ensure mesh registry is available and retry'
      });
    }
  }

  /**
   * Validates node capabilities based on naming convention
   */
  private validateNodeCapabilities(
    nodeName: string,
    request: ServiceDeploymentRequest,
    result: ValidationResult
  ): void {
    // Based on your infrastructure pattern:
    // vmi01, vmi02d, vmi03 = general VMs
    // vmi04 = jump host (not for services)
    // node01, node02 = compute nodes (Docker Swarm)

    if (nodeName.startsWith('acdev-node') || nodeName.startsWith('node')) {
      // Compute nodes - good for containers
      if (request.serviceType === 'database' && !request.networking.docker) {
        result.suggestions.push({
          code: 'SUGGEST_DOCKER_NETWORK',
          message: 'Database services on compute nodes should use Docker networking',
          action: 'Add Docker network configuration for better container management',
          autoFixable: false
        });
      }
    } else if (nodeName.startsWith('acdev-vmi') || nodeName.startsWith('vmi')) {
      // General VMs - can run services but may need different configuration
      if (nodeName === 'acdev-vmi04') {
        result.warnings.push({
          code: 'DEPLOYING_TO_JUMP_HOST',
          message: 'Deploying to jump host (vmi04) may affect SSH connectivity',
          field: 'targetNode',
          recommendation: 'Consider using compute nodes (node01, node02) for services'
        });
      }

      if (!request.networking.docker) {
        result.suggestions.push({
          code: 'SUGGEST_DOCKER_FOR_VM',
          message: 'Consider using Docker even on VMs for easier service management',
          action: 'Add Docker network configuration',
          autoFixable: false
        });
      }
    }
  }

  /**
   * Validates security configuration
   */
  private validateSecurityConfiguration(
    request: ServiceDeploymentRequest,
    result: ValidationResult
  ): void {
    // Health check path security
    if (request.healthCheck.path === '/admin' || request.healthCheck.path.includes('/admin')) {
      result.warnings.push({
        code: 'HEALTH_CHECK_ADMIN_PATH',
        message: 'Health check path should not expose admin endpoints',
        field: 'healthCheck.path',
        recommendation: 'Use dedicated health check endpoints like /health or /status'
      });
    }

    // Exposed port security
    if (request.networking.exposedPort) {
      if (this.isPrivilegedPort(request.networking.exposedPort)) {
        result.errors.push({
          code: 'PRIVILEGED_PORT_EXPOSED',
          message: `Exposed port ${request.networking.exposedPort} is a privileged port (< 1024)`,
          field: 'networking.exposedPort',
          severity: 'error'
        });
      }

      if (this.isDangerousPort(request.networking.exposedPort)) {
        result.warnings.push({
          code: 'DANGEROUS_PORT_EXPOSED',
          message: `Port ${request.networking.exposedPort} is commonly used for system services`,
          field: 'networking.exposedPort',
          recommendation: 'Use application-specific ports to avoid conflicts'
        });
      }
    }

    // Security-sensitive service types
    if (request.serviceType === 'database') {
      if (request.networking.publicAccess) {
        result.errors.push({
          code: 'DATABASE_PUBLIC_ACCESS',
          message: 'Database services should not be publicly accessible',
          field: 'networking.publicAccess',
          severity: 'error'
        });
      }

      if (!request.networking.meshAccess) {
        result.suggestions.push({
          code: 'SUGGEST_MESH_FOR_DATABASE',
          message: 'Database services should use mesh networking for secure access',
          action: 'Add meshAccess configuration with appropriate tags',
          autoFixable: false
        });
      }
    }

    // Metadata security
    if (request.metadata) {
      for (const [key, value] of Object.entries(request.metadata)) {
        if (this.containsSensitiveData(key) || this.containsSensitiveData(value)) {
          result.warnings.push({
            code: 'SENSITIVE_METADATA',
            message: 'Metadata may contain sensitive information',
            field: 'metadata',
            recommendation: 'Avoid storing secrets, passwords, or tokens in metadata'
          });
          break;
        }
      }
    }
  }

  /**
   * Validates performance configuration
   */
  private validatePerformanceConfiguration(
    request: ServiceDeploymentRequest,
    result: ValidationResult
  ): void {
    // Health check intervals
    if (request.healthCheck.interval < 10) {
      result.warnings.push({
        code: 'HEALTH_CHECK_INTERVAL_TOO_FREQUENT',
        message: 'Health check interval is very frequent and may impact performance',
        field: 'healthCheck.interval',
        recommendation: 'Consider intervals of 30 seconds or more for production services'
      });
    }

    if (request.healthCheck.interval > 300) {
      result.warnings.push({
        code: 'HEALTH_CHECK_INTERVAL_TOO_LONG',
        message: 'Health check interval is very long and may delay failure detection',
        field: 'healthCheck.interval',
        recommendation: 'Consider shorter intervals for faster failure detection'
      });
    }

    // Timeout vs interval relationship
    if (request.healthCheck.timeout >= request.healthCheck.interval) {
      result.errors.push({
        code: 'HEALTH_CHECK_TIMEOUT_TOO_LONG',
        message: 'Health check timeout should be less than the interval',
        field: 'healthCheck.timeout',
        severity: 'error'
      });
    }

    // Retry configuration
    if (request.healthCheck.retries > 5) {
      result.warnings.push({
        code: 'HEALTH_CHECK_TOO_MANY_RETRIES',
        message: 'High retry count may delay failure detection',
        field: 'healthCheck.retries',
        recommendation: 'Consider 3 retries or less for faster response to failures'
      });
    }

    // Port range suggestions
    if (request.networking.containerPort === request.networking.exposedPort) {
      result.suggestions.push({
        code: 'SUGGEST_PORT_MAPPING',
        message: 'Consider using different container and exposed ports for flexibility',
        action: 'Use port mapping to expose services on different external ports',
        autoFixable: false
      });
    }
  }

  // Utility validation methods
  private isValidDockerImageName(image: string): boolean {
    // Basic Docker image name validation
    const imageRegex = /^[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*(\/[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*)*(:[\w][\w.-]{0,127})?(@sha256:[a-f0-9]{64})?$/i;
    return imageRegex.test(image);
  }

  private isValidSemanticVersion(version: string): boolean {
    const semverRegex = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$/;
    return semverRegex.test(version);
  }

  private isValidDomain(domain: string): boolean {
    const domainRegex = /^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$/;
    return domainRegex.test(domain) && domain.length <= 253;
  }

  private isValidSubdomain(subdomain: string): boolean {
    return /^[a-z0-9-]+$/.test(subdomain) && !subdomain.startsWith('-') && !subdomain.endsWith('-');
  }

  private isValidCIDR(cidr: string): boolean {
    const cidrRegex = /^(([0-9]|[1-9][0-9]|1[0-9]{2}|2[0-4][0-9]|25[0-5])\.){3}([0-9]|[1-9][0-9]|1[0-9]{2}|2[0-4][0-9]|25[0-5])\/([0-9]|[1-2][0-9]|3[0-2])$/;
    return cidrRegex.test(cidr);
  }

  private isValidDockerNetworkName(networkName: string): boolean {
    return /^[a-zA-Z0-9][a-zA-Z0-9_.-]*$/.test(networkName);
  }

  private isWellKnownPort(port: number): boolean {
    return port <= 1023;
  }

  private isPrivilegedPort(port: number): boolean {
    return port < 1024;
  }

  private isDangerousPort(port: number): boolean {
    const dangerousPorts = [22, 25, 53, 80, 110, 143, 443, 993, 995, 3306, 5432, 6379, 27017];
    return dangerousPorts.includes(port);
  }

  private containsSensitiveData(text: string): boolean {
    const sensitivePatterns = [
      /password/i,
      /secret/i,
      /token/i,
      /key/i,
      /credential/i,
      /auth/i,
      /[A-Za-z0-9+/=]{40,}/, // Base64-like patterns
      /[a-fA-F0-9]{32,}/      // Hex patterns
    ];

    return sensitivePatterns.some(pattern => pattern.test(text));
  }
}

/**
 * Custom error class for workflow validation failures
 */
export class WorkflowValidationError extends Error {
  public readonly validationResult: ValidationResult;

  constructor(message: string, validationResult: ValidationResult) {
    super(message);
    this.name = 'WorkflowValidationError';
    this.validationResult = validationResult;
  }

  public getErrorSummary(): string {
    const errorMessages = this.validationResult.errors.map(e => `- ${e.message}`).join('\n');
    return `Validation failed:\n${errorMessages}`;
  }

  public getFullReport(): string {
    const errors = this.validationResult.errors.map(e => `❌ ${e.message} (${e.field || 'general'})`).join('\n');
    const warnings = this.validationResult.warnings.map(w => `⚠️ ${w.message} (${w.field || 'general'})`).join('\n');
    const suggestions = this.validationResult.suggestions.map(s => `💡 ${s.message}`).join('\n');

    return [
      errors && `## Errors:\n${errors}`,
      warnings && `## Warnings:\n${warnings}`,
      suggestions && `## Suggestions:\n${suggestions}`
    ].filter(Boolean).join('\n\n');
  }
}