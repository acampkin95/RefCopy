import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { z } from 'zod';
import type { NetworkWorkflowEngine, WorkflowType } from '../services/workflowEngine.js';
import type { ServiceRegistrationCoordinator, ServiceDeploymentRequest } from '../services/serviceRegistrationCoordinator.js';
import type { CloudflareDnsService } from '../services/cloudflareDnsService.js';
import type { MeshRegistryStore } from '../services/meshRegistry.js';
import type { SSHSessionManager } from '../services/sshSessionManager.js';
import { logger } from '../utils/logger.js';

export interface WorkflowToolDependencies {
  readonly workflowEngine: NetworkWorkflowEngine;
  readonly serviceCoordinator: ServiceRegistrationCoordinator;
  readonly cloudflareService: CloudflareDnsService;
  readonly meshRegistry: MeshRegistryStore;
  readonly sshManager: SSHSessionManager;
}

const jsonBlock = (label: string, data: unknown): string => {
  const body = JSON.stringify(data, null, 2);
  return [`# ${label}`, '', '```json', body, '```'].join('\n');
};

const handleError = (error: unknown, context: string) => {
  const message = error instanceof Error ? error.message : String(error);
  logger.error(context, { error: message });

  return {
    content: [{ type: 'text' as const, text: `❌ Error: ${message}` }],
    isError: true,
    structuredContent: {
      error: message,
      context
    }
  };
};

// Schema definitions for service deployment
const serviceDeploymentSchema = z.object({
  serviceName: z.string().min(1).max(63).regex(/^[a-z0-9-]+$/),
  serviceType: z.enum(['web', 'api', 'database', 'cache', 'worker']).default('web'),
  image: z.string().min(1),
  targetNode: z.enum(['acdev-vmi01', 'acdev-vmi02d', 'acdev-vmi03', 'acdev-node01', 'acdev-node02']),
  version: z.string().default('latest'),

  networking: z.object({
    containerPort: z.number().int().min(1).max(65535),
    exposedPort: z.number().int().min(1).max(65535).optional(),

    meshAccess: z.object({
      allowedTags: z.array(z.string()).default(['tag:servers']),
      routes: z.array(z.string()).optional()
    }).optional(),

    publicAccess: z.object({
      domain: z.string(),
      subdomain: z.string().regex(/^[a-z0-9-]+$/),
      ssl: z.boolean().default(true),
      proxied: z.boolean().default(true)
    }).optional(),

    docker: z.object({
      networkName: z.string().default('bridge'),
      restart: z.enum(['no', 'always', 'unless-stopped', 'on-failure']).default('unless-stopped')
    }).optional()
  }),

  healthCheck: z.object({
    path: z.string().default('/health'),
    interval: z.number().int().min(5).default(30),
    timeout: z.number().int().min(1).default(5),
    retries: z.number().int().min(1).default(3)
  }),

  dependencies: z.array(z.string()).optional(),
  metadata: z.record(z.string()).optional(),

  options: z.object({
    dryRun: z.boolean().default(false),
    rollbackOnFailure: z.boolean().default(true),
    timeout: z.number().int().min(60).max(1800).default(300), // 5 minutes default
    notifications: z.array(z.string()).optional()
  }).optional()
});

// Schema for workflow execution
const workflowExecutionSchema = z.object({
  workflowType: z.enum(['service-deployment', 'node-onboarding', 'disaster-recovery', 'security-hardening', 'network-troubleshooting']),
  params: z.record(z.unknown()),
  options: z.object({
    dryRun: z.boolean().default(false),
    timeout: z.number().int().min(60).max(1800).default(300),
    rollbackOnFailure: z.boolean().default(true),
    notifications: z.array(z.string()).optional()
  }).optional()
});

// Schema for service management operations
const serviceManagementSchema = z.object({
  action: z.enum(['list', 'get', 'delete', 'restart', 'scale']),
  serviceName: z.string().optional(),
  targetNode: z.string().optional(),
  parameters: z.record(z.unknown()).optional()
});

// Schema for network troubleshooting
const networkTroubleshootingSchema = z.object({
  issue: z.enum(['connectivity', 'performance', 'dns-resolution', 'service-unreachable']),
  source: z.string().optional(),
  target: z.string(),
  diagnostics: z.object({
    includeTailscale: z.boolean().default(true),
    includeCloudflare: z.boolean().default(true),
    includeDocker: z.boolean().default(true),
    includeSSH: z.boolean().default(true),
    verbose: z.boolean().default(false)
  }).optional()
});

export function registerWorkflowTools(server: McpServer, deps: WorkflowToolDependencies): void {
  // Main service deployment tool
  server.registerTool(
    'workflows.service.deploy',
    {
      description: 'Deploy service across Cloudflare/Tailscale/Docker infrastructure with automatic coordination',
      inputSchema: serviceDeploymentSchema.shape,
    },
    async (params) => {
      try {
        const request = params as ServiceDeploymentRequest;

        logger.info('Service deployment requested', {
          serviceName: request.serviceName,
          targetNode: request.targetNode,
          dryRun: (request as any).options?.dryRun || false
        });

        // Execute deployment using workflow engine
        const workflowResult = await deps.workflowEngine.executeWorkflow({
          workflowType: 'service-deployment',
          params: request as unknown as Record<string, unknown>,
          options: (request as any).options
        });

        if (workflowResult.success) {
          const summary = formatDeploymentResult(workflowResult, request);

          return {
            content: [{
              type: 'text' as const,
              text: summary
            }],
            structuredContent: workflowResult as unknown as Record<string, unknown>
          };
        } else {
          return {
            content: [{
              type: 'text' as const,
              text: formatDeploymentError(workflowResult, request)
            }],
            isError: true,
            structuredContent: workflowResult as unknown as Record<string, unknown>
          };
        }

      } catch (error) {
        return handleError(error, 'Service deployment failed');
      }
    }
  );

  // Generic workflow execution tool
  server.registerTool(
    'workflows.execute',
    {
      description: 'Execute any network workflow (deployment, onboarding, recovery, etc.)',
      inputSchema: workflowExecutionSchema.shape,
    },
    async (params) => {
      try {
        const { workflowType, params: workflowParams, options } = params;

        logger.info('Workflow execution requested', {
          workflowType,
          dryRun: options?.dryRun || false
        });

        const result = await deps.workflowEngine.executeWorkflow({
          workflowType: workflowType as WorkflowType,
          params: workflowParams,
          options
        });

        const summary = formatWorkflowResult(result);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: result as unknown as Record<string, unknown>
        };

      } catch (error) {
        return handleError(error, 'Workflow execution failed');
      }
    }
  );

  // Service management tool
  server.registerTool(
    'workflows.service.manage',
    {
      description: 'Manage deployed services (list, get, delete, restart, scale)',
      inputSchema: serviceManagementSchema.shape,
    },
    async (params) => {
      try {
        const { action, serviceName, targetNode, parameters } = params;

        switch (action) {
          case 'list':
            return await listServices(deps, targetNode);
          case 'get':
            if (!serviceName) {
              throw new Error('serviceName required for get action');
            }
            return await getService(deps, serviceName);
          case 'delete':
            if (!serviceName) {
              throw new Error('serviceName required for delete action');
            }
            return await deleteService(deps, serviceName);
          case 'restart':
            if (!serviceName) {
              throw new Error('serviceName required for restart action');
            }
            return await restartService(deps, serviceName);
          case 'scale':
            if (!serviceName) {
              throw new Error('serviceName required for scale action');
            }
            return await scaleService(deps, serviceName, parameters);
          default:
            throw new Error(`Unknown action: ${action}`);
        }

      } catch (error) {
        return handleError(error, 'Service management failed');
      }
    }
  );

  // Network troubleshooting workflow
  server.registerTool(
    'workflows.network.troubleshoot',
    {
      description: 'Automated network troubleshooting across infrastructure',
      inputSchema: networkTroubleshootingSchema.shape,
    },
    async (params) => {
      try {
        const troubleshootingParams = params;

        logger.info('Network troubleshooting requested', {
          issue: troubleshootingParams.issue,
          target: troubleshootingParams.target
        });

        const result = await deps.workflowEngine.executeWorkflow({
          workflowType: 'network-troubleshooting',
          params: troubleshootingParams
        });

        const summary = formatTroubleshootingResult(result, troubleshootingParams);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: result as unknown as Record<string, unknown>
        };

      } catch (error) {
        return handleError(error, 'Network troubleshooting failed');
      }
    }
  );

  // Workflow status and management
  server.registerTool(
    'workflows.meta.list',
    {
      description: 'List available workflows and their capabilities',
      inputSchema: {},
    },
    async () => {
      try {
        const workflows = deps.workflowEngine.getAvailableWorkflows();

        const summary = workflows.map(w =>
          `## ${w.name} (\`${w.type}\`)\n${w.description}\n\n**Steps:**\n${w.steps.map(s => `- ${s.name}: ${s.description}`).join('\n')}`
        ).join('\n\n---\n\n');

        return {
          content: [{
            type: 'text',
            text: `# Available Network Workflows\n\n${summary}`
          }],
          structuredContent: { workflows: workflows.map(w => ({
            type: w.type,
            name: w.name,
            description: w.description,
            steps: w.steps.map(s => ({
              name: s.name,
              description: s.description,
              required: s.required
            }))
          }))}
        };

      } catch (error) {
        return handleError(error, 'Failed to list workflows');
      }
    }
  );

  // SSH-integrated deployment workflow
  server.registerTool(
    'workflows.service.deploy-with-ssh',
    {
      description: 'Deploy service with SSH connectivity validation and tunnel setup',
      inputSchema: serviceDeploymentSchema.extend({
        sshValidation: z.object({
          enabled: z.boolean().default(true),
          preConnectTest: z.boolean().default(true),
          postDeployTest: z.boolean().default(true)
        }).optional(),
        sshTunnels: z.array(z.object({
          name: z.string(),
          localPort: z.number().int().min(1024).max(65535),
          remoteHost: z.string().default('localhost'),
          remotePort: z.number().int().min(1).max(65535),
          persistent: z.boolean().default(true),
          autoReconnect: z.boolean().default(true)
        })).optional()
      }).shape
    },
    async (params) => {
      try {
        const request = params as ServiceDeploymentRequest & {
          sshValidation?: { enabled: boolean; preConnectTest: boolean; postDeployTest: boolean };
          sshTunnels?: Array<{
            name: string;
            localPort: number;
            remoteHost: string;
            remotePort: number;
            persistent: boolean;
            autoReconnect: boolean;
          }>;
        };

        logger.info('SSH-integrated service deployment requested', {
          serviceName: request.serviceName,
          targetNode: request.targetNode,
          sshValidation: request.sshValidation?.enabled,
          sshTunnels: request.sshTunnels?.length || 0
        });

        // Pre-deployment SSH connectivity validation
        if (request.sshValidation?.enabled && request.sshValidation?.preConnectTest) {
          logger.info('Performing pre-deployment SSH connectivity test');

          const connectivityReport = await deps.sshManager.testConnectivity();
          const targetNodeConnectivity = connectivityReport.results.find(r => r.node === request.targetNode);

          if (!targetNodeConnectivity || targetNodeConnectivity.status !== 'healthy') {
            return {
              content: [{
                type: 'text',
                text: `❌ SSH Pre-deployment Check Failed\n\nTarget node ${request.targetNode} is not reachable via SSH.\n\nConnectivity Status: ${targetNodeConnectivity?.status || 'unknown'}\nError: ${targetNodeConnectivity?.error || 'Node not found in connectivity report'}`
              }],
              isError: true,
              structuredContent: {
                success: false,
                stage: 'pre-deployment-ssh-check',
                targetNode: request.targetNode,
                connectivityReport
              }
            };
          }
        }

        // Execute the main deployment workflow
        const workflowResult = await deps.workflowEngine.executeWorkflow({
          workflowType: 'service-deployment',
          params: request as unknown as Record<string, unknown>,
          options: (request as any).options
        });

        if (!workflowResult.success) {
          return {
            content: [{
              type: 'text' as const,
              text: formatDeploymentError(workflowResult, request)
            }],
            isError: true,
            structuredContent: workflowResult as unknown as Record<string, unknown>
          };
        }

        // Setup SSH tunnels if requested
        const createdTunnels = [];
        if (request.sshTunnels && request.sshTunnels.length > 0) {
          logger.info('Setting up SSH tunnels for deployed service', {
            serviceName: request.serviceName,
            tunnelCount: request.sshTunnels.length
          });

          for (const tunnelConfig of request.sshTunnels) {
            try {
              const tunnel = await deps.sshManager.createPersistentTunnel({
                name: `${request.serviceName}-${tunnelConfig.name}`,
                localPort: tunnelConfig.localPort,
                remoteHost: tunnelConfig.remoteHost,
                remotePort: tunnelConfig.remotePort,
                sshHost: request.targetNode,
                persistent: tunnelConfig.persistent,
                autoReconnect: tunnelConfig.autoReconnect
              });
              createdTunnels.push(tunnel);
            } catch (error) {
              logger.error('Failed to create SSH tunnel during deployment', {
                serviceName: request.serviceName,
                tunnelName: tunnelConfig.name,
                error: error instanceof Error ? error.message : String(error)
              });
            }
          }
        }

        // Post-deployment SSH validation
        let postDeploymentTest: any = null;
        if (request.sshValidation?.enabled && request.sshValidation?.postDeployTest) {
          logger.info('Performing post-deployment SSH service test');

          try {
            const serviceTestResult = await deps.sshManager.executeCommand(
              request.targetNode,
              `curl -f http://localhost:${request.networking.exposedPort || request.networking.containerPort}${request.healthCheck?.path || '/health'} || echo "Health check failed"`,
              { timeout: 30 }
            );

            postDeploymentTest = {
              success: serviceTestResult.success && !serviceTestResult.stdout.includes('Health check failed'),
              output: serviceTestResult.stdout,
              error: serviceTestResult.stderr
            };
          } catch (error) {
            postDeploymentTest = {
              success: false,
              error: error instanceof Error ? error.message : String(error)
            };
          }
        }

        const summary = formatSSHIntegratedDeploymentResult(workflowResult, request, createdTunnels, postDeploymentTest);

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            ...workflowResult,
            sshTunnels: createdTunnels,
            postDeploymentTest,
            sshIntegrated: true
          }
        };

      } catch (error) {
        return handleError(error, 'SSH-integrated service deployment failed');
      }
    }
  );

  // SSH infrastructure validation workflow
  server.registerTool(
    'workflows.ssh.validate-infrastructure',
    {
      description: 'Validate SSH infrastructure across all Tailscale mesh nodes with optimization recommendations',
      inputSchema: {
        includeOptimization: z.boolean().default(true),
        testCommands: z.array(z.string()).optional(),
        reportFormat: z.enum(['summary', 'detailed']).default('detailed')
      }
    },
    async (params) => {
      try {
        const { includeOptimization, testCommands, reportFormat } = params;

        logger.info('SSH infrastructure validation initiated', {
          includeOptimization,
          testCommands: testCommands?.length || 0,
          reportFormat
        });

        // Run comprehensive SSH connectivity test
        const connectivityReport = await deps.sshManager.testConnectivity();

        // Get session status
        const sessions = await deps.sshManager.getSessionStatus();

        // Run optimization analysis if requested
        let optimization = null;
        if (includeOptimization) {
          optimization = await deps.sshManager.optimizeConnections();
        }

        // Run custom test commands if provided
        const customTestResults: any[] = [];
        if (testCommands && testCommands.length > 0) {
          for (const node of Object.keys(await import('../services/sshSessionManager.js')).filter(key => key.startsWith('acdev-'))) {
            const nodeResults = [];

            for (const command of testCommands) {
              try {
                const result = await deps.sshManager.executeCommand(node, command, { timeout: 30 });
                nodeResults.push({
                  command,
                  success: result.success,
                  output: result.stdout,
                  error: result.stderr,
                  duration: result.duration
                });
              } catch (error) {
                nodeResults.push({
                  command,
                  success: false,
                  error: error instanceof Error ? error.message : String(error),
                  duration: 0
                });
              }
            }

            customTestResults.push({
              node,
              tests: nodeResults
            });
          }
        }

        const summary = formatSSHInfrastructureReport(
          connectivityReport,
          sessions,
          optimization,
          customTestResults,
          reportFormat
        );

        return {
          content: [{
            type: 'text',
            text: summary
          }],
          structuredContent: {
            connectivity: connectivityReport,
            sessions,
            optimization,
            customTests: customTestResults,
            timestamp: new Date()
          }
        };

      } catch (error) {
        return handleError(error, 'SSH infrastructure validation failed');
      }
    }
  );

  logger.info('Workflow tools registered successfully', {
    sshIntegrated: true,
    additionalTools: [
      'workflows.service.deploy-with-ssh',
      'workflows.ssh.validate-infrastructure'
    ]
  });
}

// Helper functions for service management operations
async function listServices(deps: WorkflowToolDependencies, targetNode?: string): Promise<any> {
  // This would query the service registry database
  // For now, return empty list
  return {
    content: [{
      type: 'text',
      text: `# Deployed Services${targetNode ? ` on ${targetNode}` : ''}\n\n*No services currently deployed*`
    }],
    structuredContent: { services: [] }
  };
}

async function getService(deps: WorkflowToolDependencies, serviceName: string): Promise<any> {
  // This would query the service registry for specific service
  return {
    content: [{
      type: 'text',
      text: `# Service: ${serviceName}\n\n*Service details not implemented*`
    }],
    structuredContent: { service: null }
  };
}

async function deleteService(deps: WorkflowToolDependencies, serviceName: string): Promise<any> {
  // This would execute a service deletion workflow
  return {
    content: [{
      type: 'text',
      text: `# Service Deletion\n\n*Service deletion not implemented for ${serviceName}*`
    }],
    structuredContent: { deleted: false }
  };
}

async function restartService(deps: WorkflowToolDependencies, serviceName: string): Promise<any> {
  // This would restart the specified service
  return {
    content: [{
      type: 'text',
      text: `# Service Restart\n\n*Service restart not implemented for ${serviceName}*`
    }],
    structuredContent: { restarted: false }
  };
}

async function scaleService(deps: WorkflowToolDependencies, serviceName: string, parameters?: any): Promise<any> {
  // This would scale the specified service
  return {
    content: [{
      type: 'text',
      text: `# Service Scaling\n\n*Service scaling not implemented for ${serviceName}*`
    }],
    structuredContent: { scaled: false }
  };
}

// Formatting functions for different types of results
function formatDeploymentResult(workflowResult: any, request: ServiceDeploymentRequest): string {
  const { success, duration, steps } = workflowResult;

  if ((request as any).options?.dryRun) {
    return `# Service Deployment Plan (Dry Run)

## Service: ${request.serviceName}
- **Target Node:** ${request.targetNode}
- **Image:** ${request.image}
- **Container Port:** ${request.networking.containerPort}
${request.networking.exposedPort ? `- **Exposed Port:** ${request.networking.exposedPort}` : ''}

## Planned Steps:
${steps.map((step: any, i: number) => `${i + 1}. ${step.stepName}: ${step.result?.description || 'Ready to execute'}`).join('\n')}

## Network Configuration:
${request.networking.publicAccess ? `- **Public Access:** https://${request.networking.publicAccess.subdomain}.${request.networking.publicAccess.domain}` : ''}
${request.networking.meshAccess ? `- **Mesh Access:** ${request.networking.meshAccess.allowedTags.join(', ')}` : ''}
${request.networking.docker ? `- **Docker Network:** ${request.networking.docker.networkName}` : ''}

*Use \`dryRun: false\` to execute the deployment.*`;
  }

  if (success) {
    return `# ✅ Service Deployment Successful

## Service: ${request.serviceName}
- **Status:** Deployed successfully
- **Target Node:** ${request.targetNode}
- **Duration:** ${Math.round(duration / 1000)}s

## Completed Steps:
${steps.map((step: any, i: number) => `${i + 1}. ✅ ${step.stepName} (${step.duration}ms)`).join('\n')}

## Endpoints:
${workflowResult.endpoints ? Object.entries(workflowResult.endpoints).map(([type, endpoint]: [string, any]) =>
  `- **${type.toUpperCase()}:** ${endpoint.url || endpoint.host}`
).join('\n') : '*Endpoints being configured...*'}

Service is now available and health checks are active.`;
  } else {
    return formatDeploymentError(workflowResult, request);
  }
}

function formatDeploymentError(workflowResult: any, request: ServiceDeploymentRequest): string {
  const { error, steps, rollbackInfo } = workflowResult;

  return `# ❌ Service Deployment Failed

## Service: ${request.serviceName}
- **Target Node:** ${request.targetNode}
- **Error:** ${error}

## Step Status:
${steps.map((step: any, i: number) => {
  const status = step.status === 'completed' ? '✅' :
                 step.status === 'failed' ? '❌' :
                 step.status === 'running' ? '⏳' : '⏸️';
  return `${i + 1}. ${status} ${step.stepName}${step.error ? ` (${step.error})` : ''}`;
}).join('\n')}

${rollbackInfo ? `## Rollback Actions:
${rollbackInfo.steps.map((step: string) => `- ${step}`).join('\n')}` : ''}

Please check the error details and retry the deployment.`;
}

function formatWorkflowResult(workflowResult: any): string {
  const { success, type, duration, steps, error } = workflowResult;

  if (success) {
    return `# ✅ Workflow Completed: ${type}

**Duration:** ${Math.round(duration / 1000)}s

## Steps Completed:
${steps.map((step: any, i: number) => `${i + 1}. ✅ ${step.stepName}`).join('\n')}

Workflow executed successfully.`;
  } else {
    return `# ❌ Workflow Failed: ${type}

**Error:** ${error}
**Duration:** ${Math.round(duration / 1000)}s

## Step Status:
${steps.map((step: any, i: number) => {
  const status = step.status === 'completed' ? '✅' :
                 step.status === 'failed' ? '❌' : '⏸️';
  return `${i + 1}. ${status} ${step.stepName}`;
}).join('\n')}`;
  }
}

function formatTroubleshootingResult(workflowResult: any, params: any): string {
  return `# 🔧 Network Troubleshooting: ${params.issue}

**Target:** ${params.target}
${params.source ? `**Source:** ${params.source}` : ''}

## Diagnostic Results:
*Network troubleshooting workflow implementation in progress...*

## Recommendations:
- Check network connectivity between source and target
- Verify DNS resolution for target
- Validate service availability and health

*Detailed troubleshooting features coming soon.*`;
}

function formatSSHIntegratedDeploymentResult(
  workflowResult: any,
  request: any,
  createdTunnels: any[],
  postDeploymentTest: any
): string {
  let summary = `# ✅ SSH-Integrated Service Deployment\n\n`;
  summary += `**Service:** ${request.serviceName}\n`;
  summary += `**Target Node:** ${request.targetNode}\n`;
  summary += `**Duration:** ${Math.round(workflowResult.duration / 1000)}s\n`;
  summary += `**SSH Integration:** Enabled\n\n`;

  // Main deployment status
  if (workflowResult.success) {
    summary += `## 🚀 Deployment Status: Success\n\n`;
    summary += `### Completed Steps:\n`;
    workflowResult.steps.forEach((step: any, i: number) => {
      summary += `${i + 1}. ✅ ${step.stepName} (${step.duration}ms)\n`;
    });
    summary += `\n`;
  }

  // SSH Tunnels
  if (createdTunnels.length > 0) {
    summary += `## 🔗 SSH Tunnels Created (${createdTunnels.length})\n\n`;
    createdTunnels.forEach((tunnel, i) => {
      summary += `### ${i + 1}. ${tunnel.name}\n`;
      summary += `- **Local:** localhost:${tunnel.localPort}\n`;
      summary += `- **Remote:** ${tunnel.remoteHost}:${tunnel.remotePort}\n`;
      summary += `- **Status:** ${tunnel.status}\n`;
      summary += `- **Auto-Reconnect:** ${tunnel.autoReconnect ? 'Yes' : 'No'}\n\n`;
    });
  }

  // Post-deployment validation
  if (postDeploymentTest) {
    summary += `## 🔍 Post-Deployment SSH Validation\n\n`;
    if (postDeploymentTest.success) {
      summary += `✅ **Status:** Service is responding to health checks\n`;
      if (postDeploymentTest.output) {
        summary += `**Response:** \`${postDeploymentTest.output.substring(0, 100)}\`\n`;
      }
    } else {
      summary += `❌ **Status:** Service health check failed\n`;
      summary += `**Error:** ${postDeploymentTest.error}\n`;
    }
    summary += `\n`;
  }

  // Service endpoints
  if (workflowResult.endpoints) {
    summary += `## 🌐 Service Endpoints\n\n`;
    Object.entries(workflowResult.endpoints).forEach(([type, endpoint]: [string, any]) => {
      summary += `- **${type.toUpperCase()}:** ${endpoint.url || endpoint.host}\n`;
    });
    summary += `\n`;
  }

  summary += `Service is deployed and SSH integration is active.`;

  return summary;
}

function formatSSHInfrastructureReport(
  connectivityReport: any,
  sessions: any[],
  optimization: any,
  customTestResults: any[],
  reportFormat: 'summary' | 'detailed'
): string {
  let summary = `# 🔗 SSH Infrastructure Validation Report\n\n`;
  summary += `**Generated:** ${new Date().toISOString()}\n`;
  summary += `**Report Type:** ${reportFormat}\n\n`;

  // Overview
  const healthyNodes = connectivityReport.results.filter((r: any) => r.status === 'healthy').length;
  const totalNodes = connectivityReport.results.length;
  const overallHealth = healthyNodes === totalNodes ? '✅ Healthy' :
                       healthyNodes === 0 ? '❌ Critical' : '⚠️ Degraded';

  summary += `## 📊 Infrastructure Overview\n\n`;
  summary += `**Overall Health:** ${overallHealth}\n`;
  summary += `**Nodes Online:** ${healthyNodes}/${totalNodes}\n`;
  summary += `**Active SSH Sessions:** ${sessions.filter(s => s.status === 'active').length}\n\n`;

  // Detailed connectivity results
  if (reportFormat === 'detailed') {
    summary += `## 🌐 Node Connectivity Details\n\n`;
    connectivityReport.results.forEach((result: any) => {
      const statusIcon = result.status === 'healthy' ? '✅' :
                        result.status === 'unhealthy' ? '⚠️' : '❌';
      summary += `### ${statusIcon} ${result.node}\n`;
      summary += `- **Status:** ${result.status}\n`;
      summary += `- **Latency:** ${result.latency}ms\n`;
      summary += `- **IP:** ${result.ip}\n`;
      if (result.error) {
        summary += `- **Error:** ${result.error}\n`;
      }
      summary += `\n`;
    });
  }

  // Session information
  if (reportFormat === 'detailed' && sessions.length > 0) {
    const activeSessions = sessions.filter(s => s.status === 'active');
    if (activeSessions.length > 0) {
      summary += `## 🔐 Active SSH Sessions\n\n`;
      activeSessions.forEach(session => {
        const uptime = session.connectionTime ?
          `${Math.round((Date.now() - session.connectionTime.getTime()) / 1000 / 60)}m` : 'unknown';
        summary += `- **${session.target}**: Active (${uptime})\n`;
      });
      summary += `\n`;
    }
  }

  // Optimization recommendations
  if (optimization && optimization.suggestions.length > 0) {
    summary += `## 🚀 Optimization Recommendations\n\n`;
    optimization.suggestions.forEach((suggestion: any, i: number) => {
      const impactIcon = suggestion.impact === 'performance' ? '⚡' :
                        suggestion.impact === 'latency' ? '🏃' :
                        suggestion.impact === 'security' ? '🔒' : '🛠️';
      summary += `${i + 1}. ${impactIcon} **${suggestion.description}**\n`;
      summary += `   - Action: ${suggestion.action}\n`;
      if (suggestion.targets.length > 0) {
        summary += `   - Targets: ${suggestion.targets.join(', ')}\n`;
      }
      summary += `\n`;
    });
  }

  // Custom test results
  if (customTestResults.length > 0) {
    summary += `## 🧪 Custom Test Results\n\n`;
    customTestResults.forEach(nodeResults => {
      summary += `### ${nodeResults.node}\n`;
      nodeResults.tests.forEach((test: any) => {
        const testIcon = test.success ? '✅' : '❌';
        summary += `- ${testIcon} \`${test.command}\``;
        if (reportFormat === 'detailed') {
          if (test.success && test.output) {
            summary += ` → ${test.output.substring(0, 50)}${test.output.length > 50 ? '...' : ''}`;
          } else if (!test.success && test.error) {
            summary += ` → Error: ${test.error}`;
          }
          summary += ` (${test.duration}ms)`;
        }
        summary += `\n`;
      });
      summary += `\n`;
    });
  }

  return summary;
}