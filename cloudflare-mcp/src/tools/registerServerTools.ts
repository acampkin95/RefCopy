/**
 * Server Management MCP Tools
 * Comprehensive PostgreSQL, Redis, Keycloak, and system management
 */

import { z } from 'zod';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import type { PostgresManagerService } from '../services/postgresManager.js';
import type { RedisManagerService } from '../services/redisManager.js';
import type { KeycloakManagerService } from '../services/keycloakManager.js';
import { logger } from '../utils/logger.js';

// Dependencies interface
export interface ServerToolDependencies {
  readonly postgresManager?: PostgresManagerService;
  readonly redisManager?: RedisManagerService;
  readonly keycloakManager?: KeycloakManagerService;
}

// Constants for configuration
const MAX_SESSIONS_DISPLAY = 10;
const MAX_DATABASE_NAME_LENGTH = 63;
const MAX_DESTINATION_PATH_LENGTH = 255;

// Database name validation regex (PostgreSQL identifier rules)
const DATABASE_NAME_REGEX = /^[a-zA-Z_][a-zA-Z0-9_]*$/;
const TABLE_NAME_REGEX = /^[a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)?$/;

/**
 * Centralized error handler for MCP tools
 * @param error - The error that occurred
 * @param context - Description of the operation that failed
 * @param additionalData - Additional context data for logging
 * @returns Standardized error response
 */
function handleToolError(error: unknown, context: string, additionalData?: Record<string, unknown>) {
  const errorMsg = error instanceof Error ? error.message : String(error);
  const errorId = `err_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;

  logger.error(`Tool error: ${context}`, {
    errorId,
    error: errorMsg,
    stack: error instanceof Error ? error.stack : undefined,
    timestamp: new Date().toISOString(),
    ...additionalData
  });

  return {
    content: [{
      type: 'text' as const,
      text: `❌ **${context} failed**\n\nError ID: ${errorId}\nError: ${errorMsg}`
    }],
    isError: true,
    _meta: { errorId, timestamp: new Date().toISOString() }
  };
}

// Formatters for consistent output display
function formatConnectionStats(stats: any): string {
  return `📊 **PostgreSQL Connection Statistics**

**Overview**
• Total Connections: ${stats.total}
• Active: ${stats.active} 🟢
• Idle: ${stats.idle} 🟡
• Waiting: ${stats.waiting} 🟠

**Connections by State**
${Object.entries(stats.byState)
  .map(([state, count]) => `• ${state}: ${count}`)
  .join('\n')}`;
}

function formatReplicationMetrics(metrics: any): string {
  if (!metrics.isReplica) {
    return `🔄 **PostgreSQL Replication Status**

**Primary Database**
• Role: Primary (not a replica)
• Replication: Available for streaming`;
  }

  return `🔄 **PostgreSQL Replication Metrics**

**Replica Status**
• Role: Replica
• State: ${metrics.replicationState || 'Unknown'}
• Primary Host: ${metrics.primaryHost || 'Unknown'}

**Lag Metrics**
• Lag (Bytes): ${metrics.lagBytes ? (metrics.lagBytes / 1024 / 1024).toFixed(2) + 'MB' : 'N/A'}
• Lag (Seconds): ${metrics.lagSeconds || 'N/A'}s

**WAL Status**
• Last Receive: ${metrics.lastWalReceive || 'N/A'}
• Last Replay: ${metrics.lastWalReplay || 'N/A'}`;
}

function formatRedisInfo(info: any): string {
  return `🔑 **Redis Server Information**

**Server**
• Version: ${info.server?.redis_version || 'Unknown'}
• Mode: ${info.server?.redis_mode || 'Unknown'}
• Uptime: ${info.server?.uptime_in_days || '0'} days

**Memory**
• Used: ${info.memory?.used_memory_human || 'N/A'}
• Peak: ${info.memory?.used_memory_peak_human || 'N/A'}
• Fragmentation: ${info.memory?.mem_fragmentation_ratio || 'N/A'}

**Clients**
• Connected: ${info.clients?.connected_clients || 0}
• Blocked: ${info.clients?.blocked_clients || 0}

**Stats**
• Total Connections: ${info.stats?.total_connections_received || 0}
• Commands Processed: ${info.stats?.total_commands_processed || 0}
• Keyspace Hits: ${info.stats?.keyspace_hits || 0}
• Keyspace Misses: ${info.stats?.keyspace_misses || 0}`;
}

function formatKeycloakRealm(realm: any): string {
  return `🔐 **Keycloak Realm: ${realm.name}**

**Status**
• Enabled: ${realm.enabled ? '✅' : '❌'}
• Users: ${realm.userCount || 0}
• Clients: ${realm.clientCount || 0}
• Roles: ${realm.roleCount || 0}

**Settings**
• Registration Allowed: ${realm.registrationAllowed ? '✅' : '❌'}
• Password Policy: ${realm.passwordPolicy ? '✅' : '❌'}
• Email Verification: ${realm.verifyEmail ? '✅' : '❌'}
• Remember Me: ${realm.rememberMe ? '✅' : '❌'}

**Security**
• SSL Required: ${realm.sslRequired || 'N/A'}
• Brute Force Protection: ${realm.bruteForceProtected ? '✅' : '❌'}`;
}

/**
 * Register all Server Management MCP Tools
 */
export function registerServerTools(server: McpServer, deps: ServerToolDependencies): void {
  logger.info('Registering Server Management MCP tools');

  // ===== POSTGRESQL MANAGEMENT TOOLS =====

  if (deps.postgresManager) {
    // 1. PostgreSQL Connection Status
    server.registerTool('postgres.connection.status', {
      description: '📊 Get PostgreSQL connection statistics and active sessions',
      inputSchema: z.object({})
    }, async (params) => {
      if (!deps.postgresManager) {
        return {
          content: [{
            type: 'text' as const,
            text: `❌ **PostgreSQL manager not available**\n\nThe PostgreSQL service is not initialized or configured.`
          }],
          isError: true
        };
      }

      try {
        const stats = await deps.postgresManager.getActiveConnections();

        return {
          content: [{
            type: 'text' as const,
            text: formatConnectionStats(stats)
          }],
          structuredContent: stats as unknown as Record<string, unknown>
        };
      } catch (error) {
        return handleToolError(error, 'PostgreSQL connection status', {
          operation: 'getActiveConnections'
        });
      }
    });

    // 2. PostgreSQL Replication Lag
    server.registerTool('postgres.replication.lag', {
      description: '🔄 Monitor PostgreSQL replication lag and streaming status',
      inputSchema: z.object({})
    }, async (params) => {
      if (!deps.postgresManager) {
        return {
          content: [{
            type: 'text' as const,
            text: `❌ **PostgreSQL manager not available**\n\nThe PostgreSQL service is not initialized or configured.`
          }],
          isError: true
        };
      }

      try {
        const metrics = await deps.postgresManager.getReplicationLag();

        return {
          content: [{
            type: 'text' as const,
            text: formatReplicationMetrics(metrics)
          }],
          structuredContent: metrics as unknown as Record<string, unknown>
        };
      } catch (error) {
        const errorMsg = error instanceof Error ? error.message : String(error);
        logger.error('PostgreSQL replication lag check failed', { error: errorMsg });

        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Failed to get PostgreSQL replication metrics**\n\nError: ${errorMsg}`
          }],
          isError: true
        };
      }
    });

    // 3. PostgreSQL Vacuum Operation
    server.registerTool('postgres.vacuum.analyze', {
      description: '🧹 Run VACUUM ANALYZE on PostgreSQL database to optimize performance',
      inputSchema: z.object({
        database: z.string()
          .min(1, 'Database name is required')
          .max(MAX_DATABASE_NAME_LENGTH, `Database name must be ${MAX_DATABASE_NAME_LENGTH} characters or less`)
          .regex(DATABASE_NAME_REGEX, 'Database name must be a valid PostgreSQL identifier')
          .describe('Database name to vacuum'),
        tables: z.array(z.string()
          .regex(TABLE_NAME_REGEX, 'Table name must be a valid PostgreSQL identifier')
        ).optional().describe('Specific tables to vacuum (optional)')
      })
    }, async (params) => {
      if (!deps.postgresManager) {
        return {
          content: [{
            type: 'text' as const,
            text: `❌ **PostgreSQL manager not available**\n\nThe PostgreSQL service is not initialized or configured.`
          }],
          isError: true
        };
      }

      try {
        const result = await deps.postgresManager.runVacuum(params.database, (params.tables?.length ?? 0) > 0);

        return {
          content: [{
            type: 'text' as const,
            text: `🧹 **VACUUM ANALYZE Completed**

**Database**: ${params.database}
**Tables**: ${params.tables?.join(', ') || 'All tables'}
**Status**: ✅ Success

**Results**:
${result.output || 'Vacuum completed successfully'}

**Duration**: ${result.durationMs || 'Unknown'}ms`
          }],
          structuredContent: result as unknown as Record<string, unknown>
        };
      } catch (error) {
        const errorMsg = error instanceof Error ? error.message : String(error);
        logger.error('PostgreSQL vacuum failed', { database: params.database, error: errorMsg });

        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Failed to vacuum PostgreSQL database: ${params.database}**\n\nError: ${errorMsg}`
          }],
          isError: true
        };
      }
    });

    // 4. PostgreSQL Backup Creation
    server.registerTool('postgres.backup.create', {
      description: '💾 Create PostgreSQL database backup with compression',
      inputSchema: z.object({
        database: z.string()
          .min(1, 'Database name is required')
          .max(MAX_DATABASE_NAME_LENGTH, `Database name must be ${MAX_DATABASE_NAME_LENGTH} characters or less`)
          .regex(DATABASE_NAME_REGEX, 'Database name must be a valid PostgreSQL identifier')
          .describe('Database name to backup'),
        destination: z.string()
          .min(1, 'Destination path is required')
          .max(MAX_DESTINATION_PATH_LENGTH, `Destination path too long`)
          .refine(path => path.startsWith('/var/backups/') || path.startsWith('./backups/'),
            'Destination must be in /var/backups/ or ./backups/ directory')
          .refine(path => !path.includes('..'), 'Path traversal not allowed')
          .describe('Backup file destination path'),
        format: z.enum(['custom', 'plain', 'tar']).default('custom').describe('Backup format')
      })
    }, async (params) => {
      if (!deps.postgresManager) {
        return {
          content: [{
            type: 'text' as const,
            text: `❌ **PostgreSQL manager not available**\n\nThe PostgreSQL service is not initialized or configured.`
          }],
          isError: true
        };
      }

      try {
        const result = await deps.postgresManager.createBackup(
          params.database,
          params.destination
        );

        return {
          content: [{
            type: 'text' as const,
            text: `💾 **PostgreSQL Backup Created**

**Database**: ${params.database}
**Destination**: ${params.destination}
**Format**: ${params.format}
**Status**: ✅ Success

**Backup Details**:
• Backup Path: ${params.destination}
• Duration: ${result.durationMs || 'Unknown'}ms
• Status: Completed`
          }],
          structuredContent: result as unknown as Record<string, unknown>
        };
      } catch (error) {
        const errorMsg = error instanceof Error ? error.message : String(error);
        logger.error('PostgreSQL backup failed', {
          database: params.database,
          destination: params.destination,
          error: errorMsg
        });

        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Failed to create PostgreSQL backup for: ${params.database}**\n\nError: ${errorMsg}`
          }],
          isError: true
        };
      }
    });
  }

  // ===== REDIS MANAGEMENT TOOLS =====

  if (deps.redisManager) {
    // 5. Redis Information
    server.registerTool('redis.info.get', {
      description: '🔑 Get comprehensive Redis server information and statistics',
      inputSchema: z.object({
        section: z.string().optional().describe('Specific info section (server, memory, clients, stats)')
      })
    }, async (params) => {
      if (!deps.redisManager) {
        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Redis manager not available**\n\nThe Redis service is not initialized or configured.`
          }],
          isError: true
        };
      }

      try {
        const info = await deps.redisManager.getInfo();

        return {
          content: [{
            type: 'text' as const,
            text: formatRedisInfo(info)
          }],
          structuredContent: info as unknown as Record<string, unknown>
        };
      } catch (error) {
        const errorMsg = error instanceof Error ? error.message : String(error);
        logger.error('Redis info failed', { section: params.section, error: errorMsg });

        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Failed to get Redis information**\n\nError: ${errorMsg}`
          }],
          isError: true
        };
      }
    });

    // 6. Redis Memory Statistics
    server.registerTool('redis.memory.stats', {
      description: '💾 Get detailed Redis memory usage and fragmentation statistics',
      inputSchema: z.object({})
    }, async (params) => {
      if (!deps.redisManager) {
        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Redis manager not available**\n\nThe Redis service is not initialized or configured.`
          }],
          isError: true
        };
      }

      try {
        const memStats = await deps.redisManager.getMemoryStats();

        return {
          content: [{
            type: 'text' as const,
            text: `💾 **Redis Memory Statistics**

**Memory Usage**
• Used: ${memStats.usedMemoryHuman}
• Peak: ${memStats.usedMemoryHuman}
• RSS: ${memStats.usedMemoryHuman || 'Unknown'}

**Fragmentation**
• Fragmentation Ratio: ${memStats.memoryFragmentationRatio || 'Unknown'}
• Memory Efficiency: ${((1 - (memStats.memoryFragmentationRatio || 1)) * 100).toFixed(1)}%

**Statistics**
• System Memory: Available
• Memory Used by Redis: ${memStats.usedMemoryHuman}`
          }],
          structuredContent: memStats as unknown as Record<string, unknown>
        };
      } catch (error) {
        const errorMsg = error instanceof Error ? error.message : String(error);
        logger.error('Redis memory stats failed', { error: errorMsg });

        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Failed to get Redis memory statistics**\n\nError: ${errorMsg}`
          }],
          isError: true
        };
      }
    });

    // 7. Redis Background Save
    server.registerTool('redis.backup.save', {
      description: '💾 Trigger Redis background save (BGSAVE) for data persistence',
      inputSchema: z.object({})
    }, async (params) => {
      if (!deps.redisManager) {
        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Redis manager not available**\n\nThe Redis service is not initialized or configured.`
          }],
          isError: true
        };
      }

      try {
        const result = await deps.redisManager.bgsave();

        return {
          content: [{
            type: 'text' as const,
            text: `💾 **Redis Background Save Initiated**

**Status**: ✅ BGSAVE started
**Result**: Background save successfully started

Background save will create a point-in-time snapshot of the Redis dataset.`
          }],
          structuredContent: result as unknown as Record<string, unknown>
        };
      } catch (error) {
        const errorMsg = error instanceof Error ? error.message : String(error);
        logger.error('Redis BGSAVE failed', { error: errorMsg });

        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Failed to initiate Redis background save**\n\nError: ${errorMsg}`
          }],
          isError: true
        };
      }
    });
  }

  // ===== KEYCLOAK MANAGEMENT TOOLS =====

  if (deps.keycloakManager) {
    // 8. Keycloak Realm Statistics
    server.registerTool('keycloak.realm.stats', {
      description: '🔐 Get Keycloak realm statistics and configuration overview',
      inputSchema: z.object({
        realm: z.string().min(1).describe('Realm name to get statistics for')
      })
    }, async (params) => {
      if (!deps.keycloakManager) {
        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Keycloak manager not available**\n\nThe Keycloak service is not initialized or configured.`
          }],
          isError: true
        };
      }

      try {
        const stats = await deps.keycloakManager.getRealmStats(params.realm);

        return {
          content: [{
            type: 'text' as const,
            text: formatKeycloakRealm(stats)
          }],
          structuredContent: stats as unknown as Record<string, unknown>
        };
      } catch (error) {
        const errorMsg = error instanceof Error ? error.message : String(error);
        logger.error('Keycloak realm stats failed', { realm: params.realm, error: errorMsg });

        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Failed to get Keycloak realm statistics for: ${params.realm}**\n\nError: ${errorMsg}`
          }],
          isError: true
        };
      }
    });

    // 9. Keycloak Active Sessions
    server.registerTool('keycloak.sessions.active', {
      description: '👥 Get active user sessions in Keycloak realm',
      inputSchema: z.object({
        realm: z.string().min(1).describe('Realm name to get sessions for')
      })
    }, async (params) => {
      if (!deps.keycloakManager) {
        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Keycloak manager not available**\n\nThe Keycloak service is not initialized or configured.`
          }],
          isError: true
        };
      }

      try {
        const sessions = await deps.keycloakManager.getActiveSessions(params.realm);

        return {
          content: [{
            type: 'text' as const,
            text: `👥 **Active Sessions in Realm: ${params.realm}**

**Session Overview**
• Total Active Sessions: ${sessions.length}
• Last Updated: ${new Date().toISOString()}

**Recent Sessions** (Latest ${MAX_SESSIONS_DISPLAY})
${sessions.slice(0, MAX_SESSIONS_DISPLAY).map(session =>
  `• User: ${session.username || 'Unknown'} | Clients: ${Array.isArray(session.clients) ? session.clients.join(', ') : 'Unknown'} | Started: ${session.start ? new Date(session.start).toLocaleString() : 'Unknown'}`
).join('\n')}

${sessions.length > MAX_SESSIONS_DISPLAY ? `\n... and ${sessions.length - MAX_SESSIONS_DISPLAY} more sessions` : ''}`
          }],
          structuredContent: { realm: params.realm, sessionCount: sessions.length, sessions }
        };
      } catch (error) {
        const errorMsg = error instanceof Error ? error.message : String(error);
        logger.error('Keycloak active sessions failed', { realm: params.realm, error: errorMsg });

        return {
          content: [{
            type: 'text' as const,
            text: `❌ **Failed to get active sessions for realm: ${params.realm}**\n\nError: ${errorMsg}`
          }],
          isError: true
        };
      }
    });
  }

  const enabledServices = [
    deps.postgresManager ? 'PostgreSQL' : null,
    deps.redisManager ? 'Redis' : null,
    deps.keycloakManager ? 'Keycloak' : null,
  ].filter(Boolean);

  logger.info('Server Management MCP tools registered successfully', {
    toolsCount: enabledServices.length * 3, // Approximate tools per service
    enabledServices,
    capabilities: ['Database Management', 'Caching', 'Authentication', 'Monitoring']
  });
}