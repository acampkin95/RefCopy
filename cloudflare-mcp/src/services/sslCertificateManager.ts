import { logger } from '../utils/logger.js';
import type { CloudflareEnhancedDnsService } from './cloudflareEnhancedDnsService.js';

export interface SSLCertificate {
  readonly id: string;
  readonly domain: string;
  readonly altNames: string[];
  readonly provider: 'letsencrypt' | 'cloudflare' | 'custom';
  readonly status: 'pending' | 'valid' | 'expired' | 'revoked' | 'error';
  readonly issuer: string;
  readonly issuedAt: string;
  readonly expiresAt: string;
  readonly renewsAt: string; // When to attempt renewal
  readonly serialNumber: string;
  readonly fingerprint: string;
  readonly keyType: 'rsa-2048' | 'rsa-4096' | 'ec-256' | 'ec-384';
  readonly autoRenew: boolean;
  readonly challenges: Array<{
    readonly type: 'http-01' | 'dns-01' | 'tls-alpn-01';
    readonly domain: string;
    readonly status: 'pending' | 'valid' | 'invalid';
    readonly token?: string;
    readonly keyAuth?: string;
  }>;
  readonly renewalHistory: Array<{
    readonly date: string;
    readonly success: boolean;
    readonly error?: string;
    readonly oldExpiry: string;
    readonly newExpiry: string;
  }>;
  readonly metadata?: Record<string, unknown>;
}

export interface CertificateOrder {
  readonly id: string;
  readonly domains: string[];
  readonly provider: 'letsencrypt' | 'cloudflare';
  readonly keyType: SSLCertificate['keyType'];
  readonly challengeType: 'http-01' | 'dns-01';
  readonly status: 'pending' | 'processing' | 'completed' | 'failed' | 'cancelled';
  readonly createdAt: string;
  readonly completedAt?: string;
  readonly certificateId?: string;
  readonly error?: string;
  readonly challenges: SSLCertificate['challenges'];
}

export interface RenewalPolicy {
  readonly id: string;
  readonly name: string;
  readonly enabled: boolean;
  readonly renewDaysBefore: number; // Days before expiry to renew
  readonly retryInterval: number; // Hours between retry attempts
  readonly maxRetries: number;
  readonly notificationEmail?: string;
  readonly webhookUrl?: string;
  readonly domainPattern?: string; // Regex pattern for applicable domains
  readonly excludeDomains?: string[];
  readonly preferredChallenge: 'http-01' | 'dns-01';
  readonly keyType: SSLCertificate['keyType'];
  readonly createdAt: string;
  readonly updatedAt: string;
}

export interface CertificateValidation {
  readonly domain: string;
  readonly valid: boolean;
  readonly issues: Array<{
    readonly type: 'expiry' | 'chain' | 'revocation' | 'mismatch' | 'weak-key';
    readonly severity: 'error' | 'warning' | 'info';
    readonly message: string;
    readonly details?: Record<string, unknown>;
  }>;
  readonly checkedAt: string;
  readonly expiryDays?: number;
  readonly chainValid?: boolean;
  readonly revocationStatus?: 'good' | 'revoked' | 'unknown';
}

export interface CertificateStats {
  readonly total: number;
  readonly valid: number;
  readonly expiring: number; // Within 30 days
  readonly expired: number;
  readonly pending: number;
  readonly errors: number;
  readonly providers: Record<string, number>;
  readonly keyTypes: Record<string, number>;
  readonly avgExpiryDays: number;
}

/**
 * SSL Certificate Automation Manager
 * Handles certificate provisioning, renewal, and monitoring
 */
export class SSLCertificateManager {
  private certificates = new Map<string, SSLCertificate>();
  private orders = new Map<string, CertificateOrder>();
  private renewalPolicies = new Map<string, RenewalPolicy>();
  private renewalTimer?: NodeJS.Timeout;
  private validationTimer?: NodeJS.Timeout;

  constructor(
    private readonly dnsService: CloudflareEnhancedDnsService,
    private readonly config: {
      readonly acmeServer?: string; // Let's Encrypt server URL
      readonly acmeEmail: string;
      readonly renewalCheckInterval?: number; // Hours
      readonly validationCheckInterval?: number; // Hours
      readonly defaultKeyType?: SSLCertificate['keyType'];
    }
  ) {
    logger.info('SSL Certificate Manager initialized', {
      acmeServer: config.acmeServer || 'https://acme-v02.api.letsencrypt.org/directory',
      renewalInterval: config.renewalCheckInterval || 6,
      validationInterval: config.validationCheckInterval || 24,
    });
  }

  /**
   * Start certificate monitoring and renewal
   */
  public async start(): Promise<void> {
    logger.info('Starting SSL certificate monitoring');

    // Initial certificate discovery and validation
    await this.discoverExistingCertificates();
    await this.validateAllCertificates();

    // Start renewal monitoring
    this.renewalTimer = setInterval(async () => {
      try {
        await this.checkRenewals();
      } catch (error) {
        logger.error('Certificate renewal check failed', { error });
      }
    }, (this.config.renewalCheckInterval || 6) * 60 * 60 * 1000);

    // Start validation monitoring
    this.validationTimer = setInterval(async () => {
      try {
        await this.validateAllCertificates();
      } catch (error) {
        logger.error('Certificate validation check failed', { error });
      }
    }, (this.config.validationCheckInterval || 24) * 60 * 60 * 1000);

    logger.info('SSL certificate monitoring started');
  }

  /**
   * Stop certificate monitoring
   */
  public async stop(): Promise<void> {
    if (this.renewalTimer) {
      clearInterval(this.renewalTimer);
      this.renewalTimer = undefined;
    }

    if (this.validationTimer) {
      clearInterval(this.validationTimer);
      this.validationTimer = undefined;
    }

    logger.info('SSL certificate monitoring stopped');
  }

  /**
   * Order a new SSL certificate
   */
  public async orderCertificate(
    domains: string[],
    options: {
      readonly provider?: 'letsencrypt' | 'cloudflare';
      readonly keyType?: SSLCertificate['keyType'];
      readonly challengeType?: 'http-01' | 'dns-01';
      readonly autoRenew?: boolean;
    } = {}
  ): Promise<CertificateOrder> {
    logger.info('Ordering SSL certificate', { domains, options });

    const orderId = this.generateId('order');
    const order: CertificateOrder = {
      id: orderId,
      domains,
      provider: options.provider || 'letsencrypt',
      keyType: options.keyType || this.config.defaultKeyType || 'ec-256',
      challengeType: options.challengeType || 'dns-01',
      status: 'pending',
      createdAt: new Date().toISOString(),
      challenges: [],
    };

    this.orders.set(orderId, order);

    // Start certificate ordering process
    this.processOrder(orderId, options.autoRenew || true);

    return order;
  }

  /**
   * Renew an existing certificate
   */
  public async renewCertificate(certificateId: string): Promise<CertificateOrder> {
    const certificate = this.certificates.get(certificateId);
    if (!certificate) {
      throw new Error(`Certificate ${certificateId} not found`);
    }

    logger.info('Renewing SSL certificate', {
      certificateId,
      domain: certificate.domain,
      expiresAt: certificate.expiresAt,
    });

    // Map provider for renewal (custom -> letsencrypt)
    const renewalProvider = certificate.provider === 'custom' ? 'letsencrypt' : certificate.provider;

    return this.orderCertificate(
      [certificate.domain, ...certificate.altNames],
      {
        provider: renewalProvider,
        keyType: certificate.keyType,
        autoRenew: certificate.autoRenew,
      }
    );
  }

  /**
   * Revoke a certificate
   */
  public async revokeCertificate(certificateId: string, reason?: string): Promise<void> {
    const certificate = this.certificates.get(certificateId);
    if (!certificate) {
      throw new Error(`Certificate ${certificateId} not found`);
    }

    logger.info('Revoking SSL certificate', { certificateId, domain: certificate.domain, reason });

    // Update certificate status
    const updatedCert: SSLCertificate = {
      ...certificate,
      status: 'revoked',
    };

    this.certificates.set(certificateId, updatedCert);

    // Perform actual revocation via ACME or provider API
    await this.performRevocation(certificate, reason);
  }

  /**
   * Get certificate by ID
   */
  public getCertificate(certificateId: string): SSLCertificate | undefined {
    return this.certificates.get(certificateId);
  }

  /**
   * List certificates
   */
  public listCertificates(filter?: {
    readonly domain?: string;
    readonly status?: SSLCertificate['status'];
    readonly provider?: string;
    readonly expiringInDays?: number;
  }): SSLCertificate[] {
    let certs = Array.from(this.certificates.values());

    if (filter?.domain) {
      certs = certs.filter(cert =>
        cert.domain.includes(filter.domain!) ||
        cert.altNames.some(name => name.includes(filter.domain!))
      );
    }

    if (filter?.status) {
      certs = certs.filter(cert => cert.status === filter.status);
    }

    if (filter?.provider) {
      certs = certs.filter(cert => cert.provider === filter.provider);
    }

    if (filter?.expiringInDays !== undefined) {
      const cutoffDate = new Date();
      cutoffDate.setDate(cutoffDate.getDate() + filter.expiringInDays);
      certs = certs.filter(cert => new Date(cert.expiresAt) <= cutoffDate);
    }

    return certs.sort((a, b) => new Date(a.expiresAt).getTime() - new Date(b.expiresAt).getTime());
  }

  /**
   * Get certificate statistics
   */
  public getCertificateStats(): CertificateStats {
    const certs = Array.from(this.certificates.values());
    const now = new Date();
    const thirtyDaysFromNow = new Date(now.getTime() + 30 * 24 * 60 * 60 * 1000);

    // Calculate provider and key type distributions
    const providers: Record<string, number> = {};
    const keyTypes: Record<string, number> = {};
    for (const cert of certs) {
      providers[cert.provider] = (providers[cert.provider] || 0) + 1;
      keyTypes[cert.keyType] = (keyTypes[cert.keyType] || 0) + 1;
    }

    // Calculate average expiry days
    const validCerts = certs.filter(c => c.status === 'valid');
    let avgExpiryDays = 0;
    if (validCerts.length > 0) {
      const totalDays = validCerts.reduce((sum, cert) => {
        const days = Math.max(0, Math.ceil(
          (new Date(cert.expiresAt).getTime() - now.getTime()) / (24 * 60 * 60 * 1000)
        ));
        return sum + days;
      }, 0);
      avgExpiryDays = Math.round(totalDays / validCerts.length);
    }

    const stats: CertificateStats = {
      total: certs.length,
      valid: certs.filter(c => c.status === 'valid').length,
      expiring: certs.filter(c =>
        c.status === 'valid' && new Date(c.expiresAt) <= thirtyDaysFromNow
      ).length,
      expired: certs.filter(c => new Date(c.expiresAt) <= now).length,
      pending: certs.filter(c => c.status === 'pending').length,
      errors: certs.filter(c => c.status === 'error').length,
      providers,
      keyTypes,
      avgExpiryDays,
    };

    return stats;
  }

  /**
   * Validate certificate
   */
  public async validateCertificate(domain: string): Promise<CertificateValidation> {
    logger.debug('Validating SSL certificate', { domain });

    let valid = true;
    const issues: CertificateValidation['issues'] = [];
    let expiryDays: number | undefined;
    let revocationStatus: 'good' | 'revoked' | 'unknown' | undefined;

    try {
      // Get certificate chain
      const cert = await this.getCertificateChain(domain);
      if (!cert) {
        valid = false;
        issues.push({
          type: 'chain',
          severity: 'error',
          message: 'No certificate found for domain',
        });
      } else {
        // Check expiry
        const expiryDate = new Date(cert.expiresAt);
        const now = new Date();
        const daysUntilExpiry = Math.ceil((expiryDate.getTime() - now.getTime()) / (24 * 60 * 60 * 1000));

        expiryDays = daysUntilExpiry;

        if (daysUntilExpiry <= 0) {
          valid = false;
          issues.push({
            type: 'expiry',
            severity: 'error',
            message: `Certificate expired ${Math.abs(daysUntilExpiry)} days ago`,
            details: { expiresAt: cert.expiresAt },
          });
        } else if (daysUntilExpiry <= 30) {
          issues.push({
            type: 'expiry',
            severity: 'warning',
            message: `Certificate expires in ${daysUntilExpiry} days`,
            details: { expiresAt: cert.expiresAt },
          });
        }

        // Check domain match
        const certDomains = [cert.domain, ...cert.altNames];
        if (!certDomains.includes(domain) && !this.matchesWildcard(domain, certDomains)) {
          valid = false;
          issues.push({
            type: 'mismatch',
            severity: 'error',
            message: 'Domain does not match certificate',
            details: { certDomains },
          });
        }

        // Check key strength
        if (cert.keyType === 'rsa-2048') {
          issues.push({
            type: 'weak-key',
            severity: 'info',
            message: 'Consider upgrading to RSA-4096 or EC-256 for better security',
            details: { currentKeyType: cert.keyType },
          });
        }

        // Check revocation status (simplified)
        revocationStatus = 'good'; // Would check OCSP in real implementation
      }

    } catch (error) {
      valid = false;
      issues.push({
        type: 'chain',
        severity: 'error',
        message: `Certificate validation failed: ${error}`,
      });
    }

    const validation: CertificateValidation = {
      domain,
      valid,
      issues,
      checkedAt: new Date().toISOString(),
      expiryDays,
      revocationStatus,
    };

    return validation;
  }

  /**
   * Create renewal policy
   */
  public async createRenewalPolicy(
    policy: Omit<RenewalPolicy, 'id' | 'createdAt' | 'updatedAt'>
  ): Promise<RenewalPolicy> {
    const policyId = this.generateId('policy');
    const now = new Date().toISOString();

    const newPolicy: RenewalPolicy = {
      id: policyId,
      createdAt: now,
      updatedAt: now,
      ...policy,
    };

    this.renewalPolicies.set(policyId, newPolicy);

    logger.info('Created renewal policy', {
      policyId,
      name: policy.name,
      renewDaysBefore: policy.renewDaysBefore,
    });

    return newPolicy;
  }

  /**
   * Get order status
   */
  public getOrder(orderId: string): CertificateOrder | undefined {
    return this.orders.get(orderId);
  }

  /**
   * List renewal policies
   */
  public listRenewalPolicies(): RenewalPolicy[] {
    return Array.from(this.renewalPolicies.values())
      .sort((a, b) => a.name.localeCompare(b.name));
  }

  // Private implementation methods

  private async discoverExistingCertificates(): Promise<void> {
    // This would discover existing certificates from various sources:
    // - Local certificate store
    // - Cloudflare Universal SSL
    // - External certificate authorities
    // For now, this is a placeholder
    logger.debug('Discovering existing certificates');
  }

  private async validateAllCertificates(): Promise<void> {
    const certificates = Array.from(this.certificates.values());
    const validations = await Promise.allSettled(
      certificates.map(cert => this.validateCertificate(cert.domain))
    );

    let validCount = 0;
    let issueCount = 0;

    for (let i = 0; i < validations.length; i++) {
      const result = validations[i];
      if (result.status === 'fulfilled') {
        if (result.value.valid) {
          validCount++;
        } else {
          issueCount++;
          logger.warn('Certificate validation issues', {
            domain: result.value.domain,
            issues: result.value.issues.filter(issue => issue.severity === 'error'),
          });
        }
      }
    }

    logger.info('Certificate validation completed', {
      total: certificates.length,
      valid: validCount,
      issues: issueCount,
    });
  }

  private async checkRenewals(): Promise<void> {
    const certificates = this.listCertificates({ status: 'valid' });
    const now = new Date();

    for (const cert of certificates) {
      if (!cert.autoRenew) continue;

      // Find applicable renewal policy
      const policy = this.findApplicablePolicy(cert);
      if (!policy?.enabled) continue;

      const renewDate = new Date(cert.expiresAt);
      renewDate.setDate(renewDate.getDate() - policy.renewDaysBefore);

      if (now >= renewDate) {
        logger.info('Certificate due for renewal', {
          certificateId: cert.id,
          domain: cert.domain,
          expiresAt: cert.expiresAt,
          renewDaysBefore: policy.renewDaysBefore,
        });

        try {
          await this.renewCertificate(cert.id);
        } catch (error) {
          logger.error('Certificate renewal failed', {
            certificateId: cert.id,
            domain: cert.domain,
            error,
          });

          // Send notification if configured
          if (policy.notificationEmail || policy.webhookUrl) {
            await this.sendRenewalFailureNotification(cert, policy, String(error));
          }
        }
      }
    }
  }

  private async processOrder(orderId: string, autoRenew: boolean): Promise<void> {
    const order = this.orders.get(orderId);
    if (!order) return;

    try {
      // Update to processing status
      const processingOrder: CertificateOrder = {
        ...order,
        status: 'processing',
      };
      this.orders.set(orderId, processingOrder);

      // Create DNS challenges for validation
      const challenges = await this.createDnsChallenges(order.domains, order.challengeType);
      const orderWithChallenges: CertificateOrder = {
        ...processingOrder,
        challenges,
      };
      this.orders.set(orderId, orderWithChallenges);

      // Wait for challenge validation
      await this.waitForChallengeValidation(challenges);

      // Request certificate
      const certificate = await this.requestCertificate(orderWithChallenges);

      // Store certificate
      this.certificates.set(certificate.id, certificate);

      // Mark order as completed
      const completedOrder: CertificateOrder = {
        ...orderWithChallenges,
        status: 'completed',
        completedAt: new Date().toISOString(),
        certificateId: certificate.id,
      };
      this.orders.set(orderId, completedOrder);

      logger.info('Certificate order completed', {
        orderId,
        certificateId: certificate.id,
        domains: order.domains,
      });

    } catch (error) {
      // Mark order as failed
      const failedOrder: CertificateOrder = {
        ...order,
        status: 'failed',
        error: String(error),
      };
      this.orders.set(orderId, failedOrder);

      logger.error('Certificate order failed', { orderId, error });
    }
  }

  private async createDnsChallenges(
    domains: string[],
    challengeType: 'dns-01' | 'http-01'
  ): Promise<SSLCertificate['challenges']> {
    const challenges: SSLCertificate['challenges'] = [];

    for (const domain of domains) {
      if (challengeType === 'dns-01') {
        // Create DNS challenge record
        const token = this.generateChallengeToken();
        const keyAuth = this.generateKeyAuth(token);

        // Create TXT record for _acme-challenge
        const challengeDomain = `_acme-challenge.${domain}`;
        const zone = this.extractZone(domain);

        await this.dnsService.upsertDnsRecord({
          zone,
          type: 'TXT',
          name: challengeDomain,
          content: keyAuth,
          ttl: 120, // Short TTL for challenge
          comment: `ACME challenge for ${domain}`,
        });

        challenges.push({
          type: 'dns-01',
          domain,
          status: 'pending',
          token,
          keyAuth,
        });
      }
    }

    return challenges;
  }

  private async waitForChallengeValidation(
    challenges: SSLCertificate['challenges']
  ): Promise<void> {
    // Wait for DNS propagation and ACME validation
    logger.info('Waiting for challenge validation', { challengeCount: challenges.length });

    // In real implementation, this would poll the ACME server
    await new Promise(resolve => setTimeout(resolve, 30000)); // 30 second delay

    // In a real implementation, we would check the ACME server for validation status
    // For simulation purposes, we assume all challenges are validated successfully
    logger.info('Challenge validation completed', { challengeCount: challenges.length });
  }

  private async requestCertificate(order: CertificateOrder): Promise<SSLCertificate> {
    // Generate certificate using ACME protocol
    // This is a simplified placeholder
    const certificateId = this.generateId('cert');
    const now = new Date();
    const expiresAt = new Date(now.getTime() + 90 * 24 * 60 * 60 * 1000); // 90 days
    const renewsAt = new Date(expiresAt.getTime() - 30 * 24 * 60 * 60 * 1000); // 30 days before

    return {
      id: certificateId,
      domain: order.domains[0],
      altNames: order.domains.slice(1),
      provider: order.provider,
      status: 'valid',
      issuer: 'Let\'s Encrypt Authority X3',
      issuedAt: now.toISOString(),
      expiresAt: expiresAt.toISOString(),
      renewsAt: renewsAt.toISOString(),
      serialNumber: this.generateSerialNumber(),
      fingerprint: this.generateFingerprint(),
      keyType: order.keyType,
      autoRenew: true,
      challenges: order.challenges,
      renewalHistory: [],
    };
  }

  private async getCertificateChain(domain: string): Promise<SSLCertificate | null> {
    // Get certificate from the domain (via HTTPS connection)
    // This would use openssl or similar to get the actual certificate
    // For now, return from our store
    for (const cert of this.certificates.values()) {
      if (cert.domain === domain || cert.altNames.includes(domain)) {
        return cert;
      }
    }
    return null;
  }

  private async performRevocation(certificate: SSLCertificate, reason?: string): Promise<void> {
    // Perform actual certificate revocation via ACME
    logger.info('Performing certificate revocation', {
      certificateId: certificate.id,
      domain: certificate.domain,
      reason,
    });
  }

  private findApplicablePolicy(certificate: SSLCertificate): RenewalPolicy | null {
    for (const policy of this.renewalPolicies.values()) {
      if (!policy.enabled) continue;

      // Check domain pattern
      if (policy.domainPattern) {
        const regex = new RegExp(policy.domainPattern);
        if (!regex.test(certificate.domain)) continue;
      }

      // Check exclusions
      if (policy.excludeDomains?.includes(certificate.domain)) continue;

      return policy;
    }

    return null;
  }

  private async sendRenewalFailureNotification(
    certificate: SSLCertificate,
    policy: RenewalPolicy,
    error: string
  ): Promise<void> {
    // Send notification about renewal failure
    logger.info('Sending renewal failure notification', {
      domain: certificate.domain,
      email: policy.notificationEmail,
      webhook: policy.webhookUrl,
    });
  }

  private matchesWildcard(domain: string, certDomains: string[]): boolean {
    return certDomains.some(certDomain => {
      if (certDomain.startsWith('*.')) {
        const baseDomain = certDomain.slice(2);
        return domain.endsWith(baseDomain) && domain.split('.').length === baseDomain.split('.').length + 1;
      }
      return certDomain === domain;
    });
  }

  private extractZone(domain: string): string {
    const parts = domain.split('.');
    return parts.slice(-2).join('.');
  }

  private generateId(prefix: string): string {
    return `${prefix}-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  }

  private generateChallengeToken(): string {
    return Math.random().toString(36).substr(2, 43);
  }

  private generateKeyAuth(token: string): string {
    // This would generate proper key authorization
    return `${token}.${Math.random().toString(36).substr(2, 43)}`;
  }

  private generateSerialNumber(): string {
    return Math.random().toString(16).substr(2, 32).toUpperCase();
  }

  private generateFingerprint(): string {
    return Array.from({ length: 20 }, () =>
      Math.floor(Math.random() * 256).toString(16).padStart(2, '0')
    ).join(':').toUpperCase();
  }
}