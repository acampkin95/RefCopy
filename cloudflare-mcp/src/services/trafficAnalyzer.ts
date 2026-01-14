import { logger } from '../utils/logger.js';
import type { CloudflareEnhancedDnsService } from './cloudflareEnhancedDnsService.js';

export interface TrafficMetrics {
  readonly domain: string;
  readonly timestamp: string;
  readonly requests: number;
  readonly bandwidth: number; // bytes
  readonly responseTime: number; // ms
  readonly errorRate: number; // percentage
  readonly geo: {
    readonly country: string;
    readonly continent: string;
    readonly colo: string; // Cloudflare data center
    readonly requests: number;
  };
  readonly topPaths: Array<{
    readonly path: string;
    readonly requests: number;
    readonly bandwidth: number;
  }>;
  readonly statusCodes: Record<string, number>;
  readonly threats: {
    readonly blocked: number;
    readonly challenged: number;
    readonly passed: number;
  };
}

export interface GeographicDistribution {
  readonly domain: string;
  readonly timeRange: string;
  readonly regions: Array<{
    readonly region: string;
    readonly country: string;
    readonly city?: string;
    readonly latitude: number;
    readonly longitude: number;
    readonly requests: number;
    readonly bandwidth: number;
    readonly avgResponseTime: number;
    readonly errorRate: number;
  }>;
  readonly totalRequests: number;
  readonly coverage: number; // percentage of global regions
}

export interface PerformanceAnalysis {
  readonly domain: string;
  readonly timeRange: string;
  readonly metrics: {
    readonly avgResponseTime: number;
    readonly p95ResponseTime: number;
    readonly p99ResponseTime: number;
    readonly ttfb: number; // Time to first byte
    readonly bandwidth: number;
    readonly cacheHitRate: number;
  };
  readonly bottlenecks: Array<{
    readonly type: 'dns' | 'origin' | 'network' | 'cache';
    readonly severity: 'low' | 'medium' | 'high' | 'critical';
    readonly description: string;
    readonly impact: string;
    readonly recommendation: string;
  }>;
  readonly trends: Array<{
    readonly metric: string;
    readonly trend: 'improving' | 'degrading' | 'stable';
    readonly changePercent: number;
    readonly period: string;
  }>;
}

export interface LoadBalancingRecommendation {
  readonly domain: string;
  readonly strategy: 'geographic' | 'performance' | 'failover' | 'weighted';
  readonly confidence: number; // 0-1
  readonly reasoning: string;
  readonly endpoints: Array<{
    readonly region: string;
    readonly ipAddress: string;
    readonly weight: number;
    readonly priority: number;
    readonly expectedTraffic: number;
  }>;
  readonly expectedImprovement: {
    readonly responseTime: number; // percentage improvement
    readonly availability: number;
    readonly loadDistribution: number;
  };
}

export interface AlertRule {
  readonly id: string;
  readonly name: string;
  readonly domain: string;
  readonly enabled: boolean;
  readonly conditions: Array<{
    readonly metric: 'responseTime' | 'errorRate' | 'requests' | 'bandwidth' | 'availability';
    readonly operator: '>' | '<' | '==' | '!=' | '>=' | '<=';
    readonly threshold: number;
    readonly duration: number; // seconds
  }>;
  readonly severity: 'info' | 'warning' | 'error' | 'critical';
  readonly notifications: Array<{
    readonly type: 'email' | 'webhook' | 'slack' | 'pagerduty';
    readonly destination: string;
    readonly template?: string;
  }>;
  readonly cooldown: number; // seconds between alerts
  readonly createdAt: string;
  readonly updatedAt: string;
}

export interface TrafficPattern {
  readonly domain: string;
  readonly pattern: 'normal' | 'spike' | 'ddos' | 'seasonal' | 'anomaly';
  readonly confidence: number;
  readonly description: string;
  readonly impact: 'low' | 'medium' | 'high' | 'critical';
  readonly recommendations: string[];
  readonly detectedAt: string;
  readonly duration: number; // seconds
  readonly metrics: {
    readonly requestIncrease: number; // percentage
    readonly errorIncrease: number;
    readonly responseTimeDelta: number; // ms
  };
}

export interface OptimizationSuggestion {
  readonly id: string;
  readonly domain: string;
  readonly type: 'dns' | 'cache' | 'compression' | 'routing' | 'security' | 'performance';
  readonly priority: 'low' | 'medium' | 'high' | 'critical';
  readonly title: string;
  readonly description: string;
  readonly implementation: string;
  readonly expectedBenefit: string;
  readonly effort: 'low' | 'medium' | 'high';
  readonly savings: {
    readonly bandwidth?: number; // bytes/month
    readonly responseTime?: number; // ms improvement
    readonly errorReduction?: number; // percentage
    readonly cost?: number; // monthly savings
  };
  readonly createdAt: string;
}

/**
 * Traffic Analysis and Geographic Routing Engine
 */
export class TrafficAnalyzer {
  private metrics = new Map<string, TrafficMetrics[]>();
  private alertRules = new Map<string, AlertRule>();
  private suggestions = new Map<string, OptimizationSuggestion>();
  private analysisTimer?: NodeJS.Timeout;
  private alertTimer?: NodeJS.Timeout;

  constructor(
    private readonly dnsService: CloudflareEnhancedDnsService,
    private readonly config: {
      readonly analyticsApiKey?: string;
      readonly analysisInterval?: number; // minutes
      readonly alertCheckInterval?: number; // minutes
      readonly retentionDays?: number;
    }
  ) {
    logger.info('Traffic Analyzer initialized', {
      analysisInterval: config.analysisInterval || 15,
      alertInterval: config.alertCheckInterval || 5,
      retention: config.retentionDays || 90,
    });
  }

  /**
   * Start traffic monitoring and analysis
   */
  public async start(): Promise<void> {
    logger.info('Starting traffic analysis');

    // Initial analysis
    await this.analyzeTrafficPatterns();

    // Set up periodic analysis
    this.analysisTimer = setInterval(async () => {
      try {
        await this.analyzeTrafficPatterns();
        await this.generateOptimizationSuggestions();
      } catch (error) {
        logger.error('Traffic analysis failed', { error });
      }
    }, (this.config.analysisInterval || 15) * 60 * 1000);

    // Set up alert monitoring
    this.alertTimer = setInterval(async () => {
      try {
        await this.checkAlerts();
      } catch (error) {
        logger.error('Alert checking failed', { error });
      }
    }, (this.config.alertCheckInterval || 5) * 60 * 1000);

    logger.info('Traffic analysis started');
  }

  /**
   * Stop traffic monitoring
   */
  public async stop(): Promise<void> {
    if (this.analysisTimer) {
      clearInterval(this.analysisTimer);
      this.analysisTimer = undefined;
    }

    if (this.alertTimer) {
      clearInterval(this.alertTimer);
      this.alertTimer = undefined;
    }

    logger.info('Traffic analysis stopped');
  }

  /**
   * Get traffic metrics for a domain
   */
  public async getTrafficMetrics(
    domain: string,
    timeRange: string = '24h'
  ): Promise<TrafficMetrics[]> {
    logger.debug('Getting traffic metrics', { domain, timeRange });

    // This would fetch from Cloudflare Analytics API
    // For now, return cached data
    return this.metrics.get(domain) || [];
  }

  /**
   * Analyze geographic distribution
   */
  public async analyzeGeographicDistribution(
    domain: string,
    timeRange: string = '24h'
  ): Promise<GeographicDistribution> {
    logger.debug('Analyzing geographic distribution', { domain, timeRange });

    const metrics = await this.getTrafficMetrics(domain, timeRange);

    // Aggregate geographic data
    const regionMap = new Map<string, {
      requests: number;
      bandwidth: number;
      responseTime: number;
      errors: number;
    }>();

    let totalRequests = 0;

    for (const metric of metrics) {
      const regionKey = `${metric.geo.country}-${metric.geo.continent}`;
      const existing = regionMap.get(regionKey) || {
        requests: 0,
        bandwidth: 0,
        responseTime: 0,
        errors: 0,
      };

      regionMap.set(regionKey, {
        requests: existing.requests + metric.geo.requests,
        bandwidth: existing.bandwidth + metric.bandwidth,
        responseTime: existing.responseTime + metric.responseTime,
        errors: existing.errors + (metric.requests * metric.errorRate / 100),
      });

      totalRequests += metric.geo.requests;
    }

    const regions = Array.from(regionMap.entries()).map(([key, data]) => {
      const [country, continent] = key.split('-');
      const avgResponseTime = metrics.length > 0 ? data.responseTime / metrics.length : 0;
      const errorRate = data.requests > 0 ? (data.errors / data.requests) * 100 : 0;

      return {
        region: continent,
        country,
        latitude: this.getCountryCoordinates(country).lat,
        longitude: this.getCountryCoordinates(country).lng,
        requests: data.requests,
        bandwidth: data.bandwidth,
        avgResponseTime,
        errorRate,
      };
    });

    return {
      domain,
      timeRange,
      regions: regions.sort((a, b) => b.requests - a.requests),
      totalRequests,
      coverage: (regions.length / 195) * 100, // Approximate country count
    };
  }

  /**
   * Perform comprehensive performance analysis
   */
  public async analyzePerformance(
    domain: string,
    timeRange: string = '24h'
  ): Promise<PerformanceAnalysis> {
    logger.debug('Analyzing performance', { domain, timeRange });

    const metrics = await this.getTrafficMetrics(domain, timeRange);
    const responseTimes = metrics.map(m => m.responseTime).sort((a, b) => a - b);

    const analysis: PerformanceAnalysis = {
      domain,
      timeRange,
      metrics: {
        avgResponseTime: this.calculateAverage(responseTimes),
        p95ResponseTime: this.calculatePercentile(responseTimes, 95),
        p99ResponseTime: this.calculatePercentile(responseTimes, 99),
        ttfb: this.calculateAverage(responseTimes) * 0.3, // Approximate TTFB
        bandwidth: metrics.reduce((sum, m) => sum + m.bandwidth, 0),
        cacheHitRate: this.calculateCacheHitRate(metrics),
      },
      bottlenecks: await this.identifyBottlenecks(domain, metrics),
      trends: await this.analyzeTrends(domain, metrics),
    };

    return analysis;
  }

  /**
   * Generate load balancing recommendations
   */
  public async generateLoadBalancingRecommendation(
    domain: string
  ): Promise<LoadBalancingRecommendation> {
    logger.debug('Generating load balancing recommendation', { domain });

    const geoDistribution = await this.analyzeGeographicDistribution(domain);
    const performance = await this.analyzePerformance(domain);

    // Analyze traffic patterns to determine optimal strategy
    const primaryRegions = geoDistribution.regions
      .filter(r => r.requests > geoDistribution.totalRequests * 0.05) // 5% threshold
      .sort((a, b) => b.requests - a.requests)
      .slice(0, 5);

    let strategy: LoadBalancingRecommendation['strategy'] = 'weighted';
    let reasoning = 'Weighted distribution based on traffic patterns';

    // Determine optimal strategy
    if (performance.metrics.avgResponseTime > 1000) {
      strategy = 'geographic';
      reasoning = 'Geographic routing recommended due to high response times';
    } else if (performance.bottlenecks.some(b => b.severity === 'critical')) {
      strategy = 'failover';
      reasoning = 'Failover strategy recommended due to critical performance issues';
    }

    const endpoints = primaryRegions.map((region, index) => ({
      region: region.region,
      ipAddress: this.generateRegionalIP(region.region), // Placeholder
      weight: Math.round((region.requests / geoDistribution.totalRequests) * 100),
      priority: index + 1,
      expectedTraffic: region.requests,
    }));

    return {
      domain,
      strategy,
      confidence: 0.85,
      reasoning,
      endpoints,
      expectedImprovement: {
        responseTime: strategy === 'geographic' ? 25 : 15,
        availability: strategy === 'failover' ? 35 : 10,
        loadDistribution: 20,
      },
    };
  }

  /**
   * Create alert rule
   */
  public async createAlertRule(
    rule: Omit<AlertRule, 'id' | 'createdAt' | 'updatedAt'>
  ): Promise<AlertRule> {
    const ruleId = this.generateId('alert');
    const now = new Date().toISOString();

    const newRule: AlertRule = {
      id: ruleId,
      createdAt: now,
      updatedAt: now,
      ...rule,
    };

    this.alertRules.set(ruleId, newRule);

    logger.info('Created alert rule', {
      ruleId,
      name: rule.name,
      domain: rule.domain,
      conditions: rule.conditions.length,
    });

    return newRule;
  }

  /**
   * Detect traffic patterns and anomalies
   */
  public async detectTrafficPatterns(domain: string): Promise<TrafficPattern[]> {
    logger.debug('Detecting traffic patterns', { domain });

    const metrics = await this.getTrafficMetrics(domain, '24h');
    const patterns: TrafficPattern[] = [];

    // Detect traffic spikes
    const avgRequests = this.calculateAverage(metrics.map(m => m.requests));
    const maxRequests = Math.max(...metrics.map(m => m.requests));

    if (maxRequests > avgRequests * 3) {
      patterns.push({
        domain,
        pattern: 'spike',
        confidence: 0.9,
        description: `Traffic spike detected: ${maxRequests} requests (${((maxRequests / avgRequests - 1) * 100).toFixed(1)}% above average)`,
        impact: maxRequests > avgRequests * 5 ? 'high' : 'medium',
        recommendations: [
          'Consider enabling rate limiting',
          'Review cache settings',
          'Monitor origin server capacity',
        ],
        detectedAt: new Date().toISOString(),
        duration: 3600, // Placeholder
        metrics: {
          requestIncrease: ((maxRequests / avgRequests - 1) * 100),
          errorIncrease: 0, // Would calculate from metrics
          responseTimeDelta: 50, // Would calculate from metrics
        },
      });
    }

    // Detect DDoS patterns
    const errorRates = metrics.map(m => m.errorRate);
    const avgErrorRate = this.calculateAverage(errorRates);

    if (avgErrorRate > 10 && maxRequests > avgRequests * 2) {
      patterns.push({
        domain,
        pattern: 'ddos',
        confidence: 0.8,
        description: `Potential DDoS detected: high error rate (${avgErrorRate.toFixed(1)}%) with traffic spike`,
        impact: 'critical',
        recommendations: [
          'Enable DDoS protection',
          'Review firewall rules',
          'Consider challenge pages',
          'Contact security team',
        ],
        detectedAt: new Date().toISOString(),
        duration: 1800,
        metrics: {
          requestIncrease: ((maxRequests / avgRequests - 1) * 100),
          errorIncrease: avgErrorRate,
          responseTimeDelta: 200,
        },
      });
    }

    return patterns;
  }

  /**
   * Get optimization suggestions
   */
  public getOptimizationSuggestions(domain: string): OptimizationSuggestion[] {
    const suggestions = Array.from(this.suggestions.values())
      .filter(s => s.domain === domain)
      .sort((a, b) => {
        const priorityOrder = { critical: 0, high: 1, medium: 2, low: 3 };
        return priorityOrder[a.priority] - priorityOrder[b.priority];
      });

    return suggestions;
  }

  /**
   * List alert rules
   */
  public listAlertRules(domain?: string): AlertRule[] {
    let rules = Array.from(this.alertRules.values());

    if (domain) {
      rules = rules.filter(rule => rule.domain === domain);
    }

    return rules.sort((a, b) => a.name.localeCompare(b.name));
  }

  // Private implementation methods

  private async analyzeTrafficPatterns(): Promise<void> {
    // Fetch traffic data from Cloudflare Analytics API
    // This would make actual API calls to get traffic metrics
    logger.debug('Analyzing traffic patterns across all domains');

    // Placeholder implementation
    const domains = ['acdev.host', 'snufaus.com', 'thatgirlalexa.com', 'velocitydigi.com'];

    for (const domain of domains) {
      const patterns = await this.detectTrafficPatterns(domain);
      for (const pattern of patterns) {
        logger.info('Traffic pattern detected', {
          domain: pattern.domain,
          pattern: pattern.pattern,
          impact: pattern.impact,
          confidence: pattern.confidence,
        });
      }
    }
  }

  private async generateOptimizationSuggestions(): Promise<void> {
    logger.debug('Generating optimization suggestions');

    // This would analyze current performance and generate suggestions
    // For now, generate some sample suggestions
    const domains = ['acdev.host', 'snufaus.com'];

    for (const domain of domains) {
      const performance = await this.analyzePerformance(domain);

      if (performance.metrics.avgResponseTime > 500) {
        const suggestionId = this.generateId('suggestion');
        this.suggestions.set(suggestionId, {
          id: suggestionId,
          domain,
          type: 'cache',
          priority: 'high',
          title: 'Improve cache hit ratio',
          description: `Average response time of ${performance.metrics.avgResponseTime}ms indicates potential caching issues`,
          implementation: 'Review cache rules and TTL settings in Cloudflare dashboard',
          expectedBenefit: 'Reduce response time by 30-50%',
          effort: 'medium',
          savings: {
            responseTime: 200,
            bandwidth: 1024 * 1024 * 100, // 100MB/month
          },
          createdAt: new Date().toISOString(),
        });
      }
    }
  }

  private async checkAlerts(): Promise<void> {
    logger.debug('Checking alert conditions');

    for (const rule of this.alertRules.values()) {
      if (!rule.enabled) continue;

      try {
        const metrics = await this.getTrafficMetrics(rule.domain, '1h');
        const triggered = await this.evaluateAlertConditions(rule, metrics);

        if (triggered) {
          await this.sendAlert(rule, metrics);
        }
      } catch (error) {
        logger.error('Alert check failed', { ruleId: rule.id, error });
      }
    }
  }

  private async evaluateAlertConditions(
    rule: AlertRule,
    metrics: TrafficMetrics[]
  ): Promise<boolean> {
    if (metrics.length === 0) return false;

    const latestMetric = metrics[metrics.length - 1];

    for (const condition of rule.conditions) {
      let value: number;

      switch (condition.metric) {
        case 'responseTime':
          value = latestMetric.responseTime;
          break;
        case 'errorRate':
          value = latestMetric.errorRate;
          break;
        case 'requests':
          value = latestMetric.requests;
          break;
        case 'bandwidth':
          value = latestMetric.bandwidth;
          break;
        case 'availability':
          value = 100 - latestMetric.errorRate; // Simplified availability calculation
          break;
        default:
          continue;
      }

      const triggered = this.evaluateCondition(value, condition.operator, condition.threshold);
      if (!triggered) return false; // All conditions must be met
    }

    return true;
  }

  private evaluateCondition(value: number, operator: string, threshold: number): boolean {
    switch (operator) {
      case '>':
        return value > threshold;
      case '<':
        return value < threshold;
      case '>=':
        return value >= threshold;
      case '<=':
        return value <= threshold;
      case '==':
        return value === threshold;
      case '!=':
        return value !== threshold;
      default:
        return false;
    }
  }

  private async sendAlert(rule: AlertRule, metrics: TrafficMetrics[]): Promise<void> {
    logger.warn('Alert triggered', {
      ruleId: rule.id,
      ruleName: rule.name,
      domain: rule.domain,
      severity: rule.severity,
    });

    for (const notification of rule.notifications) {
      try {
        await this.sendNotification(notification, rule, metrics);
      } catch (error) {
        logger.error('Failed to send alert notification', {
          type: notification.type,
          destination: notification.destination,
          error,
        });
      }
    }
  }

  private async sendNotification(
    notification: AlertRule['notifications'][0],
    rule: AlertRule,
    metrics: TrafficMetrics[]
  ): Promise<void> {
    const latestMetric = metrics[metrics.length - 1];

    const message = `[${rule.severity.toUpperCase()}] ${rule.name}
Domain: ${rule.domain}
Timestamp: ${latestMetric.timestamp}
Response Time: ${latestMetric.responseTime}ms
Error Rate: ${latestMetric.errorRate}%
Requests: ${latestMetric.requests}`;

    switch (notification.type) {
      case 'email':
        // Send email notification
        logger.info('Sending email alert', { to: notification.destination });
        break;
      case 'webhook':
        // Send webhook notification
        await fetch(notification.destination, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            rule: rule.name,
            domain: rule.domain,
            severity: rule.severity,
            metric: latestMetric,
            message,
          }),
        });
        break;
      case 'slack':
        // Send Slack notification
        await fetch(notification.destination, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: message }),
        });
        break;
      default:
        logger.warn('Unknown notification type', { type: notification.type });
    }
  }

  private async identifyBottlenecks(
    domain: string,
    metrics: TrafficMetrics[]
  ): Promise<PerformanceAnalysis['bottlenecks']> {
    const bottlenecks: PerformanceAnalysis['bottlenecks'] = [];

    const avgResponseTime = this.calculateAverage(metrics.map(m => m.responseTime));
    const avgErrorRate = this.calculateAverage(metrics.map(m => m.errorRate));

    if (avgResponseTime > 1000) {
      bottlenecks.push({
        type: 'origin',
        severity: avgResponseTime > 2000 ? 'critical' : 'high',
        description: `High average response time: ${avgResponseTime.toFixed(0)}ms`,
        impact: 'Poor user experience and potential SEO impact',
        recommendation: 'Optimize origin server performance or implement caching',
      });
    }

    if (avgErrorRate > 5) {
      bottlenecks.push({
        type: 'origin',
        severity: avgErrorRate > 10 ? 'critical' : 'medium',
        description: `High error rate: ${avgErrorRate.toFixed(1)}%`,
        impact: 'Service reliability issues',
        recommendation: 'Investigate origin server errors and implement monitoring',
      });
    }

    return bottlenecks;
  }

  private async analyzeTrends(
    domain: string,
    metrics: TrafficMetrics[]
  ): Promise<PerformanceAnalysis['trends']> {
    // This would compare with historical data to identify trends
    // For now, return placeholder trends
    return [
      {
        metric: 'responseTime',
        trend: 'stable',
        changePercent: 2.5,
        period: '7d',
      },
      {
        metric: 'errorRate',
        trend: 'improving',
        changePercent: -15.3,
        period: '7d',
      },
    ];
  }

  private calculateAverage(values: number[]): number {
    if (values.length === 0) return 0;
    return values.reduce((sum, val) => sum + val, 0) / values.length;
  }

  private calculatePercentile(values: number[], percentile: number): number {
    if (values.length === 0) return 0;
    const index = Math.ceil((percentile / 100) * values.length) - 1;
    return values[Math.max(0, Math.min(index, values.length - 1))];
  }

  private calculateCacheHitRate(metrics: TrafficMetrics[]): number {
    // This would calculate actual cache hit rate from Cloudflare metrics
    // For now, return a placeholder
    return 85.5;
  }

  private getCountryCoordinates(country: string): { lat: number; lng: number } {
    // Simplified country coordinates mapping
    const coords: Record<string, { lat: number; lng: number }> = {
      US: { lat: 39.8283, lng: -98.5795 },
      GB: { lat: 55.3781, lng: -3.4360 },
      DE: { lat: 51.1657, lng: 10.4515 },
      FR: { lat: 46.2276, lng: 2.2137 },
      JP: { lat: 36.2048, lng: 138.2529 },
      AU: { lat: -25.2744, lng: 133.7751 },
      CA: { lat: 56.1304, lng: -106.3468 },
      BR: { lat: -14.2350, lng: -51.9253 },
    };

    return coords[country] || { lat: 0, lng: 0 };
  }

  private generateRegionalIP(region: string): string {
    // Generate placeholder regional IPs
    const regionIPs: Record<string, string> = {
      'North America': '203.0.113.10',
      'Europe': '203.0.113.20',
      'Asia': '203.0.113.30',
      'Oceania': '203.0.113.40',
      'South America': '203.0.113.50',
      'Africa': '203.0.113.60',
    };

    return regionIPs[region] || '203.0.113.100';
  }

  private generateId(prefix: string): string {
    return `${prefix}-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  }
}