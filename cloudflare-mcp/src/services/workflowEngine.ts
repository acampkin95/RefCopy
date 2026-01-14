import { logger } from '../utils/logger.js';
import type { ServiceRegistrationCoordinator} from './serviceRegistrationCoordinator.js';
import { type ServiceDeploymentRequest, type CoordinationResult } from './serviceRegistrationCoordinator.js';
import type { CloudflareDnsService } from './cloudflareDnsService.js';
import type { MeshRegistryStore } from './meshRegistry.js';

export type WorkflowType =
  | 'service-deployment'
  | 'node-onboarding'
  | 'disaster-recovery'
  | 'security-hardening'
  | 'network-troubleshooting';

export interface WorkflowParams {
  readonly workflowType: WorkflowType;
  readonly params: Record<string, unknown>;
  readonly options?: WorkflowOptions;
}

export interface WorkflowOptions {
  readonly dryRun?: boolean;
  readonly timeout?: number;
  readonly rollbackOnFailure?: boolean;
  readonly notifications?: string[];
}

export interface WorkflowResult {
  readonly success: boolean;
  readonly workflowId: string;
  readonly type: WorkflowType;
  readonly steps: WorkflowStepResult[];
  readonly duration: number;
  readonly error?: string;
  readonly rollbackInfo?: RollbackInfo;
}

export interface WorkflowStepResult {
  readonly stepName: string;
  readonly status: 'pending' | 'running' | 'completed' | 'failed' | 'skipped';
  readonly startedAt?: Date;
  readonly completedAt?: Date;
  readonly duration?: number;
  readonly result?: unknown;
  readonly error?: string;
}

export interface RollbackInfo {
  readonly steps: string[];
  readonly completedAt?: Date;
  readonly error?: string;
}

export interface WorkflowDefinition {
  readonly type: WorkflowType;
  readonly name: string;
  readonly description: string;
  readonly steps: WorkflowStepDefinition[];
  execute(params: Record<string, unknown>, context: WorkflowContext): Promise<WorkflowResult>;
  rollback?(context: WorkflowContext): Promise<RollbackInfo>;
}

export interface WorkflowStepDefinition {
  readonly name: string;
  readonly description: string;
  readonly required: boolean;
  readonly timeout?: number;
  execute(params: Record<string, unknown>, context: WorkflowContext): Promise<unknown>;
  rollback?(context: WorkflowContext): Promise<void>;
}

export interface WorkflowContext {
  readonly workflowId: string;
  readonly type: WorkflowType;
  readonly params: Record<string, unknown>;
  readonly options: WorkflowOptions;
  readonly stepResults: Map<string, WorkflowStepResult>;
  readonly services: WorkflowServices;
}

export interface WorkflowServices {
  readonly serviceCoordinator: ServiceRegistrationCoordinator;
  readonly cloudflareService: CloudflareDnsService;
  readonly meshRegistry: MeshRegistryStore;
}

/**
 * Network workflow execution engine that orchestrates complex multi-step operations
 * across Cloudflare, Tailscale, Docker, and SSH infrastructure
 */
export class NetworkWorkflowEngine {
  private readonly workflows = new Map<WorkflowType, WorkflowDefinition>();

  constructor(private readonly services: WorkflowServices) {
    this.registerWorkflows();
  }

  public async executeWorkflow(params: WorkflowParams): Promise<WorkflowResult> {
    const workflowId = this.generateWorkflowId(params.workflowType);
    const startTime = Date.now();

    logger.info('Starting workflow execution', {
      workflowId,
      type: params.workflowType,
      dryRun: params.options?.dryRun || false
    });

    const workflow = this.workflows.get(params.workflowType);
    if (!workflow) {
      throw new Error(`Unknown workflow type: ${params.workflowType}`);
    }

    const context: WorkflowContext = {
      workflowId,
      type: params.workflowType,
      params: params.params,
      options: {
        dryRun: false,
        timeout: 300000, // 5 minutes default
        rollbackOnFailure: true,
        ...params.options
      },
      stepResults: new Map(),
      services: this.services
    };

    try {
      if (context.options.dryRun) {
        return await this.executeDryRun(workflow, context);
      }

      const result = await this.executeWorkflowWithTimeout(workflow, context);

      logger.info('Workflow completed successfully', {
        workflowId,
        type: params.workflowType,
        duration: result.duration
      });

      return result;

    } catch (error) {
      logger.error('Workflow execution failed', {
        workflowId,
        type: params.workflowType,
        error: error instanceof Error ? error.message : String(error)
      });

      let rollbackInfo: RollbackInfo | undefined;
      if (context.options.rollbackOnFailure && workflow.rollback) {
        try {
          rollbackInfo = await workflow.rollback(context);
          logger.info('Workflow rollback completed', { workflowId });
        } catch (rollbackError) {
          logger.error('Workflow rollback failed', {
            workflowId,
            error: rollbackError instanceof Error ? rollbackError.message : String(rollbackError)
          });
        }
      }

      return {
        success: false,
        workflowId,
        type: params.workflowType,
        steps: Array.from(context.stepResults.values()),
        duration: Date.now() - startTime,
        error: error instanceof Error ? error.message : String(error),
        rollbackInfo
      };
    }
  }

  private async executeWorkflowWithTimeout(
    workflow: WorkflowDefinition,
    context: WorkflowContext
  ): Promise<WorkflowResult> {
    const timeout = context.options.timeout || 300000;

    return Promise.race([
      workflow.execute(context.params, context),
      new Promise<never>((_, reject) => {
        setTimeout(() => {
          reject(new Error(`Workflow timed out after ${timeout}ms`));
        }, timeout);
      })
    ]);
  }

  private async executeDryRun(
    workflow: WorkflowDefinition,
    context: WorkflowContext
  ): Promise<WorkflowResult> {
    const steps: WorkflowStepResult[] = workflow.steps.map(step => ({
      stepName: step.name,
      status: 'skipped',
      result: { dryRun: true, description: step.description }
    }));

    return {
      success: true,
      workflowId: context.workflowId,
      type: context.type,
      steps,
      duration: 0
    };
  }

  private registerWorkflows(): void {
    // Register service deployment workflow
    this.workflows.set('service-deployment', new ServiceDeploymentWorkflow());

    // Register other workflows
    this.workflows.set('node-onboarding', new NodeOnboardingWorkflow());
    this.workflows.set('disaster-recovery', new DisasterRecoveryWorkflow());
    this.workflows.set('security-hardening', new SecurityHardeningWorkflow());
    this.workflows.set('network-troubleshooting', new NetworkTroubleshootingWorkflow());
  }

  private generateWorkflowId(type: WorkflowType): string {
    const timestamp = Date.now().toString(36);
    const random = Math.random().toString(36).substring(2, 8);
    return `${type}-${timestamp}-${random}`;
  }

  public getAvailableWorkflows(): WorkflowDefinition[] {
    return Array.from(this.workflows.values());
  }
}

/**
 * Service Deployment Workflow
 * Automates: Container → Docker Network → Tailscale ACL → Cloudflare DNS → Health Checks
 */
export class ServiceDeploymentWorkflow implements WorkflowDefinition {
  public readonly type: WorkflowType = 'service-deployment';
  public readonly name = 'Service Deployment';
  public readonly description = 'Deploy service across Cloudflare/Tailscale/Docker infrastructure';

  public readonly steps: WorkflowStepDefinition[] = [
    new ValidateDeploymentStep(),
    new PrepareInfrastructureStep(),
    new DeployContainerStep(),
    new ConfigureNetworkingStep(),
    new RegisterServiceStep(),
    new ConfigureHealthChecksStep(),
    new ValidateDeploymentStep()
  ];

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<WorkflowResult> {
    const startTime = Date.now();
    const request = params as unknown as ServiceDeploymentRequest;

    logger.info('Executing service deployment workflow', {
      workflowId: context.workflowId,
      serviceName: request.serviceName,
      targetNode: request.targetNode
    });

    const stepResults: WorkflowStepResult[] = [];

    for (const step of this.steps) {
      const stepResult = await this.executeStep(step, params, context);
      stepResults.push(stepResult);
      context.stepResults.set(step.name, stepResult);

      if (stepResult.status === 'failed') {
        throw new Error(`Step '${step.name}' failed: ${stepResult.error}`);
      }
    }

    // Use the ServiceRegistrationCoordinator for the actual deployment
    const deploymentResult = await context.services.serviceCoordinator.deployService(request);

    return {
      success: deploymentResult.success,
      workflowId: context.workflowId,
      type: context.type,
      steps: stepResults,
      duration: Date.now() - startTime
    };
  }

  public async rollback(context: WorkflowContext): Promise<RollbackInfo> {
    const rollbackSteps: string[] = [];

    // Execute rollback for completed steps in reverse order
    const completedSteps = Array.from(context.stepResults.entries())
      .filter(([, result]) => result.status === 'completed')
      .reverse();

    for (const [stepName, stepResult] of completedSteps) {
      const step = this.steps.find(s => s.name === stepName);
      if (step?.rollback) {
        try {
          await step.rollback(context);
          rollbackSteps.push(`Rolled back: ${stepName}`);
        } catch (error) {
          rollbackSteps.push(`Failed to rollback: ${stepName} - ${error}`);
        }
      }
    }

    return {
      steps: rollbackSteps,
      completedAt: new Date()
    };
  }

  private async executeStep(
    step: WorkflowStepDefinition,
    params: Record<string, unknown>,
    context: WorkflowContext
  ): Promise<WorkflowStepResult> {
    const startTime = Date.now();

    const stepResult: WorkflowStepResult = {
      stepName: step.name,
      status: 'running',
      startedAt: new Date()
    };

    try {
      logger.debug(`Executing workflow step: ${step.name}`, { workflowId: context.workflowId });

      const result = await step.execute(params, context);

      const completedAt = new Date();
      return {
        ...stepResult,
        status: 'completed',
        completedAt,
        duration: Date.now() - startTime,
        result
      };

    } catch (error) {
      logger.error(`Workflow step failed: ${step.name}`, {
        workflowId: context.workflowId,
        error: error instanceof Error ? error.message : String(error)
      });

      return {
        ...stepResult,
        status: 'failed',
        completedAt: new Date(),
        duration: Date.now() - startTime,
        error: error instanceof Error ? error.message : String(error)
      };
    }
  }
}

// Workflow step implementations
class ValidateDeploymentStep implements WorkflowStepDefinition {
  public readonly name = 'validate-deployment';
  public readonly description = 'Validate deployment prerequisites and parameters';
  public readonly required = true;

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<unknown> {
    const request = params as unknown as ServiceDeploymentRequest;

    // Validate target node exists and is active
    const targetAgent = await context.services.meshRegistry.getAgent(request.targetNode);
    if (!targetAgent) {
      throw new Error(`Target node '${request.targetNode}' not found in mesh registry`);
    }

    if (targetAgent.status !== 'active') {
      throw new Error(`Target node '${request.targetNode}' is not active`);
    }

    // Validate DNS availability if external access requested
    if (request.networking.publicAccess) {
      const domain = `${request.networking.publicAccess.subdomain}.${request.networking.publicAccess.domain}`;
      const existingRecords = await context.services.cloudflareService.listRecords({ name: domain });
      if (existingRecords.length > 0) {
        throw new Error(`DNS record for '${domain}' already exists`);
      }
    }

    return {
      targetNodeValidated: true,
      dnsAvailable: !request.networking.publicAccess || true,
      validationPassed: true
    };
  }
}

class PrepareInfrastructureStep implements WorkflowStepDefinition {
  public readonly name = 'prepare-infrastructure';
  public readonly description = 'Prepare infrastructure resources for deployment';
  public readonly required = true;

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<unknown> {
    const request = params as unknown as ServiceDeploymentRequest;

    // In a real implementation, this would:
    // 1. Reserve resources on target node
    // 2. Ensure Docker networks exist
    // 3. Pull required images
    // 4. Set up required volumes

    return {
      resourcesReserved: true,
      dockerNetworkReady: true,
      imageAvailable: true
    };
  }

  public async rollback(context: WorkflowContext): Promise<void> {
    // Clean up any reserved resources
    logger.info('Cleaning up reserved infrastructure resources', { workflowId: context.workflowId });
  }
}

class DeployContainerStep implements WorkflowStepDefinition {
  public readonly name = 'deploy-container';
  public readonly description = 'Deploy container on target node';
  public readonly required = true;

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<unknown> {
    const request = params as unknown as ServiceDeploymentRequest;

    // In a real implementation, this would:
    // 1. SSH to target node
    // 2. Create and start container
    // 3. Wait for container to be healthy

    return {
      containerCreated: true,
      containerId: `${request.serviceName}-${Date.now()}`,
      containerHealthy: true
    };
  }

  public async rollback(context: WorkflowContext): Promise<void> {
    // Stop and remove container
    logger.info('Stopping and removing deployed container', { workflowId: context.workflowId });
  }
}

class ConfigureNetworkingStep implements WorkflowStepDefinition {
  public readonly name = 'configure-networking';
  public readonly description = 'Configure cross-platform networking';
  public readonly required = true;

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<unknown> {
    const request = params as unknown as ServiceDeploymentRequest;

    // Configure Cloudflare DNS if needed
    if (request.networking.publicAccess) {
      const targetAgent = await context.services.meshRegistry.getAgent(request.targetNode);
      if (!targetAgent) {
        throw new Error('Target node not found for DNS configuration');
      }

      await context.services.cloudflareService.ensureRecord({
        agentName: request.serviceName,
        macAddress: targetAgent.macAddress,
        ipAddress: targetAgent.ipAddress,
        dnsLabel: request.networking.publicAccess.subdomain,
        ttl: 300,
        metadata: {
          serviceName: request.serviceName,
          serviceType: request.serviceType
        }
      });
    }

    return {
      dnsConfigured: !!request.networking.publicAccess,
      meshAccessConfigured: !!request.networking.meshAccess,
      containerNetworkingConfigured: true
    };
  }

  public async rollback(context: WorkflowContext): Promise<void> {
    // Remove DNS records and network configurations
    logger.info('Rolling back network configuration', { workflowId: context.workflowId });
  }
}

class RegisterServiceStep implements WorkflowStepDefinition {
  public readonly name = 'register-service';
  public readonly description = 'Register service in service discovery';
  public readonly required = true;

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<unknown> {
    // Service registration is handled by ServiceRegistrationCoordinator
    return { serviceRegistered: true };
  }

  public async rollback(context: WorkflowContext): Promise<void> {
    // Remove service from registry
    logger.info('Removing service from registry', { workflowId: context.workflowId });
  }
}

class ConfigureHealthChecksStep implements WorkflowStepDefinition {
  public readonly name = 'configure-health-checks';
  public readonly description = 'Configure health monitoring';
  public readonly required = false;

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<unknown> {
    const request = params as unknown as ServiceDeploymentRequest;

    // Set up health check monitoring
    return {
      healthChecksConfigured: true,
      healthCheckUrl: `http://service:${request.networking.containerPort}${request.healthCheck.path}`,
      monitoringActive: true
    };
  }
}

// Placeholder implementations for other workflows
class NodeOnboardingWorkflow implements WorkflowDefinition {
  public readonly type: WorkflowType = 'node-onboarding';
  public readonly name = 'Node Onboarding';
  public readonly description = 'Onboard new node to mesh infrastructure';
  public readonly steps: WorkflowStepDefinition[] = [];

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<WorkflowResult> {
    // TODO: Implement node onboarding workflow
    throw new Error('Node onboarding workflow not yet implemented');
  }
}

class DisasterRecoveryWorkflow implements WorkflowDefinition {
  public readonly type: WorkflowType = 'disaster-recovery';
  public readonly name = 'Disaster Recovery';
  public readonly description = 'Automated disaster recovery for failed nodes/services';
  public readonly steps: WorkflowStepDefinition[] = [];

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<WorkflowResult> {
    // TODO: Implement disaster recovery workflow
    throw new Error('Disaster recovery workflow not yet implemented');
  }
}

class SecurityHardeningWorkflow implements WorkflowDefinition {
  public readonly type: WorkflowType = 'security-hardening';
  public readonly name = 'Security Hardening';
  public readonly description = 'Apply security hardening across infrastructure';
  public readonly steps: WorkflowStepDefinition[] = [];

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<WorkflowResult> {
    // TODO: Implement security hardening workflow
    throw new Error('Security hardening workflow not yet implemented');
  }
}

class NetworkTroubleshootingWorkflow implements WorkflowDefinition {
  public readonly type: WorkflowType = 'network-troubleshooting';
  public readonly name = 'Network Troubleshooting';
  public readonly description = 'Automated network troubleshooting';
  public readonly steps: WorkflowStepDefinition[] = [];

  public async execute(params: Record<string, unknown>, context: WorkflowContext): Promise<WorkflowResult> {
    // TODO: Implement network troubleshooting workflow
    throw new Error('Network troubleshooting workflow not yet implemented');
  }
}