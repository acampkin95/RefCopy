#!/usr/bin/env node
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { createServer as createHttpServer } from 'node:http';
import { createServer as createHttpsServer } from 'node:https';
import path from 'node:path';
import express, { type Express } from 'express';
import { z } from 'zod';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { cloudflareConfig } from './config/cloudflare.js';
import { buildPanelOverview } from './services/adminPanelView.js';
import { CloudflareDnsService } from './services/cloudflareDnsService.js';
import { CloudflareEnhancedDnsService } from './services/cloudflareEnhancedDnsService.js';
import { HeartbeatService } from './services/heartbeatService.js';
import { MeshHealthMonitor } from './services/meshHealthMonitor.js';
import { MeshRegistryStore, type MeshAgentRecord } from './services/meshRegistry.js';
import { MeshMetricsCollector } from './services/metricsCollector.js';
import {
  LogIngestorService,
  type LogCategory,
  type LogLevel,
  type LogQueryFilters,
} from './services/logIngestor.js';
import { SQLitePlannerService } from './services/sqlitePlanner.js';
import { StructuredThinkingService } from './services/structuredThinking.js';
import { registerTools } from './tools/registerTools.js';
import { registerEnhancedTools } from './tools/registerEnhancedTools.js';
import { registerAdvancedTools } from './tools/registerAdvancedTools.js';
import { registerSSHTools } from './tools/registerSSHTools.js';
import { registerTailscaleTools } from './tools/registerTailscaleTools.js';
import { registerContaboTools } from './tools/registerContaboTools.js';
import { registerUbuntuTools } from './tools/registerUbuntuTools.js';
import { registerDockerSwarmTools } from './tools/registerDockerSwarmTools.js';
import { registerServerTools } from './tools/registerServerTools.js';
import { registerWorkflowTools } from './tools/registerWorkflowTools.js';
import { registerClaudeMmTools, type ClaudeMmDependencies } from './claude-mm/integration.js';
import { RoundRobinManager } from './services/roundRobinManager.js';
import { TraefikSwarmManager } from './services/traefikSwarmManager.js';
import { BulkDnsOperations } from './services/bulkDnsOperations.js';
import { SSLCertificateManager } from './services/sslCertificateManager.js';
import { TrafficAnalyzer } from './services/trafficAnalyzer.js';
import { SSHSessionManager } from './services/sshSessionManager.js';
import { TailscaleApiService } from './services/tailscaleApiService.js';
import { ContaboApiService } from './services/contaboApiService.js';
import { UbuntuSystemsAdminService } from './services/ubuntuSystemsAdminService.js';
import { PostgresManagerService } from './services/postgresManager.js';
import { RedisManagerService } from './services/redisManager.js';
import { KeycloakManagerService } from './services/keycloakManager.js';
import { CommandRunner } from './utils/commandRunner.js';
import { logger } from './utils/logger.js';

const instructions = `You are the Advanced Cloudflare MCP - Enterprise DNS Management & Infrastructure Automation Platform.

## Core Capabilities:
- **DNS Management**: Comprehensive multi-zone DNS operations with 14+ record types (A, AAAA, CNAME, MX, TXT, NS, SOA, SRV, PTR, CAA, HTTPS, SVCB, LOC, SSHFP)
- **Load Balancing**: Round robin DNS with health checking, failover, weighted, geographic, and random strategies
- **High Availability**: Traefik Docker Swarm integration with automatic service discovery and SSL management
- **Bulk Operations**: DNS templating, import/export (JSON/YAML/CSV/BIND/Terraform), zone synchronization
- **SSL Automation**: Let's Encrypt integration with automatic DNS validation, renewal monitoring, and certificate lifecycle management
- **Traffic Analytics**: Geographic analysis, performance monitoring, anomaly detection, and optimization recommendations
- **VPS Infrastructure**: Complete Contabo VPS management with instance lifecycle, snapshots, VIP assignments, and health monitoring
- **Mesh Networking**: Tailscale mesh management with real-time device discovery, ACL control, and SSH integration
- **Ubuntu Systems Administration**: Comprehensive Ubuntu server management with service control, user management, package management, firewall control, process monitoring, and system metrics collection
- **Enterprise Features**: Health monitoring, alerting, automation, migration planning, and compliance validation

## Security & Infrastructure:
- Enforce MAC-based identity with heartbeat registry
- Drive Cloudflare DNS updates with comprehensive audit logging
- SSL/TLS certificate automation with DNS-01 challenge validation
- Traffic pattern detection for DDoS protection and performance optimization
- Multi-zone management across acdev.host, snufaus.com, thatgirlalexa.com, velocitydigi.com
- Secure Contabo VPS management with OAuth2 authentication and audit logging
- Tailscale mesh integration with cross-validation against SSH infrastructure
- Comprehensive Ubuntu server administration through encrypted SSH connections
- Unified infrastructure monitoring across DNS, VPS, mesh networks, and Ubuntu servers

## Safety Controls:
- Validation and safety checks for all DNS operations
- Confirmation prompts for destructive operations (instance cancellation, snapshot restoration)
- Health check integration for load balancing decisions
- Certificate expiry monitoring and automated renewal
- Traffic anomaly detection and alerting
- VPS instance health monitoring with Tailscale mesh integration
- Ubuntu server administration with safety validations and restricted command execution
- Audit logging for all infrastructure changes, API operations, and server administration

Never leak raw credentials, API tokens, or sensitive configuration data.
`;

const LOG_LEVEL_VALUES = ['fatal', 'error', 'warn', 'info', 'debug', 'trace'] as const;
const LOG_CATEGORY_VALUES = ['application', 'system', 'security', 'audit'] as const;
const SECURITY_SEVERITY_VALUES = ['low', 'medium', 'high', 'critical'] as const;

const logIngestSchema = z.object({
  service: z.string().min(2).max(96),
  nodeId: z.string().min(2).max(160),
  level: z.enum(LOG_LEVEL_VALUES),
  category: z.enum(LOG_CATEGORY_VALUES).default('application'),
  message: z.string().min(1).max(4000),
  timestamp: z.string().datetime({ offset: true }).optional(),
  stack: z.string().max(16_000).optional(),
  tags: z.array(z.string().min(1).max(48)).max(16).optional(),
  correlationId: z.string().max(128).optional(),
  metadata: z.record(z.unknown()).optional(),
  metrics: z.record(z.number()).optional(),
  pm2: z
    .object({
      name: z.string().max(64).optional(),
      instanceId: z.union([z.string().max(64), z.number()]).optional(),
      restartCount: z.number().int().nonnegative().optional(),
      pid: z.number().int().nonnegative().optional(),
    })
    .optional(),
  investigation: z
    .object({
      status: z.enum(['pending', 'auto_repaired', 'succeeded', 'escalated', 'not_applicable']),
      attemptedAt: z.string().datetime({ offset: true }).optional(),
      actions: z.array(z.string().max(128)).max(8).optional(),
      notes: z.string().max(4000).optional(),
      remediationId: z.string().max(64).optional(),
    })
    .optional(),
  security: z
    .object({
      reason: z.string().min(4).max(512),
      actor: z.string().max(128).optional(),
      sourceIp: z.string().max(64).optional(),
      severity: z.enum(SECURITY_SEVERITY_VALUES).optional(),
      blocked: z.boolean().optional(),
      metadata: z.record(z.unknown()).optional(),
    })
    .optional(),
});

const pickQueryParam = (value: unknown): string | undefined => {
  if (Array.isArray(value)) {
    return typeof value[0] === 'string' ? value[0] : undefined;
  }
  return typeof value === 'string' && value.length ? value : undefined;
};

const parseTimestamp = (value: unknown): number | undefined => {
  const raw = pickQueryParam(value);
  if (!raw) {
    return undefined;
  }
  const numeric = Number(raw);
  if (Number.isFinite(numeric)) {
    return numeric;
  }
  const parsed = Date.parse(raw);
  return Number.isFinite(parsed) ? parsed : undefined;
};

const parseLimit = (value: unknown, fallback: number): number => {
  const raw = pickQueryParam(value);
  if (!raw) {
    return fallback;
  }
  const parsed = Number(raw);
  if (!Number.isFinite(parsed)) {
    return fallback;
  }
  return Math.min(Math.max(Math.trunc(parsed), 1), 500);
};

const parseTags = (value: unknown): string[] | undefined => {
  if (!value) {
    return undefined;
  }
  if (Array.isArray(value)) {
    return value.map((tag) => String(tag)).filter(Boolean);
  }
  if (typeof value === 'string') {
    return value
      .split(',')
      .map((tag) => tag.trim())
      .filter(Boolean);
  }
  return undefined;
};

const parseLogLevel = (value: unknown): LogLevel | undefined => {
  const raw = pickQueryParam(value)?.toLowerCase();
  return LOG_LEVEL_VALUES.find((level) => level === raw) as LogLevel | undefined;
};

const parseLogCategory = (value: unknown): LogCategory | undefined => {
  const raw = pickQueryParam(value)?.toLowerCase();
  return LOG_CATEGORY_VALUES.find((category) => category === raw) as LogCategory | undefined;
};

async function main(): Promise<void> {
  const registry = new MeshRegistryStore({
    connectionString: cloudflareConfig.database.url,
    sslMode: cloudflareConfig.database.sslMode,
  });
  await registry.initialize();

  const credentialSalt = createHash('sha256')
    .update(cloudflareConfig.mesh.heartbeatSecret)
    .digest('hex');

  const dnsService = new CloudflareDnsService({
    apiToken: cloudflareConfig.cloudflare.apiToken,
    apiEmail: cloudflareConfig.cloudflare.apiEmail,
    accountId: cloudflareConfig.cloudflare.accountId,
    zoneId: cloudflareConfig.cloudflare.zoneId,
    baseHostname: cloudflareConfig.cloudflare.baseHostname,
    defaultTtl: cloudflareConfig.cloudflare.defaultTtl,
    proxied: cloudflareConfig.cloudflare.proxied,
  });

  // Enhanced DNS service for comprehensive DNS management
  const enhancedDnsService = new CloudflareEnhancedDnsService({
    apiToken: cloudflareConfig.cloudflare.apiToken,
    apiEmail: cloudflareConfig.cloudflare.apiEmail,
    accountId: cloudflareConfig.cloudflare.accountId,
    defaultTtl: cloudflareConfig.cloudflare.defaultTtl,
    defaultProxied: cloudflareConfig.cloudflare.proxied,
  });

  // Advanced enterprise services
  const roundRobinManager = new RoundRobinManager(enhancedDnsService, {
    enabled: true,
    intervalMs: 30000, // 30 seconds
    timeoutMs: 5000,
    retries: 3,
    method: 'tcp',
  });

  const traefikManager = new TraefikSwarmManager(
    enhancedDnsService,
    roundRobinManager,
    {
      swarmEndpoint: process.env.DOCKER_SWARM_ENDPOINT || 'unix:///var/run/docker.sock',
      traefikNetwork: process.env.TRAEFIK_NETWORK || 'traefik-public',
      defaultDomain: process.env.DEFAULT_DOMAIN || 'acdev.host',
      sslEmail: process.env.SSL_EMAIL || cloudflareConfig.cloudflare.apiEmail || 'admin@acdev.host',
      certResolver: process.env.CERT_RESOLVER || 'cloudflare',
      middlewares: {
        rateLimit: { burst: 100, average: 50 },
        compress: {},
        headers: {
          customRequestHeaders: { 'X-Forwarded-Proto': 'https' },
        },
      },
    }
  );

  const bulkOperations = new BulkDnsOperations(enhancedDnsService);

  const sslManager = new SSLCertificateManager(enhancedDnsService, {
    acmeServer: process.env.ACME_SERVER || 'https://acme-v02.api.letsencrypt.org/directory',
    acmeEmail: process.env.SSL_EMAIL || cloudflareConfig.cloudflare.apiEmail || 'admin@acdev.host',
    renewalCheckInterval: 6, // hours
    validationCheckInterval: 24, // hours
    defaultKeyType: 'ec-256',
  });

  const trafficAnalyzer = new TrafficAnalyzer(enhancedDnsService, {
    analyticsApiKey: process.env.CLOUDFLARE_ANALYTICS_TOKEN || cloudflareConfig.cloudflare.apiToken,
    analysisInterval: 15, // minutes
    alertCheckInterval: 5, // minutes
    retentionDays: 90,
  });

  // SSH session manager for your Tailscale mesh infrastructure
  const sshManager = new SSHSessionManager({
    defaultUser: 'root',
    defaultKeyPath: '~/.ssh/tailscale_ed25519',
    socketDir: '~/.ssh/sockets',
    jumpHost: 'acdev-vmi04',
    connectionTimeout: 10,
    keepAlive: true,
    multiplexing: true,
  });

  // Tailscale API service for dynamic mesh management
  // Use secure credential injection in production
  const tailscaleApi = new TailscaleApiService({
    apiKey: process.env.TAILSCALE_API_KEY || '',
    // tailnet is auto-extracted from the domain tail4da6b7.ts.net
  });

  // Contabo API service for VPS infrastructure management
  const contaboApi = new ContaboApiService({
    clientId: process.env.CONTABO_CLIENT_ID || 'INT-14320252',
    clientSecret: process.env.CONTABO_CLIENT_SECRET || 'VF75MJ1iCZEbXJSWE5U6A0LyL988w50k',
    apiUser: process.env.CONTABO_API_USER,
    apiPassword: process.env.CONTABO_API_PASSWORD,
  });

  // Ubuntu Systems Administration service for comprehensive server management
  const ubuntuAdmin = new UbuntuSystemsAdminService(sshManager, {
    securityAuditLevel: (process.env.UBUNTU_SECURITY_AUDIT_LEVEL as 'basic' | 'standard' | 'comprehensive' | undefined) || 'standard',
    enableMetricsCollection: process.env.UBUNTU_ENABLE_METRICS !== 'false',
    defaultTimeout: parseInt(process.env.UBUNTU_COMMAND_TIMEOUT || '30', 10),
  });

  // Server Management Services (PostgreSQL, Redis, Keycloak)
  const commandRunner = new CommandRunner();

  // PostgreSQL Manager Service for database administration
  let postgresManager: PostgresManagerService | undefined;
  try {
    postgresManager = new PostgresManagerService(commandRunner, {
      host: process.env.POSTGRES_HOST || 'localhost',
      port: parseInt(process.env.POSTGRES_PORT || '5432', 10),
      user: process.env.POSTGRES_USER || 'postgres',
      password: process.env.POSTGRES_PASSWORD,
      database: process.env.POSTGRES_DB || 'postgres',
      max: parseInt(process.env.POSTGRES_MAX_CONNECTIONS || '20', 10),
    });
    logger.info('PostgreSQL manager service initialized');
  } catch (error) {
    logger.warn('PostgreSQL manager service not available', { error });
  }

  // Redis Manager Service for cache administration (optional)
  let redisManager: RedisManagerService | undefined;
  if (process.env.ENABLE_REDIS === 'true' && process.env.REDIS_HOST) {
    try {
      redisManager = new RedisManagerService({
        host: process.env.REDIS_HOST,
        port: parseInt(process.env.REDIS_PORT || '6379', 10),
        password: process.env.REDIS_PASSWORD,
        db: parseInt(process.env.REDIS_DB || '0', 10),
      });
      logger.info('Redis manager service initialized');
    } catch (error) {
      logger.warn('Redis manager service not available', { error });
    }
  } else {
    logger.info('Redis manager service disabled via configuration');
  }

  // Keycloak Manager Service for authentication administration (optional)
  let keycloakManager: KeycloakManagerService | undefined;
  if (process.env.ENABLE_KEYCLOAK === 'true' && process.env.KEYCLOAK_BASE_URL) {
    try {
      keycloakManager = new KeycloakManagerService();
      logger.info('Keycloak manager service initialized');
    } catch (error) {
      logger.warn('Keycloak manager service not available', { error });
    }
  } else {
    logger.info('Keycloak manager service disabled via configuration');
  }

  // Start advanced services (conditionally)
  logger.info('Starting advanced enterprise services');
  const servicesToStart = [
    sslManager.start(),
    trafficAnalyzer.start(),
  ];

  // Only start Docker Swarm services if enabled
  if (process.env.ENABLE_DOCKER_SWARM === 'true') {
    servicesToStart.push(traefikManager.start());
    logger.info('Docker Swarm services enabled');
  } else {
    logger.info('Docker Swarm services disabled via configuration');
  }

  await Promise.allSettled(servicesToStart);

  const heartbeatService = new HeartbeatService(registry, dnsService, {
    sharedSecret: cloudflareConfig.mesh.heartbeatSecret,
    defaultHeartbeatMs: cloudflareConfig.mesh.defaultHeartbeatMs,
    adminToken: cloudflareConfig.mesh.adminToken,
  });

  const planner = new SQLitePlannerService();
  const structuredThinking = new StructuredThinkingService(planner);
  const meshMetrics = new MeshMetricsCollector();
  const logIngestor = new LogIngestorService({
    dbPath: cloudflareConfig.logging.dbPath,
    retentionDays: cloudflareConfig.logging.retentionDays,
    maxEntries: cloudflareConfig.logging.maxEntries,
    cleanupInterval: cloudflareConfig.logging.cleanupInterval,
  });
  logger.info('Log ingestor ready', {
    dbPath: cloudflareConfig.logging.dbPath,
    retentionDays: cloudflareConfig.logging.retentionDays,
    maxEntries: cloudflareConfig.logging.maxEntries,
  });
  const updateAgentMetrics = (agents: MeshAgentRecord[]) => {
    meshMetrics.updateAgents(agents, cloudflareConfig.monitoring.offlineGraceMs);
  };

  const healthMonitor = new MeshHealthMonitor(registry, dnsService, {
    scanIntervalMs: cloudflareConfig.monitoring.scanIntervalMs,
    offlineGraceMs: cloudflareConfig.monitoring.offlineGraceMs,
  });
  healthMonitor.start();

  const app = express();
  app.use(express.json({ limit: '1mb' }));

  app.get('/healthz', (_req, res) => {
    res.json({ status: 'ok', service: 'cloudflare-mcp' });
  });

  app.post('/mesh/heartbeat', async (req, res) => {
    if (!heartbeatService.verifySharedSecret(req.header('x-heartbeat-token'))) {
      logger.warn('Rejected heartbeat: invalid token', { source: req.ip });
      res.status(401).json({ error: 'invalid heartbeat token' });
      return;
    }

    try {
      const response = await heartbeatService.handleHeartbeat(req.body);
      res.json(response);
    } catch (error) {
      logger.error('Heartbeat processing failed', { error, body: req.body });
      res.status(400).json({ error: error instanceof Error ? error.message : String(error) });
    }
  });

  app.post('/mesh/agents/:agentName/authorize', async (req, res) => {
    const adminToken = req.header('x-admin-token');
    try {
      const record = await heartbeatService.authorizePendingMac(req.params.agentName, adminToken);
      res.json(record);
    } catch (error) {
      logger.warn('MAC authorization request failed', {
        agent: req.params.agentName,
        error,
      });
      res.status(400).json({ error: error instanceof Error ? error.message : String(error) });
    }
  });

  app.post('/panel/logs/ingest', (req, res) => {
    const ingestKey = req.header('x-ingest-key');
    if (ingestKey !== cloudflareConfig.logging.ingestToken) {
      logger.warn('Rejected log ingest', { source: req.ip });
      res.status(401).json({ error: 'invalid ingest token' });
      return;
    }

    try {
      const payloads = Array.isArray(req.body) ? req.body : [req.body];
      const ingested: Array<{ id: number; deduplicated: boolean; repeatCount: number }> = [];
      for (const candidate of payloads) {
        const parsed = logIngestSchema.safeParse(candidate);
        if (!parsed.success) {
          res.status(400).json({
            error: 'invalid log payload',
            details: parsed.error.flatten(),
          });
          return;
        }
        ingested.push(logIngestor.ingest(parsed.data));
      }
      res.json({ ingested });
    } catch (error) {
      logger.error('Failed to ingest log entry', { error });
      res.status(500).json({ error: 'unable to persist log entry' });
    }
  });

  const hostnameResolver = (agent: MeshAgentRecord) =>
    agent.dnsLabel ?? agent.agentName;

  app.get('/panel/overview', async (_req, res) => {
    try {
      const agents = await registry.listAgents();
      const overview = buildPanelOverview(agents, {
        salt: credentialSalt,
        staleThresholdMs: cloudflareConfig.monitoring.offlineGraceMs,
        hostnameResolver,
      });
      updateAgentMetrics(agents);
      res.json({
        ...overview,
        logSummary: logIngestor.summary(),
        securityEvents: logIngestor.recentSecurityEvents(10),
      });
    } catch (error) {
      logger.error('Failed to build admin panel overview', { error });
      res.status(500).json({ error: 'Unable to build admin panel overview' });
    }
  });

  app.get('/panel/structured-thoughts', (_req, res) => {
    try {
      const timeline = structuredThinking.getTimeline();
      const report = structuredThinking.generateReport(timeline, {
        format: 'json',
        includeTimeline: true,
        maxEntries: 100,
        staleHours: 4,
      });
      res.json({
        summary: report.summary,
        diagnostics: report.diagnostics,
        timeline: report.timeline,
        rendered: report.content,
      });
    } catch (error) {
      logger.error('Failed to export structured thoughts', { error });
      res.status(500).json({ error: 'Unable to export structured thoughts' });
    }
  });

  app.get('/panel/logs', (req, res) => {
    try {
      const filters: LogQueryFilters = {
        service: pickQueryParam(req.query.service),
        nodeId: pickQueryParam(req.query.nodeId ?? req.query.node),
        level: parseLogLevel(req.query.level),
        category: parseLogCategory(req.query.category),
        tags: parseTags(req.query.tags),
        search: pickQueryParam(req.query.search),
        cursor: pickQueryParam(req.query.cursor),
        limit: parseLimit(req.query.limit, 50),
        since: parseTimestamp(req.query.since),
        until: parseTimestamp(req.query.until),
        includePayload: pickQueryParam(req.query.includePayload) === 'true',
      };
      res.json(logIngestor.query(filters));
    } catch (error) {
      logger.error('Failed to query log stream', { error });
      res.status(500).json({ error: 'Unable to query logs' });
    }
  });

  app.get('/panel/logs/summary', (_req, res) => {
    try {
      res.json(logIngestor.summary());
    } catch (error) {
      logger.error('Failed to summarize logs', { error });
      res.status(500).json({ error: 'Unable to summarize logs' });
    }
  });

  app.get('/panel/logs/security', (req, res) => {
    try {
      const limit = parseLimit(req.query.limit, 25);
      const events = logIngestor.recentSecurityEvents(limit);
      res.json({ events });
    } catch (error) {
      logger.error('Failed to enumerate security events', { error });
      res.status(500).json({ error: 'Unable to enumerate security events' });
    }
  });

  app.get('/metrics', async (_req, res) => {
    try {
      res.set('Content-Type', meshMetrics.contentType);
      res.send(await meshMetrics.metrics());
    } catch (error) {
      logger.error('Failed to emit Prometheus metrics', { error });
      res.status(500).json({ error: 'Unable to expose metrics' });
    }
  });

  const httpServer = createNetworkServer(app);
  httpServer.listen(cloudflareConfig.mesh.port, cloudflareConfig.mesh.host, () => {
    logger.info('Cloudflare MCP heartbeat API ready', {
      host: cloudflareConfig.mesh.host,
      port: cloudflareConfig.mesh.port,
      tls: Boolean(cloudflareConfig.mesh.tlsCertPath && cloudflareConfig.mesh.tlsKeyPath),
    });
  });

  const shutdown = async (signal: string) => {
    logger.info('Shutting down cloudflare-mcp', { signal });

    // Stop health monitor
    healthMonitor.stop();

    // Stop advanced services
    await Promise.allSettled([
      sslManager.stop(),
      trafficAnalyzer.stop(),
      traefikManager.stop(),
      roundRobinManager.shutdown(),
      bulkOperations.shutdown(),
      sshManager.cleanup(),
      tailscaleApi.cleanup(),
      contaboApi.cleanup(),
      ubuntuAdmin.cleanup(),
      // Close server management services
      postgresManager?.close(),
      // Note: RedisManagerService and KeycloakManagerService don't have close methods
    ]);

    httpServer.close(() => {
      logger.info('HTTP server closed');
    });

    await registry.close().catch((error) => {
      logger.warn('Failed closing registry connection', { error });
    });

    logger.info('Advanced Cloudflare MCP shutdown complete');
  };

  process.on('SIGINT', () => {
    void shutdown('SIGINT');
  });
  process.on('SIGTERM', () => {
    void shutdown('SIGTERM');
  });

  const mcpServer = new McpServer({
    name: 'cloudflare-mcp',
    version: '1.1.0',
  });

  registerTools(mcpServer, {
    dnsService,
    registry,
    heartbeatService,
    structuredThinking,
    logIngestor,
    credentialSalt,
    staleThresholdMs: cloudflareConfig.monitoring.offlineGraceMs,
    updatePanelMetrics: updateAgentMetrics,
  });

  // Register enhanced DNS management tools
  registerEnhancedTools(mcpServer, {
    enhancedDnsService,
  });

  // Register advanced enterprise tools
  registerAdvancedTools(mcpServer, {
    roundRobinManager,
    traefikManager,
    bulkOperations,
    sslManager,
    trafficAnalyzer,
  });

  // Register SSH management tools for your Tailscale mesh
  registerSSHTools(mcpServer, {
    sshManager,
  });

  // Register Tailscale API tools for dynamic mesh management
  registerTailscaleTools(mcpServer, {
    tailscaleApi,
  });

  // Register Contabo VPS management tools
  registerContaboTools(mcpServer, {
    contaboApi,
  });

  // Register Ubuntu Systems Administration tools
  registerUbuntuTools(mcpServer, {
    ubuntuAdmin,
  });

  // Register Docker Swarm Management tools
  registerDockerSwarmTools(mcpServer, {
    traefikSwarmManager: traefikManager,
  });

  // Register Server Management tools (PostgreSQL, Redis, Keycloak)
  registerServerTools(mcpServer, {
    postgresManager,
    redisManager,
    keycloakManager,
  });

  // Register Claude Multimodal (claude-mm) Enhanced Tools
  const claudeMmDependencies: ClaudeMmDependencies = {
    systemMetrics: undefined, // TODO: Add SystemMetricsService when available
    postgresManager: postgresManager ? {
      getActiveConnections: () => postgresManager!.getActiveConnections(),
      getSlowQueries: () => postgresManager!.getSlowQueries(),
      getTableBloat: () => postgresManager!.getTableBloat(),
      getReplicationLag: () => postgresManager!.getReplicationLag(),
    } : undefined,
    redisManager: redisManager ? {
      getInfo: () => redisManager!.getInfo(),
      getMemoryStats: () => redisManager!.getMemoryStats(),
      getKeyspaceStats: () => redisManager!.getKeyspaceStats(),
      getClientList: () => redisManager!.getClientList(),
    } : undefined,
    keycloakManager: keycloakManager ? {
      getRealmStats: (realm: string) => keycloakManager!.getRealmStats(realm),
      getActiveSessions: (realm: string) => keycloakManager!.getActiveSessions(realm),
      getClientStats: (realm: string) => keycloakManager!.getClientStats(realm),
    } : undefined,
    serverAdmin: ubuntuAdmin ? {
      getServiceStatus: (serviceName: string) => ubuntuAdmin!.getServiceStatus(serviceName),
    } : undefined,
    autoDiscovery: {
      getRegisteredAgents: async () => {
        const agents = await registry.listAgents();
        return agents.map(agent => ({
          name: agent.agentName,
          type: 'api' as const,
          status: (Date.now() - agent.lastHeartbeat.getTime()) < cloudflareConfig.monitoring.offlineGraceMs ? 'healthy' as const : 'warning' as const,
          version: '1.0.0',
          dependencies: [],
          endpoints: [],
          metadata: {
            hostname: agent.hostname || undefined,
            lastHeartbeat: agent.lastHeartbeat.toISOString(),
            serviceRole: agent.serviceRole || undefined,
            ipAddress: agent.ipAddress,
            macAddress: agent.macAddress,
            status: agent.status
          }
        }));
      }
    }
  };

  const claudeMmWrapper = registerClaudeMmTools(mcpServer, claudeMmDependencies);
  logger.info('Claude Multimodal wrapper registered', {
    tools: claudeMmWrapper.getRegisteredTools().length
  });

  // TODO: Register workflow tools with SSH integration
  // To enable workflow tools with SSH integration, initialize:
  // - NetworkWorkflowEngine
  // - ServiceRegistrationCoordinator
  // Then call: registerWorkflowTools(mcpServer, { workflowEngine, serviceCoordinator, cloudflareService: dnsService, meshRegistry: registry, sshManager });

  const transport = new StdioServerTransport();
  await mcpServer.connect(transport); // Keeps running via stdio
}

function createNetworkServer(app: Express) {
  const certPath = cloudflareConfig.mesh.tlsCertPath;
  const keyPath = cloudflareConfig.mesh.tlsKeyPath;

  if (certPath && keyPath) {
    const cert = readFileSync(path.resolve(certPath));
    const key = readFileSync(path.resolve(keyPath));
    return createHttpsServer({ cert, key }, app);
  }

  return createHttpServer(app);
}

main().catch((error) => {
  logger.error('cloudflare-mcp failed to start', { error });
  process.exitCode = 1;
});
