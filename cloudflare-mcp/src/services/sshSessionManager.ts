import { exec, spawn } from 'child_process';
import { promisify } from 'util';
import { existsSync } from 'fs';
import { logger } from '../utils/logger.js';

const execAsync = promisify(exec);

// Your actual Tailscale infrastructure from CLAUDE.md
export interface TailscaleNode {
  readonly name: string;
  readonly hostname: string;
  readonly ip: string;
  readonly ipv6: string;
  readonly role: 'general-vm' | 'jump-host' | 'compute-node';
  readonly aliases: string[];
}

export const TAILSCALE_NODES: Record<string, TailscaleNode> = {
  'acdev-vmi01': {
    name: 'acdev-vmi01',
    hostname: 'acdev-vmi01.tail4da6b7.ts.net',
    ip: '100.99.250.110',
    ipv6: 'fd7a:115c:a1e0::5901:fa6e',
    role: 'general-vm',
    aliases: ['vmi01']
  },
  'acdev-vmi02d': {
    name: 'acdev-vmi02d',
    hostname: 'acdev-vmi02d.tail4da6b7.ts.net',
    ip: '100.77.216.28',
    ipv6: 'fd7a:115c:a1e0::6401:d83a',
    role: 'general-vm',
    aliases: ['vmi02', 'vmi02d']
  },
  'acdev-vmi03': {
    name: 'acdev-vmi03',
    hostname: 'acdev-vmi03.tail4da6b7.ts.net',
    ip: '100.65.22.46',
    ipv6: 'fd7a:115c:a1e0::6001:166c',
    role: 'general-vm',
    aliases: ['vmi03']
  },
  'acdev-vmi04': {
    name: 'acdev-vmi04',
    hostname: 'acdev-vmi04.tail4da6b7.ts.net',
    ip: '100.115.36.115',
    ipv6: 'fd7a:115c:a1e0::6a01:2473',
    role: 'jump-host',
    aliases: ['vmi04', 'jump', 'multiplexor']
  },
  'acdev-node01': {
    name: 'acdev-node01',
    hostname: 'acdev-node01.tail4da6b7.ts.net',
    ip: '100.118.170.115',
    ipv6: 'fd7a:115c:a1e0::9701:aa8d',
    role: 'compute-node',
    aliases: ['node01']
  },
  'acdev-node02': {
    name: 'acdev-node02',
    hostname: 'acdev-node02.tail4da6b7.ts.net',
    ip: '100.86.129.15',
    ipv6: 'fd7a:115c:a1e0::fe01:8113',
    role: 'compute-node',
    aliases: ['node02']
  }
};

export interface SSHSessionInfo {
  readonly target: string;
  readonly controlSocket: string;
  readonly status: 'active' | 'inactive' | 'unknown';
  readonly lastActivity?: Date;
  readonly connectionTime?: Date;
  readonly jumpHost?: string;
  readonly processId?: number;
}

export interface SSHConnectionOptions {
  readonly user?: string;
  readonly port?: number;
  readonly keyPath?: string;
  readonly useJumpHost?: boolean;
  readonly jumpHost?: string;
  readonly timeout?: number;
  readonly multiplexed?: boolean;
  readonly forwardAgent?: boolean;
}

export interface SSHTunnelConfig {
  readonly name: string;
  readonly localPort: number;
  readonly remoteHost: string;
  readonly remotePort: number;
  readonly sshHost: string;
  readonly persistent: boolean;
  readonly autoReconnect: boolean;
}

export interface ActiveTunnel extends SSHTunnelConfig {
  readonly pid: number;
  readonly status: 'active' | 'inactive' | 'failed';
  readonly createdAt: Date;
  readonly lastCheck: Date;
  readonly connectionCount?: number;
}

export interface SSHProxyConfig {
  readonly name: string;
  readonly type: 'socks4' | 'socks5' | 'http' | 'dynamic';
  readonly localPort: number;
  readonly sshHost: string;
  readonly remoteHost?: string; // For specific proxy targets
  readonly remotePort?: number;
  readonly persistent: boolean;
  readonly autoReconnect: boolean;
  readonly bindAddress?: string; // Default: localhost
}

export interface ActiveProxy extends SSHProxyConfig {
  readonly pid: number;
  readonly status: 'active' | 'inactive' | 'failed';
  readonly createdAt: Date;
  readonly lastCheck: Date;
  readonly proxyUrl: string;
}

export interface ReverseTunnelConfig {
  readonly name: string;
  readonly remotePort: number;
  readonly localHost: string;
  readonly localPort: number;
  readonly sshHost: string;
  readonly persistent: boolean;
  readonly autoReconnect: boolean;
  readonly bindAddress?: string; // Remote bind address
}

/**
 * SSH Session Manager for your Tailscale mesh infrastructure
 * Handles multiplexed connections, jump host routing, and persistent tunnels
 */
export class SSHSessionManager {
  private readonly sshConfig: SSHSessionConfig;
  private readonly activeTunnels = new Map<string, ActiveTunnel>();
  private readonly activeProxies = new Map<string, ActiveProxy>();
  private readonly activeReverseTunnels = new Map<string, ReverseTunnelConfig & { pid: number; status: string; createdAt: Date; lastCheck: Date }>();

  constructor(config: Partial<SSHSessionConfig> = {}) {
    this.sshConfig = {
      defaultUser: 'root',
      defaultKeyPath: '~/.ssh/tailscale_ed25519',
      socketDir: '~/.ssh/sockets',
      jumpHost: 'acdev-vmi04',
      connectionTimeout: 10,
      keepAlive: true,
      multiplexing: true,
      ...config
    };

    // Start tunnel monitoring
    this.startTunnelMonitoring();
  }

  /**
   * Get status of all SSH sessions using your multiplexing setup
   */
  public async getSessionStatus(): Promise<SSHSessionInfo[]> {
    const sessions: SSHSessionInfo[] = [];

    // Check all known nodes
    for (const node of Object.values(TAILSCALE_NODES)) {
      const session = await this.checkSessionStatus(node.name);
      sessions.push(session);
    }

    // Check for any additional sockets
    const additionalSockets = await this.findAdditionalSockets();
    sessions.push(...additionalSockets);

    return sessions;
  }

  /**
   * Connect to a specific node using your SSH configuration
   */
  public async connectToNode(
    nodeName: string,
    options: SSHConnectionOptions = {}
  ): Promise<SSHConnectionResult> {
    const node = TAILSCALE_NODES[nodeName];
    if (!node) {
      throw new Error(`Unknown node: ${nodeName}. Available: ${Object.keys(TAILSCALE_NODES).join(', ')}`);
    }

    const connectionOptions: SSHConnectionOptions = {
      user: this.sshConfig.defaultUser,
      keyPath: this.sshConfig.defaultKeyPath,
      useJumpHost: node.name !== this.sshConfig.jumpHost,
      jumpHost: this.sshConfig.jumpHost,
      timeout: this.sshConfig.connectionTimeout,
      multiplexed: this.sshConfig.multiplexing,
      ...options
    };

    logger.info('Connecting to node', {
      nodeName: node.name,
      hostname: node.hostname,
      useJumpHost: connectionOptions.useJumpHost,
      multiplexed: connectionOptions.multiplexed
    });

    try {
      // Check if multiplexed connection already exists
      if (connectionOptions.multiplexed) {
        const existing = await this.checkMultiplexedConnection(node.name);
        if (existing.status === 'active') {
          logger.info('Using existing multiplexed connection', { nodeName: node.name });
          return {
            success: true,
            target: node.name,
            method: 'multiplexed',
            connectionTime: existing.connectionTime || new Date(),
            socketPath: existing.controlSocket
          };
        }
      }

      // Establish new connection
      const result = await this.establishConnection(node, connectionOptions);

      return result;

    } catch (error) {
      logger.error('Failed to connect to node', {
        nodeName: node.name,
        error: error instanceof Error ? error.message : String(error)
      });

      // Try fallback methods if direct connection fails
      if (!connectionOptions.useJumpHost && node.name !== this.sshConfig.jumpHost) {
        logger.info('Retrying with jump host', { nodeName: node.name });
        return this.connectToNode(nodeName, { ...connectionOptions, useJumpHost: true });
      }

      throw error;
    }
  }

  /**
   * Execute command on remote node using your SSH setup
   */
  public async executeCommand(
    nodeName: string,
    command: string,
    options: SSHConnectionOptions = {}
  ): Promise<SSHCommandResult> {
    const node = TAILSCALE_NODES[nodeName];
    if (!node) {
      throw new Error(`Unknown node: ${nodeName}`);
    }

    const sshCommand = this.buildSSHCommand(node, command, options);

    logger.debug('Executing SSH command', {
      nodeName,
      command,
      sshCommand
    });

    try {
      const startTime = Date.now();
      const { stdout, stderr } = await execAsync(sshCommand, {
        timeout: (options.timeout || 30) * 1000
      });

      const duration = Date.now() - startTime;

      return {
        success: true,
        stdout: stdout.trim(),
        stderr: stderr.trim(),
        exitCode: 0,
        duration,
        command: sshCommand
      };

    } catch (error: any) {
      logger.error('SSH command execution failed', {
        nodeName,
        command,
        error: error.message
      });

      return {
        success: false,
        stdout: error.stdout || '',
        stderr: error.stderr || error.message,
        exitCode: error.code || 1,
        duration: 0,
        command: sshCommand
      };
    }
  }

  /**
   * Create persistent SSH tunnel through your infrastructure
   */
  public async createPersistentTunnel(config: SSHTunnelConfig): Promise<ActiveTunnel> {
    const existingTunnel = this.activeTunnels.get(config.name);
    if (existingTunnel && existingTunnel.status === 'active') {
      logger.info('Tunnel already active', { name: config.name });
      return existingTunnel;
    }

    const sshHost = TAILSCALE_NODES[config.sshHost];
    if (!sshHost) {
      throw new Error(`Unknown SSH host: ${config.sshHost}`);
    }

    logger.info('Creating persistent tunnel', {
      name: config.name,
      localPort: config.localPort,
      remoteHost: config.remoteHost,
      remotePort: config.remotePort,
      sshHost: config.sshHost
    });

    try {
      const tunnelCommand = this.buildTunnelCommand(config, sshHost);

      const process = spawn('ssh', tunnelCommand, {
        stdio: ['ignore', 'pipe', 'pipe'],
        detached: true
      });

      // Wait a moment to check if tunnel started successfully
      await new Promise((resolve, reject) => {
        const timeout = setTimeout(() => {
          if (process.pid) {
            resolve(process.pid);
          } else {
            reject(new Error('Tunnel failed to start'));
          }
        }, 2000);

        process.on('error', (error) => {
          clearTimeout(timeout);
          reject(error);
        });

        process.on('exit', (code) => {
          if (code !== 0) {
            clearTimeout(timeout);
            reject(new Error(`Tunnel exited with code ${code}`));
          }
        });
      });

      const tunnel: ActiveTunnel = {
        ...config,
        pid: process.pid!,
        status: 'active',
        createdAt: new Date(),
        lastCheck: new Date(),
        connectionCount: 0
      };

      this.activeTunnels.set(config.name, tunnel);

      // Setup auto-reconnect if enabled
      if (config.autoReconnect) {
        this.setupTunnelAutoReconnect(tunnel);
      }

      logger.info('Persistent tunnel created', {
        name: config.name,
        pid: tunnel.pid,
        localPort: config.localPort
      });

      return tunnel;

    } catch (error) {
      logger.error('Failed to create persistent tunnel', {
        name: config.name,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * List all active tunnels
   */
  public getActiveTunnels(): ActiveTunnel[] {
    return Array.from(this.activeTunnels.values());
  }

  /**
   * Close specific tunnel
   */
  public async closeTunnel(tunnelName: string): Promise<boolean> {
    const tunnel = this.activeTunnels.get(tunnelName);
    if (!tunnel) {
      return false;
    }

    try {
      process.kill(tunnel.pid, 'SIGTERM');
      this.activeTunnels.delete(tunnelName);

      logger.info('Tunnel closed', { name: tunnelName, pid: tunnel.pid });
      return true;

    } catch (error) {
      logger.error('Failed to close tunnel', {
        name: tunnelName,
        error: error instanceof Error ? error.message : String(error)
      });
      return false;
    }
  }

  /**
   * Create SSH proxy (SOCKS4/5, HTTP, or dynamic port forwarding)
   */
  public async createProxy(config: SSHProxyConfig): Promise<ActiveProxy> {
    const existingProxy = this.activeProxies.get(config.name);
    if (existingProxy && existingProxy.status === 'active') {
      logger.info('Proxy already active', { name: config.name });
      return existingProxy;
    }

    const sshHost = TAILSCALE_NODES[config.sshHost];
    if (!sshHost) {
      throw new Error(`Unknown SSH host: ${config.sshHost}`);
    }

    logger.info('Creating SSH proxy', {
      name: config.name,
      type: config.type,
      localPort: config.localPort,
      sshHost: config.sshHost
    });

    try {
      const proxyCommand = this.buildProxyCommand(config, sshHost);

      const process = spawn('ssh', proxyCommand, {
        stdio: ['ignore', 'pipe', 'pipe'],
        detached: true
      });

      // Wait to verify proxy started successfully
      await new Promise((resolve, reject) => {
        const timeout = setTimeout(() => {
          if (process.pid) {
            resolve(process.pid);
          } else {
            reject(new Error('Proxy failed to start'));
          }
        }, 3000);

        process.on('error', (error) => {
          clearTimeout(timeout);
          reject(error);
        });

        process.on('exit', (code) => {
          if (code !== 0) {
            clearTimeout(timeout);
            reject(new Error(`Proxy exited with code ${code}`));
          }
        });
      });

      const proxyUrl = this.generateProxyUrl(config);
      const proxy: ActiveProxy = {
        ...config,
        pid: process.pid!,
        status: 'active',
        createdAt: new Date(),
        lastCheck: new Date(),
        proxyUrl
      };

      this.activeProxies.set(config.name, proxy);

      if (config.autoReconnect) {
        this.setupProxyAutoReconnect(proxy);
      }

      logger.info('SSH proxy created', {
        name: config.name,
        pid: proxy.pid,
        proxyUrl: proxy.proxyUrl
      });

      return proxy;

    } catch (error) {
      logger.error('Failed to create SSH proxy', {
        name: config.name,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * List all active proxies
   */
  public getActiveProxies(): ActiveProxy[] {
    return Array.from(this.activeProxies.values());
  }

  /**
   * Close specific proxy
   */
  public async closeProxy(proxyName: string): Promise<boolean> {
    const proxy = this.activeProxies.get(proxyName);
    if (!proxy) {
      return false;
    }

    try {
      process.kill(proxy.pid, 'SIGTERM');
      this.activeProxies.delete(proxyName);

      logger.info('Proxy closed', { name: proxyName, pid: proxy.pid });
      return true;

    } catch (error) {
      logger.error('Failed to close proxy', {
        name: proxyName,
        error: error instanceof Error ? error.message : String(error)
      });
      return false;
    }
  }

  /**
   * Create reverse tunnel (remote port forwarding)
   */
  public async createReverseTunnel(config: ReverseTunnelConfig): Promise<any> {
    const existingTunnel = this.activeReverseTunnels.get(config.name);
    if (existingTunnel && existingTunnel.status === 'active') {
      logger.info('Reverse tunnel already active', { name: config.name });
      return existingTunnel;
    }

    const sshHost = TAILSCALE_NODES[config.sshHost];
    if (!sshHost) {
      throw new Error(`Unknown SSH host: ${config.sshHost}`);
    }

    logger.info('Creating reverse tunnel', {
      name: config.name,
      remotePort: config.remotePort,
      localHost: config.localHost,
      localPort: config.localPort,
      sshHost: config.sshHost
    });

    try {
      const tunnelCommand = this.buildReverseTunnelCommand(config, sshHost);

      const process = spawn('ssh', tunnelCommand, {
        stdio: ['ignore', 'pipe', 'pipe'],
        detached: true
      });

      // Wait to verify tunnel started successfully
      await new Promise((resolve, reject) => {
        const timeout = setTimeout(() => {
          if (process.pid) {
            resolve(process.pid);
          } else {
            reject(new Error('Reverse tunnel failed to start'));
          }
        }, 3000);

        process.on('error', (error) => {
          clearTimeout(timeout);
          reject(error);
        });

        process.on('exit', (code) => {
          if (code !== 0) {
            clearTimeout(timeout);
            reject(new Error(`Reverse tunnel exited with code ${code}`));
          }
        });
      });

      const reverseTunnel = {
        ...config,
        pid: process.pid!,
        status: 'active',
        createdAt: new Date(),
        lastCheck: new Date()
      };

      this.activeReverseTunnels.set(config.name, reverseTunnel);

      logger.info('Reverse tunnel created', {
        name: config.name,
        pid: reverseTunnel.pid,
        remotePort: config.remotePort
      });

      return reverseTunnel;

    } catch (error) {
      logger.error('Failed to create reverse tunnel', {
        name: config.name,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Test connectivity to all nodes
   */
  public async testConnectivity(): Promise<ConnectivityReport> {
    const results: NodeConnectivityResult[] = [];

    for (const [nodeName, node] of Object.entries(TAILSCALE_NODES)) {
      const result = await this.testNodeConnectivity(nodeName);
      results.push(result);
    }

    const healthy = results.filter(r => r.status === 'healthy').length;
    const total = results.length;

    return {
      overall: healthy === total ? 'healthy' : healthy === 0 ? 'unhealthy' : 'partial',
      healthyNodes: healthy,
      totalNodes: total,
      timestamp: new Date(),
      results
    };
  }

  /**
   * Optimize SSH connection paths using your multiplexing setup
   */
  public async optimizeConnections(): Promise<ConnectionOptimizationReport> {
    logger.info('Analyzing SSH connection optimization opportunities');

    const sessions = await this.getSessionStatus();
    const suggestions: OptimizationSuggestion[] = [];

    // Check for stale multiplexed connections
    const staleSessions = sessions.filter(s =>
      s.status === 'active' &&
      s.lastActivity &&
      Date.now() - s.lastActivity.getTime() > 30 * 60 * 1000 // 30 minutes
    );

    if (staleSessions.length > 0) {
      suggestions.push({
        type: 'cleanup_stale_sessions',
        description: 'Clean up stale multiplexed sessions to free resources',
        impact: 'performance',
        action: `Close ${staleSessions.length} stale sessions`,
        targets: staleSessions.map(s => s.target)
      });
    }

    // Check for non-multiplexed connections to nodes other than jump host
    const nonMultiplexed = sessions.filter(s =>
      s.target !== this.sshConfig.jumpHost &&
      !s.controlSocket
    );

    if (nonMultiplexed.length > 0) {
      suggestions.push({
        type: 'enable_multiplexing',
        description: 'Enable multiplexing for better connection reuse',
        impact: 'performance',
        action: 'Use multiplexed connections',
        targets: nonMultiplexed.map(s => s.target)
      });
    }

    // Pre-warm jump host connection if not active
    const jumpHostSession = sessions.find(s => s.target === this.sshConfig.jumpHost);
    if (!jumpHostSession || jumpHostSession.status !== 'active') {
      suggestions.push({
        type: 'prewarm_jump_host',
        description: 'Pre-warm jump host connection for faster subsequent connections',
        impact: 'latency',
        action: 'Establish persistent connection to jump host',
        targets: [this.sshConfig.jumpHost]
      });
    }

    return {
      totalSessions: sessions.length,
      activeSessions: sessions.filter(s => s.status === 'active').length,
      suggestions,
      timestamp: new Date()
    };
  }

  // Private helper methods

  private async checkSessionStatus(nodeName: string): Promise<SSHSessionInfo> {
    const node = TAILSCALE_NODES[nodeName];
    const controlSocket = this.getControlSocketPath(node.hostname);

    try {
      // Check if socket exists and is active
      const { stdout } = await execAsync(`ssh -O check ${node.hostname} 2>&1`);

      if (stdout.includes('Master running')) {
        return {
          target: nodeName,
          controlSocket,
          status: 'active',
          lastActivity: new Date(),
          connectionTime: await this.getSocketCreationTime(controlSocket)
        };
      }
    } catch (error) {
      // Socket check failed - connection not active
    }

    return {
      target: nodeName,
      controlSocket,
      status: 'inactive'
    };
  }

  private async checkMultiplexedConnection(nodeName: string): Promise<SSHSessionInfo> {
    const node = TAILSCALE_NODES[nodeName];

    try {
      const { stdout, stderr } = await execAsync(`ssh -O check ${node.hostname}`);

      if (stdout.includes('Master running') || stderr.includes('Master running')) {
        return {
          target: nodeName,
          controlSocket: this.getControlSocketPath(node.hostname),
          status: 'active',
          lastActivity: new Date()
        };
      }
    } catch (error) {
      // Not active
    }

    return {
      target: nodeName,
      controlSocket: this.getControlSocketPath(node.hostname),
      status: 'inactive'
    };
  }

  private async establishConnection(
    node: TailscaleNode,
    options: SSHConnectionOptions
  ): Promise<SSHConnectionResult> {
    const sshArgs = this.buildConnectionArgs(node, options);
    const sshCommand = `ssh ${sshArgs.join(' ')}`;

    logger.debug('Establishing SSH connection', {
      node: node.name,
      command: sshCommand
    });

    try {
      // For multiplexed connections, establish the master connection
      if (options.multiplexed) {
        await execAsync(`${sshCommand} -O check || ${sshCommand} -fN`);
      }

      return {
        success: true,
        target: node.name,
        method: options.useJumpHost ? 'jump-host' : 'direct',
        connectionTime: new Date(),
        socketPath: options.multiplexed ? this.getControlSocketPath(node.hostname) : undefined
      };

    } catch (error) {
      throw new Error(`Failed to establish connection: ${error instanceof Error ? error.message : String(error)}`);
    }
  }

  private buildSSHCommand(
    node: TailscaleNode,
    command: string,
    options: SSHConnectionOptions
  ): string {
    const args = this.buildConnectionArgs(node, options);
    const escapedCommand = command.replace(/'/g, "'\"'\"'");
    return `ssh ${args.join(' ')} '${escapedCommand}'`;
  }

  private buildConnectionArgs(node: TailscaleNode, options: SSHConnectionOptions): string[] {
    const args: string[] = [];

    // User
    if (options.user) {
      args.push(`-l ${options.user}`);
    }

    // Port
    if (options.port) {
      args.push(`-p ${options.port}`);
    }

    // Identity file
    if (options.keyPath) {
      args.push(`-i ${options.keyPath}`);
    }

    // Jump host (using your configuration)
    if (options.useJumpHost && options.jumpHost) {
      const jumpNode = TAILSCALE_NODES[options.jumpHost];
      if (jumpNode) {
        args.push(`-J ${options.user || this.sshConfig.defaultUser}@${jumpNode.hostname}`);
      }
    }

    // Multiplexing (using your socket directory)
    if (options.multiplexed) {
      const socketPath = this.getControlSocketPath(node.hostname);
      args.push(`-o ControlMaster=auto`);
      args.push(`-o ControlPath=${socketPath}`);
      args.push(`-o ControlPersist=600`);
    }

    // Timeout
    if (options.timeout) {
      args.push(`-o ConnectTimeout=${options.timeout}`);
    }

    // Other standard options from your SSH config
    args.push(`-o ServerAliveInterval=60`);
    args.push(`-o ServerAliveCountMax=3`);
    args.push(`-o TCPKeepAlive=yes`);
    args.push(`-o AddKeysToAgent=yes`);
    args.push(`-o IdentitiesOnly=yes`);
    args.push(`-o Compression=yes`);
    args.push(`-o HashKnownHosts=no`);

    // Agent forwarding
    if (options.forwardAgent) {
      args.push(`-A`);
    }

    // Target hostname
    args.push(node.hostname);

    return args;
  }

  private buildTunnelCommand(config: SSHTunnelConfig, sshHost: TailscaleNode): string[] {
    const args = [
      '-N', // Don't execute remote command
      '-T', // Don't allocate TTY
      '-L', `${config.localPort}:${config.remoteHost}:${config.remotePort}`,
      '-o', 'ExitOnForwardFailure=yes',
      '-o', 'ServerAliveInterval=30',
      '-o', 'ServerAliveCountMax=3'
    ];

    // Use your SSH configuration
    if (this.sshConfig.defaultKeyPath) {
      args.push('-i', this.sshConfig.defaultKeyPath);
    }

    // Use jump host if not connecting to jump host itself
    if (config.sshHost !== this.sshConfig.jumpHost) {
      const jumpNode = TAILSCALE_NODES[this.sshConfig.jumpHost];
      if (jumpNode) {
        args.push('-J', `${this.sshConfig.defaultUser}@${jumpNode.hostname}`);
      }
    }

    args.push(`${this.sshConfig.defaultUser}@${sshHost.hostname}`);

    return args;
  }

  private getControlSocketPath(hostname: string): string {
    const socketName = hostname.replace(/[^a-zA-Z0-9.-]/g, '_');
    return `${this.sshConfig.socketDir}/${this.sshConfig.defaultUser}@${socketName}-22`;
  }

  private async findAdditionalSockets(): Promise<SSHSessionInfo[]> {
    try {
      const { stdout } = await execAsync(`find ${this.sshConfig.socketDir} -name "*.sock" -o -name "*-22" 2>/dev/null || true`);

      return stdout.split('\n')
        .filter(path => path.trim())
        .map(socketPath => ({
          target: this.extractTargetFromSocket(socketPath),
          controlSocket: socketPath,
          status: 'active' as const,
          lastActivity: new Date()
        }));
    } catch {
      return [];
    }
  }

  private extractTargetFromSocket(socketPath: string): string {
    const filename = socketPath.split('/').pop() || '';
    const match = filename.match(/^.+@(.+?)-\d+$/);
    return match ? match[1] : filename;
  }

  private async getSocketCreationTime(socketPath: string): Promise<Date> {
    try {
      const { stdout } = await execAsync(`stat -c %Y "${socketPath}" 2>/dev/null || stat -f %m "${socketPath}"`);
      return new Date(parseInt(stdout.trim()) * 1000);
    } catch {
      return new Date();
    }
  }

  private async testNodeConnectivity(nodeName: string): Promise<NodeConnectivityResult> {
    const node = TAILSCALE_NODES[nodeName];
    const startTime = Date.now();

    try {
      // Test basic SSH connectivity
      const result = await this.executeCommand(nodeName, 'echo "SSH_OK"', { timeout: 10 });
      const duration = Date.now() - startTime;

      if (result.success && result.stdout.includes('SSH_OK')) {
        return {
          node: nodeName,
          hostname: node.hostname,
          ip: node.ip,
          status: 'healthy',
          latency: duration,
          method: 'ssh',
          timestamp: new Date()
        };
      } else {
        return {
          node: nodeName,
          hostname: node.hostname,
          ip: node.ip,
          status: 'unhealthy',
          latency: duration,
          method: 'ssh',
          error: result.stderr || 'SSH test failed',
          timestamp: new Date()
        };
      }
    } catch (error) {
      return {
        node: nodeName,
        hostname: node.hostname,
        ip: node.ip,
        status: 'unreachable',
        latency: Date.now() - startTime,
        method: 'ssh',
        error: error instanceof Error ? error.message : String(error),
        timestamp: new Date()
      };
    }
  }

  private setupTunnelAutoReconnect(tunnel: ActiveTunnel): void {
    const checkInterval = 30000; // 30 seconds

    const monitor = setInterval(async () => {
      try {
        // Check if process is still running
        process.kill(tunnel.pid, 0); // Signal 0 checks if process exists

        // Update last check time
        const updatedTunnel: ActiveTunnel = {
          ...tunnel,
          lastCheck: new Date()
        };
        this.activeTunnels.set(tunnel.name, updatedTunnel);
      } catch (error) {
        logger.warn('Tunnel process died, attempting reconnection', {
          name: tunnel.name,
          pid: tunnel.pid
        });

        // Remove dead tunnel
        this.activeTunnels.delete(tunnel.name);
        clearInterval(monitor);

        // Attempt reconnection
        if (tunnel.autoReconnect) {
          try {
            await this.createPersistentTunnel(tunnel);
            logger.info('Tunnel reconnected successfully', { name: tunnel.name });
          } catch (reconnectError) {
            logger.error('Failed to reconnect tunnel', {
              name: tunnel.name,
              error: reconnectError instanceof Error ? reconnectError.message : String(reconnectError)
            });
          }
        }
      }
    }, checkInterval);
  }

  private startTunnelMonitoring(): void {
    // Monitor tunnel health every minute
    setInterval(() => {
      this.monitorTunnelHealth();
    }, 60000);
  }

  private async monitorTunnelHealth(): Promise<void> {
    for (const [name, tunnel] of this.activeTunnels) {
      try {
        // Check if process still exists
        process.kill(tunnel.pid, 0);
        const updatedTunnel: ActiveTunnel = { ...tunnel, status: 'active' };
        this.activeTunnels.set(name, updatedTunnel);
      } catch {
        const updatedTunnel: ActiveTunnel = { ...tunnel, status: 'inactive' };
        this.activeTunnels.set(name, updatedTunnel);
        logger.warn('Tunnel process no longer exists', {
          name,
          pid: tunnel.pid
        });
      }
    }

    // Also monitor proxy health
    for (const [name, proxy] of this.activeProxies) {
      try {
        process.kill(proxy.pid, 0);
        const updatedProxy: ActiveProxy = { ...proxy, status: 'active' };
        this.activeProxies.set(name, updatedProxy);
      } catch {
        const updatedProxy: ActiveProxy = { ...proxy, status: 'inactive' };
        this.activeProxies.set(name, updatedProxy);
        logger.warn('Proxy process no longer exists', {
          name,
          pid: proxy.pid
        });
      }
    }
  }

  private buildProxyCommand(config: SSHProxyConfig, sshHost: TailscaleNode): string[] {
    const args = [
      '-N', // Don't execute remote command
      '-T', // Don't allocate TTY
      '-o', 'ExitOnForwardFailure=yes',
      '-o', 'ServerAliveInterval=30',
      '-o', 'ServerAliveCountMax=3'
    ];

    const bindAddress = config.bindAddress || 'localhost';

    switch (config.type) {
      case 'socks4':
      case 'socks5':
        // Dynamic port forwarding (SOCKS proxy)
        args.push('-D', `${bindAddress}:${config.localPort}`);
        break;

      case 'dynamic':
        // Dynamic port forwarding with automatic SOCKS5/4
        args.push('-D', `${bindAddress}:${config.localPort}`);
        break;

      case 'http':
        // HTTP proxy via local tunneling + proxy server
        // This would require an HTTP proxy server running on the remote host
        if (config.remoteHost && config.remotePort) {
          args.push('-L', `${bindAddress}:${config.localPort}:${config.remoteHost}:${config.remotePort}`);
        } else {
          throw new Error('HTTP proxy requires remoteHost and remotePort configuration');
        }
        break;

      default:
        throw new Error(`Unsupported proxy type: ${config.type}`);
    }

    // Use your SSH configuration
    if (this.sshConfig.defaultKeyPath) {
      args.push('-i', this.sshConfig.defaultKeyPath);
    }

    // Use jump host if not connecting to jump host itself
    if (config.sshHost !== this.sshConfig.jumpHost) {
      const jumpNode = TAILSCALE_NODES[this.sshConfig.jumpHost];
      if (jumpNode) {
        args.push('-J', `${this.sshConfig.defaultUser}@${jumpNode.hostname}`);
      }
    }

    args.push(`${this.sshConfig.defaultUser}@${sshHost.hostname}`);

    return args;
  }

  private generateProxyUrl(config: SSHProxyConfig): string {
    const bindAddress = config.bindAddress || 'localhost';

    switch (config.type) {
      case 'socks4':
        return `socks4://${bindAddress}:${config.localPort}`;
      case 'socks5':
        return `socks5://${bindAddress}:${config.localPort}`;
      case 'dynamic':
        return `socks5://${bindAddress}:${config.localPort}`; // Default to SOCKS5
      case 'http':
        return `http://${bindAddress}:${config.localPort}`;
      default:
        return `${bindAddress}:${config.localPort}`;
    }
  }

  private buildReverseTunnelCommand(config: ReverseTunnelConfig, sshHost: TailscaleNode): string[] {
    const args = [
      '-N', // Don't execute remote command
      '-T', // Don't allocate TTY
      '-o', 'ExitOnForwardFailure=yes',
      '-o', 'ServerAliveInterval=30',
      '-o', 'ServerAliveCountMax=3'
    ];

    const bindAddress = config.bindAddress || '*';

    // Reverse tunnel: -R [bind_address:]port:host:hostport
    args.push('-R', `${bindAddress}:${config.remotePort}:${config.localHost}:${config.localPort}`);

    // Use your SSH configuration
    if (this.sshConfig.defaultKeyPath) {
      args.push('-i', this.sshConfig.defaultKeyPath);
    }

    // Use jump host if not connecting to jump host itself
    if (config.sshHost !== this.sshConfig.jumpHost) {
      const jumpNode = TAILSCALE_NODES[this.sshConfig.jumpHost];
      if (jumpNode) {
        args.push('-J', `${this.sshConfig.defaultUser}@${jumpNode.hostname}`);
      }
    }

    args.push(`${this.sshConfig.defaultUser}@${sshHost.hostname}`);

    return args;
  }

  private setupProxyAutoReconnect(proxy: ActiveProxy): void {
    const checkInterval = 30000; // 30 seconds

    const monitor = setInterval(async () => {
      try {
        // Check if process is still running
        process.kill(proxy.pid, 0); // Signal 0 checks if process exists

        // Update last check time
        const updatedProxy: ActiveProxy = {
          ...proxy,
          lastCheck: new Date()
        };
        this.activeProxies.set(proxy.name, updatedProxy);
      } catch (error) {
        logger.warn('Proxy process died, attempting reconnection', {
          name: proxy.name,
          pid: proxy.pid
        });

        // Remove dead proxy
        this.activeProxies.delete(proxy.name);
        clearInterval(monitor);

        // Attempt reconnection
        if (proxy.autoReconnect) {
          try {
            await this.createProxy(proxy);
            logger.info('Proxy reconnected successfully', { name: proxy.name });
          } catch (reconnectError) {
            logger.error('Failed to reconnect proxy', {
              name: proxy.name,
              error: reconnectError instanceof Error ? reconnectError.message : String(reconnectError)
            });
          }
        }
      }
    }, checkInterval);
  }

  public async cleanup(): Promise<void> {
    // Close all active tunnels, proxies, and reverse tunnels
    for (const tunnel of this.activeTunnels.values()) {
      await this.closeTunnel(tunnel.name);
    }

    for (const proxy of this.activeProxies.values()) {
      await this.closeProxy(proxy.name);
    }

    for (const [name, reverseTunnel] of this.activeReverseTunnels) {
      try {
        process.kill(reverseTunnel.pid, 'SIGTERM');
        this.activeReverseTunnels.delete(name);
      } catch (error) {
        logger.warn('Failed to close reverse tunnel during cleanup', { name, error });
      }
    }

    logger.info('SSH session manager cleanup completed');
  }
}

// Type definitions

interface SSHSessionConfig {
  readonly defaultUser: string;
  readonly defaultKeyPath: string;
  readonly socketDir: string;
  readonly jumpHost: string;
  readonly connectionTimeout: number;
  readonly keepAlive: boolean;
  readonly multiplexing: boolean;
}

interface SSHConnectionResult {
  readonly success: boolean;
  readonly target: string;
  readonly method: 'direct' | 'jump-host' | 'multiplexed';
  readonly connectionTime: Date;
  readonly socketPath?: string;
  readonly error?: string;
}

interface SSHCommandResult {
  readonly success: boolean;
  readonly stdout: string;
  readonly stderr: string;
  readonly exitCode: number;
  readonly duration: number;
  readonly command: string;
}

interface NodeConnectivityResult {
  readonly node: string;
  readonly hostname: string;
  readonly ip: string;
  readonly status: 'healthy' | 'unhealthy' | 'unreachable';
  readonly latency: number;
  readonly method: string;
  readonly error?: string;
  readonly timestamp: Date;
}

interface ConnectivityReport {
  readonly overall: 'healthy' | 'unhealthy' | 'partial';
  readonly healthyNodes: number;
  readonly totalNodes: number;
  readonly timestamp: Date;
  readonly results: NodeConnectivityResult[];
}

interface OptimizationSuggestion {
  readonly type: string;
  readonly description: string;
  readonly impact: 'performance' | 'latency' | 'security' | 'reliability';
  readonly action: string;
  readonly targets: string[];
}

interface ConnectionOptimizationReport {
  readonly totalSessions: number;
  readonly activeSessions: number;
  readonly suggestions: OptimizationSuggestion[];
  readonly timestamp: Date;
}