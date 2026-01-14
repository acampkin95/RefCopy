import { logger } from '../utils/logger.js';
import type { SSHSessionManager } from './sshSessionManager.js';

// Ubuntu Systems Administration Types

export interface SystemInfo {
  readonly hostname: string;
  readonly osVersion: string;
  readonly kernelVersion: string;
  readonly uptime: string;
  readonly loadAverage: string[];
  readonly architecture: string;
  readonly totalMemoryMb: number;
  readonly availableMemoryMb: number;
  readonly memoryUsagePercent: number;
  readonly diskUsage: Array<{
    readonly filesystem: string;
    readonly size: string;
    readonly used: string;
    readonly available: string;
    readonly usePercent: string;
    readonly mountPoint: string;
  }>;
  readonly cpuInfo: {
    readonly model: string;
    readonly cores: number;
    readonly threads: number;
    readonly frequency: string;
  };
  readonly networkInterfaces: Array<{
    readonly interface: string;
    readonly ip: string;
    readonly netmask: string;
    readonly broadcast?: string;
    readonly mac?: string;
    readonly state: string;
  }>;
}

export interface ServiceStatus {
  readonly name: string;
  readonly status: 'active' | 'inactive' | 'failed' | 'unknown';
  readonly enabled: boolean;
  readonly running: boolean;
  readonly pid?: number;
  readonly memoryMb?: number;
  readonly cpuPercent?: number;
  readonly description?: string;
  readonly mainProcess?: string;
  readonly activeTime?: string;
}

export interface UserAccount {
  readonly username: string;
  readonly uid: number;
  readonly gid: number;
  readonly home: string;
  readonly shell: string;
  readonly groups: string[];
  readonly lastLogin?: Date;
  readonly locked: boolean;
  readonly passwordExpiry?: Date;
  readonly sudoAccess: boolean;
}

export interface PackageInfo {
  readonly name: string;
  readonly version: string;
  readonly description: string;
  readonly status: 'installed' | 'upgradable' | 'held';
  readonly size?: string;
  readonly section?: string;
  readonly priority?: string;
  readonly dependencies?: string[];
}

export interface SecurityAudit {
  readonly timestamp: Date;
  readonly hostname: string;
  readonly findings: Array<{
    readonly category: 'critical' | 'high' | 'medium' | 'low' | 'info';
    readonly title: string;
    readonly description: string;
    readonly recommendation: string;
    readonly affectedServices?: string[];
    readonly cveIds?: string[];
  }>;
  readonly scores: {
    readonly overall: number;
    readonly services: number;
    readonly network: number;
    readonly packages: number;
    readonly permissions: number;
  };
  readonly summary: {
    readonly critical: number;
    readonly high: number;
    readonly medium: number;
    readonly low: number;
    readonly total: number;
  };
}

export interface ProcessInfo {
  readonly pid: number;
  readonly ppid: number;
  readonly user: string;
  readonly command: string;
  readonly cpuPercent: number;
  readonly memoryMb: number;
  readonly memoryPercent: number;
  readonly startTime: string;
  readonly status: string;
  readonly ports?: string[];
}

export interface NetworkConnection {
  readonly protocol: 'tcp' | 'udp' | 'tcp6' | 'udp6';
  readonly localAddress: string;
  readonly localPort: number;
  readonly remoteAddress?: string;
  readonly remotePort?: number;
  readonly state: string;
  readonly pid?: number;
  readonly processName?: string;
}

export interface FirewallRule {
  readonly num: number;
  readonly target: string;
  readonly protocol: string;
  readonly port?: string;
  readonly source?: string;
  readonly destination?: string;
  readonly action: 'ALLOW' | 'DENY' | 'REJECT';
}

export interface SystemMetrics {
  readonly timestamp: Date;
  readonly hostname: string;
  readonly cpu: {
    readonly usage: number;
    readonly loadAverage1: number;
    readonly loadAverage5: number;
    readonly loadAverage15: number;
  };
  readonly memory: {
    readonly total: number;
    readonly used: number;
    readonly available: number;
    readonly usage: number;
    readonly swap: {
      readonly total: number;
      readonly used: number;
      readonly usage: number;
    };
  };
  readonly disk: {
    readonly ioReads: number;
    readonly ioWrites: number;
    readonly ioTime: number;
  };
  readonly network: {
    readonly bytesIn: number;
    readonly bytesOut: number;
    readonly packetsIn: number;
    readonly packetsOut: number;
  };
}

export interface PortMapping {
  readonly protocol: 'tcp' | 'udp';
  readonly internalPort: number;
  readonly externalPort: number;
  readonly internalHost: string;
  readonly externalHost: string;
  readonly description?: string;
  readonly enabled: boolean;
}

export interface NetworkInterface {
  readonly name: string;
  readonly type: 'ethernet' | 'wireless' | 'loopback' | 'bridge' | 'docker' | 'tailscale';
  readonly state: 'up' | 'down';
  readonly ipAddresses: Array<{
    readonly address: string;
    readonly netmask: string;
    readonly family: 'inet' | 'inet6';
    readonly scope: string;
  }>;
  readonly macAddress?: string;
  readonly mtu: number;
  readonly rxBytes: number;
  readonly txBytes: number;
  readonly rxPackets: number;
  readonly txPackets: number;
}

export interface DockerNetwork {
  readonly id: string;
  readonly name: string;
  readonly driver: string;
  readonly scope: string;
  readonly internal: boolean;
  readonly attachable: boolean;
  readonly ingress: boolean;
  readonly ipam: {
    readonly driver: string;
    readonly config: Array<{
      readonly subnet: string;
      readonly gateway?: string;
    }>;
  };
  readonly containers: Array<{
    readonly id: string;
    readonly name: string;
    readonly ipv4Address: string;
    readonly ipv6Address?: string;
    readonly macAddress: string;
  }>;
}

export interface TraefikConfiguration {
  readonly version: string;
  readonly status: 'running' | 'stopped' | 'error';
  readonly dashboard: {
    readonly enabled: boolean;
    readonly url?: string;
    readonly port?: number;
  };
  readonly entrypoints: Array<{
    readonly name: string;
    readonly address: string;
    readonly protocol: 'http' | 'https' | 'tcp' | 'udp';
  }>;
  readonly routers: Array<{
    readonly name: string;
    readonly rule: string;
    readonly service: string;
    readonly tls: boolean;
    readonly middlewares: string[];
  }>;
  readonly services: Array<{
    readonly name: string;
    readonly loadBalancer: {
      readonly servers: Array<{
        readonly url: string;
        readonly weight?: number;
      }>;
    };
  }>;
}

export interface UbuntuSystemsAdminConfig {
  readonly defaultTimeout: number;
  readonly enableMetricsCollection: boolean;
  readonly securityAuditLevel: 'basic' | 'standard' | 'comprehensive';
  readonly allowedCommands: string[];
  readonly restrictedPaths: string[];
}

/**
 * Ubuntu Systems Administration Service
 * Provides comprehensive Ubuntu server management through SSH infrastructure
 */
export class UbuntuSystemsAdminService {
  private readonly config: UbuntuSystemsAdminConfig;
  private readonly sshManager: SSHSessionManager;

  constructor(sshManager: SSHSessionManager, config: Partial<UbuntuSystemsAdminConfig> = {}) {
    this.sshManager = sshManager;
    this.config = {
      defaultTimeout: config.defaultTimeout || 30,
      enableMetricsCollection: config.enableMetricsCollection ?? true,
      securityAuditLevel: config.securityAuditLevel || 'standard',
      allowedCommands: config.allowedCommands || [
        'systemctl', 'service', 'ps', 'top', 'htop', 'free', 'df', 'lsof',
        'netstat', 'ss', 'iptables', 'ufw', 'apt', 'dpkg', 'who', 'w',
        'last', 'lastlog', 'id', 'groups', 'passwd', 'usermod', 'userdel',
        'useradd', 'docker', 'docker-compose', 'journalctl'
      ],
      restrictedPaths: config.restrictedPaths || [
        '/etc/shadow', '/etc/gshadow', '/root/.ssh/id_*', '/home/*/.ssh/id_*'
      ]
    };

    logger.info('Ubuntu Systems Administration service initialized', {
      securityAuditLevel: this.config.securityAuditLevel,
      enableMetricsCollection: this.config.enableMetricsCollection
    });
  }

  /**
   * Get comprehensive system information
   */
  public async getSystemInfo(nodeName: string): Promise<SystemInfo> {
    try {
      logger.info('Gathering system information', { nodeName });

      const commands = [
        'hostname',
        'lsb_release -ds',
        'uname -r',
        'uptime',
        'uptime | awk \'{print $10, $11, $12}\'',
        'uname -m',
        'free -m',
        'df -h',
        'lscpu',
        'ip addr show'
      ];

      const results = await Promise.all(
        commands.map(cmd => this.executeCommand(nodeName, cmd))
      );

      const [
        hostname,
        osVersion,
        kernelVersion,
        uptimeRaw,
        loadAverage,
        architecture,
        memoryInfo,
        diskInfo,
        cpuInfo,
        networkInfo
      ] = results.map(r => r.stdout.trim());

      return {
        hostname,
        osVersion: osVersion.replace(/"/g, ''),
        kernelVersion,
        uptime: uptimeRaw.split(',')[0].replace('up ', ''),
        loadAverage: loadAverage.split(' ').filter(Boolean),
        architecture,
        ...this.parseMemoryInfo(memoryInfo),
        diskUsage: this.parseDiskInfo(diskInfo),
        cpuInfo: this.parseCpuInfo(cpuInfo),
        networkInterfaces: this.parseNetworkInfo(networkInfo)
      };

    } catch (error) {
      logger.error('Failed to get system information', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get status of all or specific services
   */
  public async getServiceStatus(nodeName: string, serviceName?: string): Promise<ServiceStatus[]> {
    try {
      logger.info('Getting service status', { nodeName, serviceName });

      let command: string;
      if (serviceName) {
        command = `systemctl show ${serviceName} --no-page`;
      } else {
        command = 'systemctl list-units --type=service --all --no-page';
      }

      const result = await this.executeCommand(nodeName, command);

      if (serviceName) {
        return [this.parseServiceInfo(result.stdout, serviceName)];
      } else {
        return this.parseServiceList(result.stdout);
      }

    } catch (error) {
      logger.error('Failed to get service status', {
        nodeName,
        serviceName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Manage service (start, stop, restart, enable, disable)
   */
  public async manageService(
    nodeName: string,
    serviceName: string,
    action: 'start' | 'stop' | 'restart' | 'reload' | 'enable' | 'disable'
  ): Promise<{ success: boolean; output: string; status: ServiceStatus }> {
    try {
      logger.info('Managing service', { nodeName, serviceName, action });

      const command = `systemctl ${action} ${serviceName}`;
      const result = await this.executeCommand(nodeName, command);

      // Get updated status
      const status = await this.getServiceStatus(nodeName, serviceName);

      return {
        success: result.success,
        output: result.stdout || result.stderr,
        status: status[0]
      };

    } catch (error) {
      logger.error('Failed to manage service', {
        nodeName,
        serviceName,
        action,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get running processes
   */
  public async getProcesses(nodeName: string, filter?: string): Promise<ProcessInfo[]> {
    try {
      logger.info('Getting process information', { nodeName, filter });

      let command = 'ps aux --sort=-%cpu | head -50';
      if (filter) {
        command = `ps aux | grep "${filter}" | grep -v grep`;
      }

      const result = await this.executeCommand(nodeName, command);
      return this.parseProcessInfo(result.stdout);

    } catch (error) {
      logger.error('Failed to get process information', {
        nodeName,
        filter,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get network connections and listening ports
   */
  public async getNetworkConnections(nodeName: string): Promise<NetworkConnection[]> {
    try {
      logger.info('Getting network connections', { nodeName });

      const command = 'ss -tulpn';
      const result = await this.executeCommand(nodeName, command);

      return this.parseNetworkConnections(result.stdout);

    } catch (error) {
      logger.error('Failed to get network connections', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get user accounts information
   */
  public async getUserAccounts(nodeName: string): Promise<UserAccount[]> {
    try {
      logger.info('Getting user accounts', { nodeName });

      const commands = [
        'getent passwd',
        'getent shadow',
        'lastlog',
        'id -Gn'
      ];

      const results = await Promise.all(
        commands.map(cmd => this.executeCommand(nodeName, cmd).catch(() => ({ stdout: '', stderr: '', success: false })))
      );

      return this.parseUserAccounts(results[0].stdout, results[1].stdout, results[2].stdout);

    } catch (error) {
      logger.error('Failed to get user accounts', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Manage user account
   */
  public async manageUser(
    nodeName: string,
    action: 'create' | 'delete' | 'modify' | 'lock' | 'unlock',
    username: string,
    options: {
      password?: string;
      groups?: string[];
      shell?: string;
      home?: string;
      sudo?: boolean;
    } = {}
  ): Promise<{ success: boolean; output: string }> {
    try {
      logger.info('Managing user account', { nodeName, action, username });

      let command: string;

      switch (action) {
        case 'create':
          command = `useradd -m ${username}`;
          if (options.shell) command += ` -s ${options.shell}`;
          if (options.home) command += ` -d ${options.home}`;
          break;

        case 'delete':
          command = `userdel -r ${username}`;
          break;

        case 'modify':
          command = `usermod ${username}`;
          if (options.groups) command += ` -G ${options.groups.join(',')}`;
          if (options.shell) command += ` -s ${options.shell}`;
          break;

        case 'lock':
          command = `usermod -L ${username}`;
          break;

        case 'unlock':
          command = `usermod -U ${username}`;
          break;

        default:
          throw new Error(`Unknown action: ${action}`);
      }

      const result = await this.executeCommand(nodeName, command);

      // Handle sudo access if requested
      if (action === 'create' && options.sudo) {
        await this.executeCommand(nodeName, `usermod -aG sudo ${username}`);
      }

      // Set password if provided
      if ((action === 'create' || action === 'modify') && options.password) {
        await this.executeCommand(nodeName, `echo '${username}:${options.password}' | chpasswd`);
      }

      return {
        success: result.success,
        output: result.stdout || result.stderr
      };

    } catch (error) {
      logger.error('Failed to manage user', {
        nodeName,
        action,
        username,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get installed packages
   */
  public async getPackages(nodeName: string, filter?: string): Promise<PackageInfo[]> {
    try {
      logger.info('Getting package information', { nodeName, filter });

      let command = 'dpkg-query -W -f="${Package}|${Version}|${Status}|${Installed-Size}|${Description}\\n"';
      if (filter) {
        command += ` | grep "${filter}"`;
      }

      const result = await this.executeCommand(nodeName, command);
      return this.parsePackageInfo(result.stdout);

    } catch (error) {
      logger.error('Failed to get package information', {
        nodeName,
        filter,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Manage packages (install, remove, update)
   */
  public async managePackages(
    nodeName: string,
    action: 'install' | 'remove' | 'update' | 'upgrade',
    packages?: string[]
  ): Promise<{ success: boolean; output: string }> {
    try {
      logger.info('Managing packages', { nodeName, action, packages });

      let command: string;

      switch (action) {
        case 'install':
          if (!packages || packages.length === 0) {
            throw new Error('Package names required for install action');
          }
          command = `apt-get install -y ${packages.join(' ')}`;
          break;

        case 'remove':
          if (!packages || packages.length === 0) {
            throw new Error('Package names required for remove action');
          }
          command = `apt-get remove -y ${packages.join(' ')}`;
          break;

        case 'update':
          command = 'apt-get update';
          break;

        case 'upgrade':
          command = 'apt-get upgrade -y';
          break;

        default:
          throw new Error(`Unknown action: ${action}`);
      }

      const result = await this.executeCommand(nodeName, command, { timeout: 300 }); // 5 minutes for package operations

      return {
        success: result.success,
        output: result.stdout || result.stderr
      };

    } catch (error) {
      logger.error('Failed to manage packages', {
        nodeName,
        action,
        packages,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get firewall rules (UFW)
   */
  public async getFirewallRules(nodeName: string): Promise<FirewallRule[]> {
    try {
      logger.info('Getting firewall rules', { nodeName });

      const command = 'ufw status numbered';
      const result = await this.executeCommand(nodeName, command);

      return this.parseFirewallRules(result.stdout);

    } catch (error) {
      logger.error('Failed to get firewall rules', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Manage firewall rules
   */
  public async manageFirewall(
    nodeName: string,
    action: 'enable' | 'disable' | 'allow' | 'deny' | 'delete',
    target?: string
  ): Promise<{ success: boolean; output: string }> {
    try {
      logger.info('Managing firewall', { nodeName, action, target });

      let command: string;

      switch (action) {
        case 'enable':
          command = 'ufw --force enable';
          break;

        case 'disable':
          command = 'ufw disable';
          break;

        case 'allow':
          if (!target) throw new Error('Target required for allow action');
          command = `ufw allow ${target}`;
          break;

        case 'deny':
          if (!target) throw new Error('Target required for deny action');
          command = `ufw deny ${target}`;
          break;

        case 'delete':
          if (!target) throw new Error('Rule number or target required for delete action');
          command = `ufw delete ${target}`;
          break;

        default:
          throw new Error(`Unknown action: ${action}`);
      }

      const result = await this.executeCommand(nodeName, command);

      return {
        success: result.success,
        output: result.stdout || result.stderr
      };

    } catch (error) {
      logger.error('Failed to manage firewall', {
        nodeName,
        action,
        target,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Collect real-time system metrics
   */
  public async getSystemMetrics(nodeName: string): Promise<SystemMetrics> {
    try {
      logger.info('Collecting system metrics', { nodeName });

      const commands = [
        'top -bn1 | grep "Cpu(s)" | awk \'{print $2}\' | cut -d\'%\' -f1',
        'uptime | awk -F\'load average:\' \'{ print $2 }\'',
        'free -m | grep "Mem:"',
        'free -m | grep "Swap:"',
        'iostat -x 1 1 | tail -n +4',
        'cat /proc/net/dev | tail -n +3'
      ];

      const results = await Promise.all(
        commands.map(cmd => this.executeCommand(nodeName, cmd))
      );

      return this.parseSystemMetrics(nodeName, results.map(r => r.stdout));

    } catch (error) {
      logger.error('Failed to collect system metrics', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get system logs
   */
  public async getSystemLogs(
    nodeName: string,
    service?: string,
    lines: number = 100,
    since?: string
  ): Promise<string[]> {
    try {
      logger.info('Getting system logs', { nodeName, service, lines, since });

      let command = 'journalctl --no-pager';
      if (service) command += ` -u ${service}`;
      if (since) command += ` --since="${since}"`;
      command += ` -n ${lines}`;

      const result = await this.executeCommand(nodeName, command);
      return result.stdout.split('\n').filter(line => line.trim().length > 0);

    } catch (error) {
      logger.error('Failed to get system logs', {
        nodeName,
        service,
        lines,
        since,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Perform comprehensive security audit
   */
  public async performSecurityAudit(
    nodeName: string,
    auditLevel: 'basic' | 'standard' | 'comprehensive' = 'standard'
  ): Promise<SecurityAudit> {
    try {
      logger.info('Starting security audit', { nodeName, auditLevel });

      const findings: SecurityAudit['findings'] = [];
      const timestamp = new Date();
      const hostname = (await this.executeCommand(nodeName, 'hostname')).stdout.trim();

      // Basic security checks (always performed)
      findings.push(...await this.auditBasicSecurity(nodeName));

      // Standard security checks
      if (auditLevel === 'standard' || auditLevel === 'comprehensive') {
        findings.push(...await this.auditSystemHardening(nodeName));
        findings.push(...await this.auditNetworkSecurity(nodeName));
        findings.push(...await this.auditFilePermissions(nodeName));
      }

      // Comprehensive security checks
      if (auditLevel === 'comprehensive') {
        findings.push(...await this.auditPackageVulnerabilities(nodeName));
        findings.push(...await this.auditUserSecurity(nodeName));
        findings.push(...await this.auditLogSecurity(nodeName));
      }

      const summary = this.calculateSecuritySummary(findings);
      const scores = this.calculateSecurityScores(findings);

      return {
        timestamp,
        hostname,
        findings,
        summary,
        scores
      };

    } catch (error) {
      logger.error('Security audit failed', {
        nodeName,
        auditLevel,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Check system hardening configuration
   */
  public async checkSystemHardening(nodeName: string): Promise<{
    score: number;
    checks: Array<{
      name: string;
      passed: boolean;
      description: string;
      recommendation?: string;
    }>;
  }> {
    try {
      logger.info('Checking system hardening', { nodeName });

      const checks = await this.auditSystemHardening(nodeName);
      const passed = checks.filter(c => c.category === 'info').length;
      const total = checks.length;
      const score = total > 0 ? Math.round((passed / total) * 100) : 0;

      return {
        score,
        checks: checks.map(check => ({
          name: check.title,
          passed: check.category === 'info',
          description: check.description,
          recommendation: check.recommendation
        }))
      };

    } catch (error) {
      logger.error('System hardening check failed', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Audit file permissions and ownership
   */
  public async auditFilePermissions(nodeName: string): Promise<SecurityAudit['findings']> {
    try {
      logger.info('Auditing file permissions', { nodeName });

      const findings: SecurityAudit['findings'] = [];

      // Check critical system files
      const criticalFiles = [
        '/etc/passwd',
        '/etc/shadow',
        '/etc/group',
        '/etc/sudoers',
        '/etc/ssh/sshd_config',
        '/etc/hosts',
        '/etc/fstab'
      ];

      for (const filePath of criticalFiles) {
        const result = await this.executeCommand(nodeName, `ls -la ${filePath} 2>/dev/null || echo "NOTFOUND"`);

        if (result.stdout.includes('NOTFOUND')) {
          findings.push({
            category: 'medium',
            title: `Missing critical file: ${filePath}`,
            description: `Critical system file ${filePath} is missing`,
            recommendation: `Verify system integrity and restore missing file if necessary`
          });
          continue;
        }

        const perms = this.parseFilePermissions(result.stdout);

        // Check for world-writable files
        if (perms.permissions.includes('w', 8)) { // Position 8 is world-writable
          findings.push({
            category: 'high',
            title: `World-writable critical file: ${filePath}`,
            description: `File ${filePath} is writable by all users, which poses a security risk`,
            recommendation: `Remove world-write permissions: chmod o-w ${filePath}`
          });
        }

        // Check ownership of critical files
        if (filePath === '/etc/shadow' && perms.owner !== 'root') {
          findings.push({
            category: 'critical',
            title: 'Incorrect shadow file ownership',
            description: `/etc/shadow is not owned by root (owner: ${perms.owner})`,
            recommendation: 'Change ownership to root: chown root:shadow /etc/shadow'
          });
        }
      }

      // Check for SUID/SGID binaries
      const suidResult = await this.executeCommand(nodeName, 'find /usr /bin /sbin -type f \\( -perm -4000 -o -perm -2000 \\) -ls 2>/dev/null | head -20');
      const suidFiles = suidResult.stdout.split('\n').filter(line => line.trim()).length;

      if (suidFiles > 15) {
        findings.push({
          category: 'medium',
          title: 'High number of SUID/SGID binaries',
          description: `Found ${suidFiles} SUID/SGID binaries, which could increase attack surface`,
          recommendation: 'Review and remove unnecessary SUID/SGID permissions'
        });
      }

      return findings;

    } catch (error) {
      logger.error('File permissions audit failed', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      return [{
        category: 'medium',
        title: 'File permissions audit failed',
        description: `Could not complete file permissions audit: ${error instanceof Error ? error.message : String(error)}`,
        recommendation: 'Investigate audit failure and retry'
      }];
    }
  }

  /**
   * Check for package vulnerabilities
   */
  public async checkPackageVulnerabilities(nodeName: string): Promise<{
    vulnerablePackages: number;
    criticalVulnerabilities: number;
    recommendations: string[];
  }> {
    try {
      logger.info('Checking package vulnerabilities', { nodeName });

      // Check for available security updates
      const updateResult = await this.executeCommand(nodeName, 'apt list --upgradable 2>/dev/null | grep -i security || echo "No security updates"');
      const securityUpdates = updateResult.stdout.includes('No security updates') ? 0 : updateResult.stdout.split('\n').length - 1;

      // Check for unattended upgrades configuration
      const unattendedResult = await this.executeCommand(nodeName, 'dpkg -l unattended-upgrades 2>/dev/null | grep "^ii" || echo "NOT_INSTALLED"');
      const hasUnattended = !unattendedResult.stdout.includes('NOT_INSTALLED');

      const recommendations: string[] = [];

      if (securityUpdates > 0) {
        recommendations.push(`Apply ${securityUpdates} available security updates`);
      }

      if (!hasUnattended) {
        recommendations.push('Install and configure unattended-upgrades for automatic security updates');
      }

      // Check package authentication
      const authResult = await this.executeCommand(nodeName, 'apt-key list 2>/dev/null | wc -l');
      const keyCount = parseInt(authResult.stdout.trim()) || 0;

      if (keyCount === 0) {
        recommendations.push('Configure package authentication keys');
      }

      return {
        vulnerablePackages: securityUpdates,
        criticalVulnerabilities: securityUpdates > 10 ? Math.floor(securityUpdates * 0.3) : 0,
        recommendations
      };

    } catch (error) {
      logger.error('Package vulnerability check failed', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      return {
        vulnerablePackages: 0,
        criticalVulnerabilities: 0,
        recommendations: ['Could not complete vulnerability assessment - investigate manually']
      };
    }
  }

  /**
   * Validate security policies and compliance
   */
  public async validateSecurityPolicies(nodeName: string): Promise<{
    compliance: {
      cis: number;
      nist: number;
      pci: number;
    };
    recommendations: string[];
  }> {
    try {
      logger.info('Validating security policies', { nodeName });

      const recommendations: string[] = [];
      let cisScore = 0;
      let nistScore = 0;
      let pciScore = 0;

      // CIS Controls checks
      const cisChecks = await this.validateCISControls(nodeName);
      cisScore = cisChecks.score;
      recommendations.push(...cisChecks.recommendations);

      // NIST Framework checks
      const nistChecks = await this.validateNISTFramework(nodeName);
      nistScore = nistChecks.score;

      // PCI DSS checks (basic)
      const pciChecks = await this.validatePCICompliance(nodeName);
      pciScore = pciChecks.score;

      return {
        compliance: {
          cis: cisScore,
          nist: nistScore,
          pci: pciScore
        },
        recommendations
      };

    } catch (error) {
      logger.error('Security policy validation failed', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      return {
        compliance: { cis: 0, nist: 0, pci: 0 },
        recommendations: ['Could not complete security policy validation']
      };
    }
  }

  /**
   * Get detailed network interface information
   */
  public async getNetworkInterfaces(nodeName: string): Promise<NetworkInterface[]> {
    try {
      logger.info('Getting detailed network interfaces', { nodeName });

      const commands = [
        'ip -json addr show',
        'cat /proc/net/dev'
      ];

      const results = await Promise.all(
        commands.map(cmd => this.executeCommand(nodeName, cmd))
      );

      const [ipAddrResult, netDevResult] = results;

      // Parse JSON output from ip command
      let interfaces: NetworkInterface[] = [];
      try {
        const ipData = JSON.parse(ipAddrResult.stdout);
        interfaces = await this.parseDetailedNetworkInterfaces(ipData, netDevResult.stdout);
      } catch (jsonError) {
        // Fallback to text parsing if JSON parsing fails
        logger.warn('JSON parsing failed, using fallback method', { nodeName });
        interfaces = await this.parseNetworkInterfacesFallback(nodeName);
      }

      return interfaces;

    } catch (error) {
      logger.error('Failed to get network interfaces', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Create or update port mapping (using iptables)
   */
  public async managePortMapping(
    nodeName: string,
    action: 'add' | 'remove' | 'list',
    mapping?: {
      protocol: 'tcp' | 'udp';
      externalPort: number;
      internalHost: string;
      internalPort: number;
      description?: string;
    }
  ): Promise<{ success: boolean; output: string; mappings?: PortMapping[] }> {
    try {
      logger.info('Managing port mapping', { nodeName, action, mapping });

      if (action === 'list') {
        const mappings = await this.getPortMappings(nodeName);
        return {
          success: true,
          output: `Found ${mappings.length} port mappings`,
          mappings
        };
      }

      if (!mapping) {
        throw new Error('Mapping configuration required for add/remove actions');
      }

      let command: string;
      const { protocol, externalPort, internalHost, internalPort } = mapping;

      if (action === 'add') {
        // Add DNAT rule for incoming traffic
        command = `iptables -t nat -A PREROUTING -p ${protocol} --dport ${externalPort} -j DNAT --to-destination ${internalHost}:${internalPort}`;
      } else {
        // Remove DNAT rule
        command = `iptables -t nat -D PREROUTING -p ${protocol} --dport ${externalPort} -j DNAT --to-destination ${internalHost}:${internalPort}`;
      }

      const result = await this.executeCommand(nodeName, command);

      return {
        success: result.success,
        output: result.stdout || result.stderr
      };

    } catch (error) {
      logger.error('Port mapping management failed', {
        nodeName,
        action,
        mapping,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get Docker network information
   */
  public async getDockerNetworks(nodeName: string): Promise<DockerNetwork[]> {
    try {
      logger.info('Getting Docker networks', { nodeName });

      const command = 'docker network ls --format "table {{.ID}}\\t{{.Name}}\\t{{.Driver}}\\t{{.Scope}}" && echo "---SEPARATOR---" && docker network inspect $(docker network ls -q) 2>/dev/null || echo "[]"';
      const result = await this.executeCommand(nodeName, command);

      const parts = result.stdout.split('---SEPARATOR---');
      const networkList = parts[0].trim();
      const networkDetails = parts[1].trim();

      let networks: DockerNetwork[] = [];

      try {
        const details = JSON.parse(networkDetails || '[]');
        networks = details.map((network: any) => this.parseDockerNetwork(network));
      } catch (parseError) {
        // Fallback: parse just the basic list
        networks = this.parseDockerNetworkList(networkList);
      }

      return networks;

    } catch (error) {
      logger.error('Failed to get Docker networks', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Manage Docker networks
   */
  public async manageDockerNetwork(
    nodeName: string,
    action: 'create' | 'remove' | 'connect' | 'disconnect',
    options: {
      networkName: string;
      driver?: string;
      subnet?: string;
      gateway?: string;
      containerName?: string;
      ip?: string;
    }
  ): Promise<{ success: boolean; output: string }> {
    try {
      logger.info('Managing Docker network', { nodeName, action, options });

      let command: string;
      const { networkName, driver, subnet, gateway, containerName, ip } = options;

      switch (action) {
        case 'create':
          command = `docker network create ${networkName}`;
          if (driver) command += ` --driver ${driver}`;
          if (subnet) command += ` --subnet=${subnet}`;
          if (gateway) command += ` --gateway=${gateway}`;
          break;

        case 'remove':
          command = `docker network rm ${networkName}`;
          break;

        case 'connect':
          if (!containerName) throw new Error('Container name required for connect action');
          command = `docker network connect ${networkName} ${containerName}`;
          if (ip) command += ` --ip ${ip}`;
          break;

        case 'disconnect':
          if (!containerName) throw new Error('Container name required for disconnect action');
          command = `docker network disconnect ${networkName} ${containerName}`;
          break;

        default:
          throw new Error(`Unknown action: ${action}`);
      }

      const result = await this.executeCommand(nodeName, command);

      return {
        success: result.success,
        output: result.stdout || result.stderr
      };

    } catch (error) {
      logger.error('Docker network management failed', {
        nodeName,
        action,
        options,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Get Traefik configuration and status
   */
  public async getTraefikConfiguration(nodeName: string): Promise<TraefikConfiguration> {
    try {
      logger.info('Getting Traefik configuration', { nodeName });

      const commands = [
        'docker ps --filter "name=traefik" --format "table {{.Names}}\\t{{.Status}}"',
        'docker exec traefik traefik version 2>/dev/null || echo "VERSION_UNKNOWN"',
        'curl -s http://localhost:8080/api/entrypoints 2>/dev/null || echo "[]"',
        'curl -s http://localhost:8080/api/http/routers 2>/dev/null || echo "[]"',
        'curl -s http://localhost:8080/api/http/services 2>/dev/null || echo "[]"'
      ];

      const results = await Promise.all(
        commands.map(cmd => this.executeCommand(nodeName, cmd).catch(() => ({ stdout: '', stderr: '', success: false })))
      );

      const [statusResult, versionResult, entrypointsResult, routersResult, servicesResult] = results;

      const status = this.parseTraefikStatus(statusResult.stdout);
      const version = this.parseTraefikVersion(versionResult.stdout);
      const entrypoints = this.parseTraefikEntrypoints(entrypointsResult.stdout);
      const routers = this.parseTraefikRouters(routersResult.stdout);
      const services = this.parseTraefikServices(servicesResult.stdout);

      return {
        version,
        status,
        dashboard: {
          enabled: entrypoints.some(ep => ep.name.includes('dashboard') || ep.address.includes(':8080')),
          url: status === 'running' ? 'http://localhost:8080' : undefined,
          port: 8080
        },
        entrypoints,
        routers,
        services
      };

    } catch (error) {
      logger.error('Failed to get Traefik configuration', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  /**
   * Configure advanced networking rules
   */
  public async configureNetworkRules(
    nodeName: string,
    rules: Array<{
      type: 'iptables' | 'ip-route' | 'bridge';
      action: 'add' | 'remove';
      rule: string;
      description?: string;
    }>
  ): Promise<{ success: boolean; results: Array<{ rule: string; success: boolean; output: string }> }> {
    try {
      logger.info('Configuring network rules', { nodeName, rulesCount: rules.length });

      const results: Array<{ rule: string; success: boolean; output: string }> = [];
      let overallSuccess = true;

      for (const rule of rules) {
        try {
          let command: string;

          switch (rule.type) {
            case 'iptables':
              command = rule.action === 'add' ?
                `iptables -A ${rule.rule}` :
                `iptables -D ${rule.rule}`;
              break;

            case 'ip-route':
              command = rule.action === 'add' ?
                `ip route add ${rule.rule}` :
                `ip route del ${rule.rule}`;
              break;

            case 'bridge':
              command = rule.action === 'add' ?
                `brctl ${rule.rule}` :
                `brctl del${rule.rule}`;
              break;

            default:
              throw new Error(`Unknown rule type: ${rule.type}`);
          }

          const result = await this.executeCommand(nodeName, command);

          results.push({
            rule: rule.rule,
            success: result.success,
            output: result.stdout || result.stderr
          });

          if (!result.success) {
            overallSuccess = false;
          }

        } catch (error) {
          results.push({
            rule: rule.rule,
            success: false,
            output: error instanceof Error ? error.message : String(error)
          });
          overallSuccess = false;
        }
      }

      return {
        success: overallSuccess,
        results
      };

    } catch (error) {
      logger.error('Network rules configuration failed', {
        nodeName,
        error: error instanceof Error ? error.message : String(error)
      });
      throw error;
    }
  }

  // Private helper methods

  private async executeCommand(
    nodeName: string,
    command: string,
    options: { timeout?: number } = {}
  ): Promise<{ stdout: string; stderr: string; success: boolean; exitCode: number }> {
    const timeout = options.timeout || this.config.defaultTimeout;

    return this.sshManager.executeCommand(nodeName, command, { timeout });
  }

  private parseMemoryInfo(memoryInfo: string): { totalMemoryMb: number; availableMemoryMb: number; memoryUsagePercent: number } {
    const lines = memoryInfo.split('\n');
    const memLine = lines.find(line => line.includes('Mem:'));

    if (!memLine) {
      return { totalMemoryMb: 0, availableMemoryMb: 0, memoryUsagePercent: 0 };
    }

    const parts = memLine.split(/\s+/);
    const total = parseInt(parts[1]);
    const available = parseInt(parts[6] || parts[3]); // available or free
    const usage = Math.round(((total - available) / total) * 100);

    return {
      totalMemoryMb: total,
      availableMemoryMb: available,
      memoryUsagePercent: usage
    };
  }

  private parseDiskInfo(diskInfo: string): SystemInfo['diskUsage'] {
    const lines = diskInfo.split('\n').slice(1); // Skip header
    return lines
      .filter(line => line.trim().length > 0)
      .map(line => {
        const parts = line.split(/\s+/);
        return {
          filesystem: parts[0],
          size: parts[1],
          used: parts[2],
          available: parts[3],
          usePercent: parts[4],
          mountPoint: parts[5]
        };
      });
  }

  private parseCpuInfo(cpuInfo: string): SystemInfo['cpuInfo'] {
    const lines = cpuInfo.split('\n');
    const modelLine = lines.find(line => line.includes('Model name:'));
    const coresLine = lines.find(line => line.includes('CPU(s):'));
    const threadsLine = lines.find(line => line.includes('Thread(s) per core:'));
    const freqLine = lines.find(line => line.includes('CPU MHz:'));

    const model = modelLine ? modelLine.split(':')[1].trim() : 'Unknown';
    const cores = coresLine ? parseInt(coresLine.split(':')[1].trim()) : 0;
    const threadsPerCore = threadsLine ? parseInt(threadsLine.split(':')[1].trim()) : 1;
    const frequency = freqLine ? freqLine.split(':')[1].trim() + ' MHz' : 'Unknown';

    return {
      model,
      cores,
      threads: cores * threadsPerCore,
      frequency
    };
  }

  private parseNetworkInfo(networkInfo: string): SystemInfo['networkInterfaces'] {
    const interfaces: SystemInfo['networkInterfaces'] = [];
    const blocks = networkInfo.split(/^\d+: /m).filter(block => block.trim().length > 0);

    for (const block of blocks) {
      const lines = block.split('\n');
      if (lines.length === 0) continue;

      const firstLine = lines[0];
      const ifaceMatch = firstLine.match(/^(\w+):/);
      if (!ifaceMatch) continue;

      const iface = ifaceMatch[1];
      const state = firstLine.includes('UP') ? 'UP' : 'DOWN';

      // Find IP address
      const inetLine = lines.find(line => line.trim().startsWith('inet '));
      if (!inetLine) continue;

      const inetMatch = inetLine.match(/inet ([0-9.]+)\/(\d+)/);
      if (!inetMatch) continue;

      const ip = inetMatch[1];
      const prefixLen = parseInt(inetMatch[2]);
      const netmask = this.prefixToNetmask(prefixLen);

      // Find MAC address
      const macLine = lines.find(line => line.trim().includes('link/ether'));
      const macMatch = macLine ? macLine.match(/([0-9a-f]{2}:[0-9a-f]{2}:[0-9a-f]{2}:[0-9a-f]{2}:[0-9a-f]{2}:[0-9a-f]{2})/i) : null;

      interfaces.push({
        interface: iface,
        ip,
        netmask,
        mac: macMatch ? macMatch[1] : undefined,
        state
      });
    }

    return interfaces;
  }

  private prefixToNetmask(prefix: number): string {
    const mask = (0xffffffff << (32 - prefix)) >>> 0;
    return [
      (mask >>> 24) & 0xff,
      (mask >>> 16) & 0xff,
      (mask >>> 8) & 0xff,
      mask & 0xff
    ].join('.');
  }

  private parseServiceInfo(output: string, serviceName: string): ServiceStatus {
    const lines = output.split('\n');
    const getProperty = (name: string): string => {
      const line = lines.find(l => l.startsWith(`${name}=`));
      return line ? line.split('=')[1] : '';
    };

    const activeState = getProperty('ActiveState');
    const subState = getProperty('SubState');
    const unitFileState = getProperty('UnitFileState');
    const description = getProperty('Description');
    const mainPid = getProperty('MainPID');
    const execMainStartTimestamp = getProperty('ExecMainStartTimestamp');

    const status = activeState === 'active' ? 'active' :
                  activeState === 'failed' ? 'failed' :
                  activeState === 'inactive' ? 'inactive' : 'unknown';

    return {
      name: serviceName,
      status: status as ServiceStatus['status'],
      enabled: unitFileState === 'enabled',
      running: subState === 'running',
      pid: mainPid !== '0' ? parseInt(mainPid) : undefined,
      description: description,
      activeTime: execMainStartTimestamp || undefined
    };
  }

  private parseServiceList(output: string): ServiceStatus[] {
    const lines = output.split('\n').slice(1); // Skip header
    const services: ServiceStatus[] = [];

    for (const line of lines) {
      if (!line.trim()) continue;

      const parts = line.trim().split(/\s+/);
      if (parts.length < 4) continue;

      const fullName = parts[0];
      if (!fullName.endsWith('.service')) continue;

      const name = fullName.replace('.service', '');
      const loadState = parts[1];
      const activeState = parts[2];
      const subState = parts[3];
      const description = parts.slice(4).join(' ');

      const status = activeState === 'active' ? 'active' :
                    activeState === 'failed' ? 'failed' :
                    activeState === 'inactive' ? 'inactive' : 'unknown';

      services.push({
        name,
        status: status as ServiceStatus['status'],
        enabled: loadState !== 'masked',
        running: subState === 'running',
        description
      });
    }

    return services;
  }

  private parseProcessInfo(output: string): ProcessInfo[] {
    const lines = output.split('\n').slice(1); // Skip header
    const processes: ProcessInfo[] = [];

    for (const line of lines) {
      if (!line.trim()) continue;

      const parts = line.trim().split(/\s+/);
      if (parts.length < 11) continue;

      processes.push({
        pid: parseInt(parts[1]),
        ppid: parseInt(parts[2]),
        user: parts[0],
        cpuPercent: parseFloat(parts[2]),
        memoryPercent: parseFloat(parts[3]),
        memoryMb: Math.round(parseFloat(parts[5]) / 1024), // Convert KB to MB
        startTime: parts[8],
        status: parts[7],
        command: parts.slice(10).join(' ')
      });
    }

    return processes;
  }

  private parseNetworkConnections(output: string): NetworkConnection[] {
    const lines = output.split('\n').slice(1); // Skip header
    const connections: NetworkConnection[] = [];

    for (const line of lines) {
      if (!line.trim()) continue;

      const parts = line.trim().split(/\s+/);
      if (parts.length < 5) continue;

      const protocol = parts[0].toLowerCase() as NetworkConnection['protocol'];
      const state = parts[1];
      const localAddr = parts[4];
      const remoteAddr = parts.length > 5 ? parts[5] : undefined;

      const [localAddress, localPortStr] = localAddr.includes(':') ?
        localAddr.split(':').slice(-2) : [localAddr, '0'];
      const localPort = parseInt(localPortStr) || 0;

      let remoteAddress: string | undefined;
      let remotePort: number | undefined;
      if (remoteAddr && remoteAddr !== '*:*' && remoteAddr.includes(':')) {
        const [remAddr, remPortStr] = remoteAddr.split(':').slice(-2);
        remoteAddress = remAddr;
        remotePort = parseInt(remPortStr) || undefined;
      }

      connections.push({
        protocol,
        localAddress,
        localPort,
        remoteAddress,
        remotePort,
        state
      });
    }

    return connections;
  }

  private parseUserAccounts(passwdOutput: string, shadowOutput: string, lastlogOutput: string): UserAccount[] {
    const passwdLines = passwdOutput.split('\n');
    const shadowLines = shadowOutput.split('\n');
    const users: UserAccount[] = [];

    for (const line of passwdLines) {
      if (!line.trim()) continue;

      const parts = line.split(':');
      if (parts.length < 7) continue;

      const username = parts[0];
      const uid = parseInt(parts[2]);
      const gid = parseInt(parts[3]);
      const home = parts[5];
      const shell = parts[6];

      // Find shadow entry
      const shadowLine = shadowLines.find(sl => sl.startsWith(`${username}:`));
      const locked = shadowLine ? shadowLine.split(':')[1].startsWith('!') : false;

      // Skip system accounts (uid < 1000) except root
      if (uid < 1000 && username !== 'root') continue;

      users.push({
        username,
        uid,
        gid,
        home,
        shell,
        groups: [], // Would need additional command to get groups
        locked,
        sudoAccess: false // Would need to check sudo group membership
      });
    }

    return users;
  }

  private parsePackageInfo(output: string): PackageInfo[] {
    const lines = output.split('\n');
    const packages: PackageInfo[] = [];

    for (const line of lines) {
      if (!line.trim()) continue;

      const parts = line.split('|');
      if (parts.length < 5) continue;

      const [name, version, statusRaw, sizeRaw, description] = parts;
      const status = statusRaw.includes('installed') ? 'installed' : 'unknown';

      packages.push({
        name: name.trim(),
        version: version.trim(),
        description: description.trim(),
        status: status as PackageInfo['status'],
        size: sizeRaw.trim()
      });
    }

    return packages;
  }

  private parseFirewallRules(output: string): FirewallRule[] {
    const lines = output.split('\n');
    const rules: FirewallRule[] = [];

    for (const line of lines) {
      if (!line.trim() || !line.match(/^\s*\[\s*\d+\]/)) continue;

      const match = line.match(/^\s*\[\s*(\d+)\]\s+(\w+)\s+(\w+)\s+(.+)$/);
      if (!match) continue;

      const [, numStr, target, protocol, rest] = match;

      rules.push({
        num: parseInt(numStr),
        target,
        protocol,
        action: target.toUpperCase() as FirewallRule['action'],
        port: rest.includes(':') ? rest.split(' ')[0] : undefined
      });
    }

    return rules;
  }

  private parseSystemMetrics(hostname: string, outputs: string[]): SystemMetrics {
    const timestamp = new Date();

    // Parse CPU usage
    const cpuUsage = parseFloat(outputs[0]) || 0;

    // Parse load averages
    const loadAverages = outputs[1].split(',').map(s => parseFloat(s.trim()));

    // Parse memory info
    const memLine = outputs[2].trim().split(/\s+/);
    const swapLine = outputs[3].trim().split(/\s+/);

    const memTotal = parseInt(memLine[1]) || 0;
    const memUsed = parseInt(memLine[2]) || 0;
    const memAvailable = parseInt(memLine[6] || memLine[3]) || 0;

    const swapTotal = parseInt(swapLine[1]) || 0;
    const swapUsed = parseInt(swapLine[2]) || 0;

    return {
      timestamp,
      hostname,
      cpu: {
        usage: cpuUsage,
        loadAverage1: loadAverages[0] || 0,
        loadAverage5: loadAverages[1] || 0,
        loadAverage15: loadAverages[2] || 0
      },
      memory: {
        total: memTotal,
        used: memUsed,
        available: memAvailable,
        usage: memTotal > 0 ? Math.round((memUsed / memTotal) * 100) : 0,
        swap: {
          total: swapTotal,
          used: swapUsed,
          usage: swapTotal > 0 ? Math.round((swapUsed / swapTotal) * 100) : 0
        }
      },
      disk: {
        ioReads: 0, // Would need more parsing from iostat
        ioWrites: 0,
        ioTime: 0
      },
      network: {
        bytesIn: 0, // Would need more parsing from /proc/net/dev
        bytesOut: 0,
        packetsIn: 0,
        packetsOut: 0
      }
    };
  }

  // Private networking helper methods

  private async parseDetailedNetworkInterfaces(ipData: any[], netDevData: string): Promise<NetworkInterface[]> {
    const interfaces: NetworkInterface[] = [];
    const netDevLines = netDevData.split('\n').slice(2); // Skip header lines

    for (const iface of ipData) {
      const name = iface.ifname;
      const state = iface.flags?.includes('UP') ? 'up' : 'down';

      // Determine interface type
      const type = this.determineInterfaceType(name);

      // Parse addresses
      const ipAddresses = (iface.addr_info || []).map((addr: any) => ({
        address: addr.local,
        netmask: this.prefixToNetmask(addr.prefixlen || 0),
        family: addr.family === 'inet6' ? 'inet6' : 'inet',
        scope: addr.scope || 'global'
      }));

      // Parse traffic statistics from /proc/net/dev
      const stats = this.parseNetDevStats(netDevLines, name);

      interfaces.push({
        name,
        type,
        state,
        ipAddresses,
        macAddress: iface.address,
        mtu: iface.mtu || 1500,
        rxBytes: stats.rxBytes,
        txBytes: stats.txBytes,
        rxPackets: stats.rxPackets,
        txPackets: stats.txPackets
      });
    }

    return interfaces;
  }

  private async parseNetworkInterfacesFallback(nodeName: string): Promise<NetworkInterface[]> {
    const interfaces: NetworkInterface[] = [];

    // Get basic interface information
    const ifconfigResult = await this.executeCommand(nodeName, 'ip addr show');
    const netDevResult = await this.executeCommand(nodeName, 'cat /proc/net/dev');

    const ifaceBlocks = ifconfigResult.stdout.split(/^\d+: /m).filter(block => block.trim());
    const netDevLines = netDevResult.stdout.split('\n').slice(2);

    for (const block of ifaceBlocks) {
      const lines = block.split('\n');
      if (lines.length === 0) continue;

      const firstLine = lines[0];
      const nameMatch = firstLine.match(/^(\w+):/);
      if (!nameMatch) continue;

      const name = nameMatch[1];
      const state = firstLine.includes('state UP') ? 'up' : 'down';
      const type = this.determineInterfaceType(name);

      // Parse IP addresses
      const ipAddresses: NetworkInterface['ipAddresses'] = [];
      for (const line of lines) {
        const inetMatch = line.match(/inet (\d+\.\d+\.\d+\.\d+)\/(\d+)/);
        if (inetMatch) {
          ipAddresses.push({
            address: inetMatch[1],
            netmask: this.prefixToNetmask(parseInt(inetMatch[2])),
            family: 'inet',
            scope: 'global'
          });
        }
      }

      // Parse MAC address and MTU
      const linkLine = lines.find(line => line.includes('link/ether'));
      const macMatch = linkLine ? linkLine.match(/([0-9a-f]{2}:[0-9a-f]{2}:[0-9a-f]{2}:[0-9a-f]{2}:[0-9a-f]{2}:[0-9a-f]{2})/i) : null;
      const mtuMatch = firstLine.match(/mtu (\d+)/);

      const stats = this.parseNetDevStats(netDevLines, name);

      interfaces.push({
        name,
        type,
        state,
        ipAddresses,
        macAddress: macMatch ? macMatch[1] : undefined,
        mtu: mtuMatch ? parseInt(mtuMatch[1]) : 1500,
        rxBytes: stats.rxBytes,
        txBytes: stats.txBytes,
        rxPackets: stats.rxPackets,
        txPackets: stats.txPackets
      });
    }

    return interfaces;
  }

  private determineInterfaceType(name: string): NetworkInterface['type'] {
    if (name.startsWith('lo')) return 'loopback';
    if (name.startsWith('wl') || name.startsWith('wlan')) return 'wireless';
    if (name.startsWith('docker') || name.startsWith('br-')) return 'docker';
    if (name.startsWith('tailscale')) return 'tailscale';
    if (name.startsWith('br') || name.startsWith('virbr')) return 'bridge';
    return 'ethernet';
  }

  private parseNetDevStats(netDevLines: string[], interfaceName: string): {
    rxBytes: number; txBytes: number; rxPackets: number; txPackets: number;
  } {
    const line = netDevLines.find(line => line.trim().startsWith(`${interfaceName}:`));
    if (!line) {
      return { rxBytes: 0, txBytes: 0, rxPackets: 0, txPackets: 0 };
    }

    const parts = line.trim().split(/\s+/);
    return {
      rxBytes: parseInt(parts[1]) || 0,
      rxPackets: parseInt(parts[2]) || 0,
      txBytes: parseInt(parts[9]) || 0,
      txPackets: parseInt(parts[10]) || 0
    };
  }

  private async getPortMappings(nodeName: string): Promise<PortMapping[]> {
    try {
      const result = await this.executeCommand(nodeName, 'iptables -t nat -L PREROUTING -n --line-numbers');
      const lines = result.stdout.split('\n').slice(2); // Skip header lines

      const mappings: PortMapping[] = [];

      for (const line of lines) {
        if (!line.trim() || !line.includes('DNAT')) continue;

        const parts = line.trim().split(/\s+/);
        if (parts.length < 6) continue;

        const protocol = parts[2] as 'tcp' | 'udp';
        const portMatch = line.match(/dpt:(\d+)/);
        const destinationMatch = line.match(/to:([0-9.]+):(\d+)/);

        if (portMatch && destinationMatch) {
          mappings.push({
            protocol,
            externalPort: parseInt(portMatch[1]),
            internalHost: destinationMatch[1],
            internalPort: parseInt(destinationMatch[2]),
            externalHost: '0.0.0.0', // Default for PREROUTING rules
            enabled: true
          });
        }
      }

      return mappings;

    } catch (error) {
      logger.error('Failed to get port mappings', { nodeName, error });
      return [];
    }
  }

  private parseDockerNetwork(network: any): DockerNetwork {
    return {
      id: network.Id || '',
      name: network.Name || '',
      driver: network.Driver || '',
      scope: network.Scope || '',
      internal: network.Internal || false,
      attachable: network.Attachable || false,
      ingress: network.Ingress || false,
      ipam: {
        driver: network.IPAM?.Driver || 'default',
        config: (network.IPAM?.Config || []).map((config: any) => ({
          subnet: config.Subnet || '',
          gateway: config.Gateway
        }))
      },
      containers: Object.entries(network.Containers || {}).map(([id, container]: [string, any]) => ({
        id,
        name: container.Name || '',
        ipv4Address: container.IPv4Address || '',
        ipv6Address: container.IPv6Address,
        macAddress: container.MacAddress || ''
      }))
    };
  }

  private parseDockerNetworkList(networkList: string): DockerNetwork[] {
    const lines = networkList.split('\n').slice(1); // Skip header
    return lines
      .filter(line => line.trim())
      .map(line => {
        const parts = line.trim().split(/\s+/);
        return {
          id: parts[0] || '',
          name: parts[1] || '',
          driver: parts[2] || '',
          scope: parts[3] || '',
          internal: false,
          attachable: false,
          ingress: false,
          ipam: {
            driver: 'default',
            config: []
          },
          containers: []
        };
      });
  }

  private parseTraefikStatus(output: string): TraefikConfiguration['status'] {
    if (output.includes('Up ') || output.includes('running')) {
      return 'running';
    }
    if (output.includes('Exited') || output.includes('stopped')) {
      return 'stopped';
    }
    return 'error';
  }

  private parseTraefikVersion(output: string): string {
    const versionMatch = output.match(/Version:\s*(\S+)/);
    return versionMatch ? versionMatch[1] : 'unknown';
  }

  private parseTraefikEntrypoints(output: string): TraefikConfiguration['entrypoints'] {
    try {
      const data = JSON.parse(output || '{}');
      return Object.entries(data).map(([name, config]: [string, any]) => ({
        name,
        address: config.address || '',
        protocol: this.determineProtocol(config.address || '')
      }));
    } catch {
      return [];
    }
  }

  private parseTraefikRouters(output: string): TraefikConfiguration['routers'] {
    try {
      const data = JSON.parse(output || '[]');
      return data.map((router: any) => ({
        name: router.name || '',
        rule: router.rule || '',
        service: router.service || '',
        tls: Boolean(router.tls),
        middlewares: router.middlewares || []
      }));
    } catch {
      return [];
    }
  }

  private parseTraefikServices(output: string): TraefikConfiguration['services'] {
    try {
      const data = JSON.parse(output || '[]');
      return data.map((service: any) => ({
        name: service.name || '',
        loadBalancer: {
          servers: (service.loadBalancer?.servers || []).map((server: any) => ({
            url: server.url || '',
            weight: server.weight
          }))
        }
      }));
    } catch {
      return [];
    }
  }

  private determineProtocol(address: string): 'http' | 'https' | 'tcp' | 'udp' {
    if (address.includes(':80')) return 'http';
    if (address.includes(':443')) return 'https';
    return 'tcp'; // Default assumption
  }

  // Private security audit helper methods

  private async auditBasicSecurity(nodeName: string): Promise<SecurityAudit['findings']> {
    const findings: SecurityAudit['findings'] = [];

    // Check SSH configuration
    const sshConfigResult = await this.executeCommand(nodeName, 'grep -i "^PasswordAuthentication\\|^PermitRootLogin\\|^Protocol" /etc/ssh/sshd_config || echo "SSH_CONFIG_MISSING"');

    if (sshConfigResult.stdout.includes('PasswordAuthentication yes')) {
      findings.push({
        category: 'high',
        title: 'SSH password authentication enabled',
        description: 'SSH allows password authentication which is less secure than key-based authentication',
        recommendation: 'Disable password authentication and use SSH keys: PasswordAuthentication no'
      });
    }

    if (sshConfigResult.stdout.includes('PermitRootLogin yes')) {
      findings.push({
        category: 'critical',
        title: 'SSH root login enabled',
        description: 'Direct root login via SSH is enabled, which increases security risk',
        recommendation: 'Disable root SSH login: PermitRootLogin no'
      });
    }

    // Check for automatic updates
    const updateResult = await this.executeCommand(nodeName, 'systemctl is-enabled unattended-upgrades 2>/dev/null || echo "DISABLED"');
    if (updateResult.stdout.includes('DISABLED')) {
      findings.push({
        category: 'medium',
        title: 'Automatic security updates disabled',
        description: 'System does not have automatic security updates configured',
        recommendation: 'Enable unattended-upgrades for automatic security updates'
      });
    }

    // Check firewall status
    const firewallResult = await this.executeCommand(nodeName, 'ufw status | head -1');
    if (firewallResult.stdout.includes('inactive')) {
      findings.push({
        category: 'high',
        title: 'Firewall is inactive',
        description: 'UFW firewall is not active, leaving system more vulnerable to network attacks',
        recommendation: 'Enable UFW firewall: ufw enable'
      });
    }

    return findings;
  }

  private async auditSystemHardening(nodeName: string): Promise<SecurityAudit['findings']> {
    const findings: SecurityAudit['findings'] = [];

    // Check kernel parameters
    const kernelParams = [
      { param: 'net.ipv4.ip_forward', expected: '0', title: 'IP forwarding disabled' },
      { param: 'net.ipv4.conf.all.send_redirects', expected: '0', title: 'ICMP redirects disabled' },
      { param: 'kernel.dmesg_restrict', expected: '1', title: 'dmesg access restricted' }
    ];

    for (const { param, expected, title } of kernelParams) {
      const result = await this.executeCommand(nodeName, `sysctl ${param} 2>/dev/null | cut -d= -f2 | tr -d ' '`);
      if (result.stdout.trim() !== expected) {
        findings.push({
          category: 'medium',
          title: `Kernel parameter not hardened: ${param}`,
          description: `${title} - current value: ${result.stdout.trim()}, expected: ${expected}`,
          recommendation: `Set ${param} = ${expected} in /etc/sysctl.conf`
        });
      }
    }

    // Check for core dumps
    const coreResult = await this.executeCommand(nodeName, 'grep "^\\* hard core" /etc/security/limits.conf || echo "NOT_SET"');
    if (coreResult.stdout.includes('NOT_SET')) {
      findings.push({
        category: 'medium',
        title: 'Core dumps not restricted',
        description: 'System allows core dumps which may contain sensitive information',
        recommendation: 'Add "* hard core 0" to /etc/security/limits.conf'
      });
    }

    return findings;
  }

  private async auditNetworkSecurity(nodeName: string): Promise<SecurityAudit['findings']> {
    const findings: SecurityAudit['findings'] = [];

    // Check for unnecessary open ports
    const netstatResult = await this.executeCommand(nodeName, 'ss -tlnp | grep LISTEN');
    const openPorts = netstatResult.stdout.split('\n').filter(line => line.includes('LISTEN'));

    const commonRiskyPorts = ['23', '21', '135', '139', '445', '1433', '3389'];
    for (const port of commonRiskyPorts) {
      if (openPorts.some(line => line.includes(`:${port} `))) {
        findings.push({
          category: 'high',
          title: `Risky port open: ${port}`,
          description: `Port ${port} is listening and may pose security risks`,
          recommendation: `Review necessity of port ${port} and consider closing if not required`
        });
      }
    }

    // Check for IPv6 if not needed
    const ipv6Result = await this.executeCommand(nodeName, 'cat /proc/net/if_inet6 2>/dev/null | wc -l');
    const ipv6Interfaces = parseInt(ipv6Result.stdout.trim()) || 0;

    if (ipv6Interfaces > 0) {
      const ipv6ConfigResult = await this.executeCommand(nodeName, 'grep "ipv6.disable=1" /proc/cmdline || echo "IPv6_ENABLED"');
      if (ipv6ConfigResult.stdout.includes('IPv6_ENABLED')) {
        findings.push({
          category: 'low',
          title: 'IPv6 enabled',
          description: 'IPv6 is enabled but may not be needed, increasing attack surface',
          recommendation: 'Consider disabling IPv6 if not required: add ipv6.disable=1 to kernel parameters'
        });
      }
    }

    return findings;
  }

  private async auditPackageVulnerabilities(nodeName: string): Promise<SecurityAudit['findings']> {
    const findings: SecurityAudit['findings'] = [];

    // Check for outdated packages
    const upgradeResult = await this.executeCommand(nodeName, 'apt list --upgradable 2>/dev/null | wc -l');
    const upgradablePackages = parseInt(upgradeResult.stdout.trim()) || 0;

    if (upgradablePackages > 50) {
      findings.push({
        category: 'medium',
        title: 'Many outdated packages',
        description: `${upgradablePackages} packages can be upgraded, which may include security fixes`,
        recommendation: 'Update packages regularly: apt update && apt upgrade'
      });
    }

    // Check for unnecessary packages
    const autoRemoveResult = await this.executeCommand(nodeName, 'apt autoremove --dry-run 2>/dev/null | grep "^Remv" | wc -l');
    const unnecessaryPackages = parseInt(autoRemoveResult.stdout.trim()) || 0;

    if (unnecessaryPackages > 0) {
      findings.push({
        category: 'low',
        title: 'Unnecessary packages present',
        description: `${unnecessaryPackages} packages are no longer needed and can be removed`,
        recommendation: 'Remove unnecessary packages: apt autoremove'
      });
    }

    return findings;
  }

  private async auditUserSecurity(nodeName: string): Promise<SecurityAudit['findings']> {
    const findings: SecurityAudit['findings'] = [];

    // Check for users without passwords
    const shadowResult = await this.executeCommand(nodeName, 'awk -F: \'$2 == "" {print $1}\' /etc/shadow 2>/dev/null || echo "ACCESS_DENIED"');
    if (!shadowResult.stdout.includes('ACCESS_DENIED')) {
      const emptyPassUsers = shadowResult.stdout.split('\n').filter(user => user.trim().length > 0);

      for (const user of emptyPassUsers) {
        findings.push({
          category: 'critical',
          title: `User without password: ${user}`,
          description: `User ${user} has no password set, which is a serious security risk`,
          recommendation: `Set password for user ${user} or lock the account`
        });
      }
    }

    // Check for duplicate UIDs
    const uidResult = await this.executeCommand(nodeName, 'awk -F: \'{print $3}\' /etc/passwd | sort | uniq -d');
    const duplicateUIDs = uidResult.stdout.split('\n').filter(uid => uid.trim().length > 0);

    for (const uid of duplicateUIDs) {
      findings.push({
        category: 'high',
        title: `Duplicate UID: ${uid}`,
        description: `Multiple users share UID ${uid}, which can cause permission conflicts`,
        recommendation: `Assign unique UIDs to all users`
      });
    }

    // Check sudo configuration
    const sudoersResult = await this.executeCommand(nodeName, 'grep -v "^#\\|^$" /etc/sudoers /etc/sudoers.d/* 2>/dev/null | grep "NOPASSWD" || echo "NO_NOPASSWD"');
    if (!sudoersResult.stdout.includes('NO_NOPASSWD')) {
      const nopasswdEntries = sudoersResult.stdout.split('\n').filter(line => line.includes('NOPASSWD'));

      for (const entry of nopasswdEntries) {
        findings.push({
          category: 'medium',
          title: 'Passwordless sudo configured',
          description: `Sudo configuration allows passwordless access: ${entry}`,
          recommendation: 'Review and limit passwordless sudo access where possible'
        });
      }
    }

    return findings;
  }

  private async auditLogSecurity(nodeName: string): Promise<SecurityAudit['findings']> {
    const findings: SecurityAudit['findings'] = [];

    // Check log rotation
    const logrotateResult = await this.executeCommand(nodeName, 'ls -la /etc/logrotate.d/ | wc -l');
    const logrotateConfigs = parseInt(logrotateResult.stdout.trim()) || 0;

    if (logrotateConfigs < 5) {
      findings.push({
        category: 'medium',
        title: 'Limited log rotation configuration',
        description: 'Few logrotate configurations found, logs may grow indefinitely',
        recommendation: 'Review and configure log rotation for all important services'
      });
    }

    // Check for audit framework
    const auditdResult = await this.executeCommand(nodeName, 'systemctl is-active auditd 2>/dev/null || echo "INACTIVE"');
    if (auditdResult.stdout.includes('INACTIVE')) {
      findings.push({
        category: 'medium',
        title: 'Audit framework not active',
        description: 'auditd is not running, limiting security event logging',
        recommendation: 'Enable and configure auditd for comprehensive security logging'
      });
    }

    // Check syslog configuration
    const syslogResult = await this.executeCommand(nodeName, 'systemctl is-active rsyslog 2>/dev/null || systemctl is-active systemd-journald 2>/dev/null || echo "NO_LOGGING"');
    if (syslogResult.stdout.includes('NO_LOGGING')) {
      findings.push({
        category: 'critical',
        title: 'No logging service active',
        description: 'Neither rsyslog nor systemd-journald is active',
        recommendation: 'Enable a logging service to maintain security audit trails'
      });
    }

    return findings;
  }

  private async validateCISControls(nodeName: string): Promise<{ score: number; recommendations: string[] }> {
    const recommendations: string[] = [];
    let totalChecks = 0;
    let passedChecks = 0;

    // CIS Control 2: Inventory and Control of Software Assets
    const aptHistoryResult = await this.executeCommand(nodeName, 'ls -la /var/log/apt/history.log* | wc -l');
    totalChecks++;
    if (parseInt(aptHistoryResult.stdout.trim()) > 0) {
      passedChecks++;
    } else {
      recommendations.push('Enable package management logging');
    }

    // CIS Control 4: Secure Configuration of Enterprise Assets and Software
    const sshResult = await this.executeCommand(nodeName, 'grep "^Protocol 2\\|^PermitRootLogin no\\|^PasswordAuthentication no" /etc/ssh/sshd_config | wc -l');
    totalChecks++;
    if (parseInt(sshResult.stdout.trim()) >= 2) {
      passedChecks++;
    } else {
      recommendations.push('Harden SSH configuration');
    }

    // CIS Control 6: Access Control Management
    const passwdResult = await this.executeCommand(nodeName, 'passwd -S root 2>/dev/null | grep -c "L"');
    totalChecks++;
    if (parseInt(passwdResult.stdout.trim()) > 0) {
      passedChecks++;
    } else {
      recommendations.push('Consider locking root account password');
    }

    const score = totalChecks > 0 ? Math.round((passedChecks / totalChecks) * 100) : 0;
    return { score, recommendations };
  }

  private async validateNISTFramework(nodeName: string): Promise<{ score: number }> {
    let totalChecks = 0;
    let passedChecks = 0;

    // Identify function - Asset Management
    const hostnameResult = await this.executeCommand(nodeName, 'hostname');
    totalChecks++;
    if (hostnameResult.stdout.trim().length > 0) {
      passedChecks++;
    }

    // Protect function - Access Control
    const firewallResult = await this.executeCommand(nodeName, 'ufw status | grep -c "Status: active"');
    totalChecks++;
    if (parseInt(firewallResult.stdout.trim()) > 0) {
      passedChecks++;
    }

    // Detect function - Security Monitoring
    const logResult = await this.executeCommand(nodeName, 'systemctl is-active rsyslog systemd-journald | grep -c active');
    totalChecks++;
    if (parseInt(logResult.stdout.trim()) > 0) {
      passedChecks++;
    }

    const score = totalChecks > 0 ? Math.round((passedChecks / totalChecks) * 100) : 0;
    return { score };
  }

  private async validatePCICompliance(nodeName: string): Promise<{ score: number }> {
    let totalChecks = 0;
    let passedChecks = 0;

    // Requirement 2: Change vendor-supplied defaults
    const defaultPassResult = await this.executeCommand(nodeName, 'grep -c "root:!" /etc/shadow || echo "0"');
    totalChecks++;
    if (parseInt(defaultPassResult.stdout.trim()) > 0) {
      passedChecks++;
    }

    // Requirement 4: Encrypt transmission of cardholder data
    const sslResult = await this.executeCommand(nodeName, 'netstat -tlnp | grep -c ":443 "');
    totalChecks++;
    if (parseInt(sslResult.stdout.trim()) > 0) {
      passedChecks++;
    }

    // Requirement 8: Assign unique ID to each person with computer access
    const userResult = await this.executeCommand(nodeName, 'awk -F: \'$3 >= 1000 && $3 < 65534 {print $1}\' /etc/passwd | wc -l');
    totalChecks++;
    if (parseInt(userResult.stdout.trim()) > 0) {
      passedChecks++;
    }

    const score = totalChecks > 0 ? Math.round((passedChecks / totalChecks) * 100) : 0;
    return { score };
  }

  private calculateSecuritySummary(findings: SecurityAudit['findings']): SecurityAudit['summary'] {
    return {
      critical: findings.filter(f => f.category === 'critical').length,
      high: findings.filter(f => f.category === 'high').length,
      medium: findings.filter(f => f.category === 'medium').length,
      low: findings.filter(f => f.category === 'low').length,
      total: findings.length
    };
  }

  private calculateSecurityScores(findings: SecurityAudit['findings']): SecurityAudit['scores'] {
    const critical = findings.filter(f => f.category === 'critical').length;
    const high = findings.filter(f => f.category === 'high').length;
    const medium = findings.filter(f => f.category === 'medium').length;
    const low = findings.filter(f => f.category === 'low').length;
    const total = findings.length;

    // Calculate weighted score (lower is better)
    const weightedIssues = critical * 10 + high * 5 + medium * 2 + low * 1;
    const maxPossibleScore = total * 10;
    const overall = maxPossibleScore > 0 ? Math.round((1 - weightedIssues / maxPossibleScore) * 100) : 100;

    return {
      overall: Math.max(0, overall),
      services: Math.max(0, 100 - (critical * 20 + high * 10)),
      network: Math.max(0, 100 - (high * 15 + medium * 5)),
      packages: Math.max(0, 100 - (medium * 10 + low * 2)),
      permissions: Math.max(0, 100 - (critical * 25 + high * 10))
    };
  }

  private parseFilePermissions(lsOutput: string): { permissions: string; owner: string; group: string } {
    const parts = lsOutput.trim().split(/\s+/);
    return {
      permissions: parts[0] || '',
      owner: parts[2] || 'unknown',
      group: parts[3] || 'unknown'
    };
  }

  public async cleanup(): Promise<void> {
    logger.info('Ubuntu Systems Administration service cleanup completed');
  }
}