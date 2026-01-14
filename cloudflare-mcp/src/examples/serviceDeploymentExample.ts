/**
 * Service Deployment Workflow Integration Example
 *
 * This example demonstrates how to use the complete service deployment
 * workflow system with Cloudflare DNS, Tailscale mesh, Docker containers,
 * and comprehensive validation.
 */

import { Pool } from 'pg';
import { CloudflareDnsService } from '../services/cloudflareDnsService.js';
import { MeshRegistryStore } from '../services/meshRegistry.js';
import { ServiceRegistrationCoordinator } from '../services/serviceRegistrationCoordinator.js';
import { NetworkWorkflowEngine } from '../services/workflowEngine.js';
import { NetworkValidationService } from '../services/workflowValidation.js';
import type { ServiceDeploymentRequest } from '../services/serviceRegistrationCoordinator.js';
import { logger } from '../utils/logger.js';

/**
 * Complete setup example for the service deployment system
 */
export class NetworkingMCPSetup {
  private cloudflareService!: CloudflareDnsService;
  private meshRegistry!: MeshRegistryStore;
  private serviceCoordinator!: ServiceRegistrationCoordinator;
  private workflowEngine!: NetworkWorkflowEngine;
  private validationService!: NetworkValidationService;

  /**
   * Initialize all services with your infrastructure configuration
   */
  public async initialize(): Promise<void> {
    // 1. Setup Cloudflare DNS Service
    this.cloudflareService = new CloudflareDnsService({
      apiToken: process.env.CLOUDFLARE_API_TOKEN!,
      accountId: process.env.CLOUDFLARE_ACCOUNT_ID!,
      zoneId: process.env.CLOUDFLARE_ZONE_ID!,
      baseHostname: process.env.CLOUDFLARE_BASE_HOSTNAME || 'agents.yourdomain.com',
      defaultTtl: 300,
      proxied: true
    });

    // 2. Setup Mesh Registry (PostgreSQL-based)
    this.meshRegistry = new MeshRegistryStore({
      connectionString: process.env.POSTGRES_CONNECTION_STRING!,
      sslMode: 'require'
    });
    await this.meshRegistry.initialize();

    // 3. Setup Service Registration Coordinator
    this.serviceCoordinator = new ServiceRegistrationCoordinator(
      this.cloudflareService,
      this.meshRegistry,
      process.env.POSTGRES_CONNECTION_STRING!
    );
    await this.serviceCoordinator.initialize();

    // 4. Setup Workflow Engine
    this.workflowEngine = new NetworkWorkflowEngine({
      serviceCoordinator: this.serviceCoordinator,
      cloudflareService: this.cloudflareService,
      meshRegistry: this.meshRegistry
    });

    // 5. Setup Validation Service
    this.validationService = new NetworkValidationService({
      meshRegistry: this.meshRegistry,
      cloudflareService: this.cloudflareService,
      strictMode: process.env.NODE_ENV === 'production'
    });

    logger.info('Networking MCP system initialized successfully');
  }

  /**
   * Example: Deploy a web application with full networking setup
   */
  public async deployWebApplication(): Promise<void> {
    const deploymentRequest: ServiceDeploymentRequest = {
      serviceName: 'my-web-app',
      serviceType: 'web',
      image: 'nginx:alpine',
      targetNode: 'acdev-node01', // Your Docker Swarm node
      version: '1.0.0',

      networking: {
        containerPort: 80,
        exposedPort: 8080,

        // Enable public access via Cloudflare DNS
        publicAccess: {
          domain: 'yourdomain.com',
          subdomain: 'my-web-app',
          ssl: true,
          proxied: true
        },

        // Enable mesh access for internal communication
        meshAccess: {
          allowedTags: ['tag:web-services', 'tag:internal'],
          routes: [] // No additional routes needed
        },

        // Docker configuration
        docker: {
          networkName: 'web-tier',
          restart: 'unless-stopped'
        }
      },

      healthCheck: {
        path: '/health',
        interval: 30,
        timeout: 5,
        retries: 3
      },

      metadata: {
        owner: 'platform-team',
        environment: 'production',
        tier: 'web'
      },

      options: {
        dryRun: false,
        rollbackOnFailure: true,
        timeout: 600, // 10 minutes
        notifications: ['team@company.com']
      }
    };

    try {
      // 1. Validate deployment request
      logger.info('Validating deployment request...');
      const validationResult = await this.validationService.validateServiceDeployment(deploymentRequest);

      if (!validationResult.valid) {
        logger.error('Deployment validation failed', {
          errors: validationResult.errors.map(e => e.message)
        });
        throw new Error(`Validation failed: ${validationResult.errors.map(e => e.message).join(', ')}`);
      }

      // Log warnings and suggestions
      if (validationResult.warnings.length > 0) {
        logger.warn('Deployment warnings', {
          warnings: validationResult.warnings.map(w => w.message)
        });
      }

      if (validationResult.suggestions.length > 0) {
        logger.info('Deployment suggestions', {
          suggestions: validationResult.suggestions.map(s => s.message)
        });
      }

      // 2. Execute deployment workflow
      logger.info('Starting deployment workflow...');
      const workflowResult = await this.workflowEngine.executeWorkflow({
        workflowType: 'service-deployment',
        params: deploymentRequest,
        options: deploymentRequest.options
      });

      if (workflowResult.success) {
        logger.info('Service deployed successfully', {
          serviceName: deploymentRequest.serviceName,
          workflowId: workflowResult.workflowId,
          duration: workflowResult.duration
        });

        // The service is now accessible at:
        // - Public: https://my-web-app.yourdomain.com
        // - Mesh: http://100.x.x.x:8080 (Tailscale IP)
        // - Container: web-tier network on acdev-node01

        console.log(`
🎉 Deployment Successful!

Service: ${deploymentRequest.serviceName}
Public URL: https://${deploymentRequest.networking.publicAccess!.subdomain}.${deploymentRequest.networking.publicAccess!.domain}
Target Node: ${deploymentRequest.targetNode}
Duration: ${Math.round(workflowResult.duration / 1000)}s

The service is now running and accessible via multiple endpoints:
- External users: Cloudflare DNS + CDN
- Internal services: Tailscale mesh network
- Container network: Docker internal networking
- SSH access: Via your jump host configuration

Health checks are active and monitoring the service.
        `);

      } else {
        logger.error('Service deployment failed', {
          serviceName: deploymentRequest.serviceName,
          error: workflowResult.error,
          rollbackInfo: workflowResult.rollbackInfo
        });

        throw new Error(`Deployment failed: ${workflowResult.error}`);
      }

    } catch (error) {
      logger.error('Deployment process failed', {
        serviceName: deploymentRequest.serviceName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Example: Deploy a database service with mesh-only access
   */
  public async deployDatabaseService(): Promise<void> {
    const databaseRequest: ServiceDeploymentRequest = {
      serviceName: 'user-database',
      serviceType: 'database',
      image: 'postgres:15-alpine',
      targetNode: 'acdev-node02',
      version: '1.0.0',

      networking: {
        containerPort: 5432,
        exposedPort: 5432,

        // NO public access for security
        publicAccess: undefined,

        // Mesh access only for internal services
        meshAccess: {
          allowedTags: ['tag:database-clients', 'tag:backend-services'],
          routes: ['10.0.0.0/8'] // Internal network routes
        },

        docker: {
          networkName: 'database-tier',
          restart: 'always'
        }
      },

      healthCheck: {
        path: '', // PostgreSQL doesn't have HTTP health endpoint
        interval: 60,
        timeout: 10,
        retries: 3
      },

      dependencies: [], // No dependencies

      metadata: {
        owner: 'data-team',
        environment: 'production',
        tier: 'database',
        backup: 'required'
      },

      options: {
        dryRun: false,
        rollbackOnFailure: true,
        timeout: 300
      }
    };

    const workflowResult = await this.workflowEngine.executeWorkflow({
      workflowType: 'service-deployment',
      params: databaseRequest
    });

    if (workflowResult.success) {
      console.log(`
🗄️ Database Deployed Successfully!

Service: ${databaseRequest.serviceName}
Access: Mesh network only (secure)
Target Node: ${databaseRequest.targetNode}

Connection details:
- Internal mesh IP: Available to tagged services
- Port: 5432
- Network: database-tier (Docker)
- Security: No external access, mesh ACLs enforced

The database is secured and only accessible to authorized internal services.
      `);
    }
  }

  /**
   * Example: Dry run deployment to test configuration
   */
  public async testDeploymentConfiguration(): Promise<void> {
    const testRequest: ServiceDeploymentRequest = {
      serviceName: 'test-service',
      serviceType: 'api',
      image: 'node:18-alpine',
      targetNode: 'acdev-vmi01',
      version: 'test',

      networking: {
        containerPort: 3000,
        exposedPort: 3000,

        publicAccess: {
          domain: 'test.yourdomain.com',
          subdomain: 'api-test',
          ssl: true,
          proxied: false
        },

        meshAccess: {
          allowedTags: ['tag:test-services']
        }
      },

      healthCheck: {
        path: '/status',
        interval: 10,
        timeout: 2,
        retries: 2
      },

      options: {
        dryRun: true, // Test configuration only
        rollbackOnFailure: false
      }
    };

    // Validate first
    const validation = await this.validationService.validateServiceDeployment(testRequest);
    console.log('Validation Results:', {
      valid: validation.valid,
      errors: validation.errors.length,
      warnings: validation.warnings.length,
      suggestions: validation.suggestions.length
    });

    // Dry run
    const dryRunResult = await this.workflowEngine.executeWorkflow({
      workflowType: 'service-deployment',
      params: testRequest
    });

    console.log('Dry Run Results:', {
      steps: dryRunResult.steps.map(s => s.stepName),
      wouldSucceed: dryRunResult.success
    });
  }

  /**
   * Example: List available workflows and their capabilities
   */
  public listAvailableWorkflows(): void {
    const workflows = this.workflowEngine.getAvailableWorkflows();

    console.log('\n📋 Available Network Workflows:\n');

    workflows.forEach(workflow => {
      console.log(`## ${workflow.name} (${workflow.type})`);
      console.log(`${workflow.description}\n`);
      console.log('Steps:');
      workflow.steps.forEach((step, i) => {
        const required = step.required ? '🔴' : '🟡';
        console.log(`  ${i + 1}. ${required} ${step.name}: ${step.description}`);
      });
      console.log('');
    });

    console.log(`
Usage Examples:
- Service Deployment: workflows.service.deploy
- Node Onboarding: workflows.execute with type 'node-onboarding'
- Disaster Recovery: workflows.execute with type 'disaster-recovery'
- Security Hardening: workflows.execute with type 'security-hardening'
- Network Troubleshooting: workflows.network.troubleshoot

🔴 = Required step, 🟡 = Optional step
    `);
  }

  /**
   * Cleanup resources
   */
  public async cleanup(): Promise<void> {
    await this.serviceCoordinator.close();
    await this.meshRegistry.close();
    logger.info('Networking MCP system shutdown complete');
  }
}

/**
 * Example usage and testing
 */
export async function runServiceDeploymentExample(): Promise<void> {
  const setup = new NetworkingMCPSetup();

  try {
    // Initialize the system
    await setup.initialize();

    // Show available capabilities
    setup.listAvailableWorkflows();

    // Test configuration with dry run
    console.log('\n🧪 Testing deployment configuration...');
    await setup.testDeploymentConfiguration();

    // Deploy a web application
    console.log('\n🌐 Deploying web application...');
    await setup.deployWebApplication();

    // Deploy a database service
    console.log('\n🗄️ Deploying database service...');
    await setup.deployDatabaseService();

  } catch (error) {
    console.error('Example failed:', error);
  } finally {
    await setup.cleanup();
  }
}

// Environment variables needed for this example:
/*
CLOUDFLARE_API_TOKEN=your_cloudflare_token
CLOUDFLARE_ACCOUNT_ID=your_account_id
CLOUDFLARE_ZONE_ID=your_zone_id
CLOUDFLARE_BASE_HOSTNAME=agents.yourdomain.com
POSTGRES_CONNECTION_STRING=postgresql://user:pass@localhost/db
NODE_ENV=development
*/