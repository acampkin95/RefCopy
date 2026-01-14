# =============================================================================
# Cloudflare MCP - Docker Container
# =============================================================================
# Multi-stage build for optimized production image
# =============================================================================

# Build stage
FROM node:18-alpine AS builder

# Set working directory
WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies (including dev dependencies for building)
RUN npm ci

# Copy source code
COPY . .

# Build TypeScript
RUN npm run build

# Production stage
FROM node:18-alpine AS production

# Set working directory
WORKDIR /app

# Create non-root user
RUN addgroup -g 1001 -S mcp-agent && \
    adduser -S -D -H -u 1001 -h /app -s /sbin/nologin -G mcp-agent -g mcp-agent mcp-agent

# Copy built application from builder stage
COPY --from=builder --chown=mcp-agent:mcp-agent /app/dist ./dist
COPY --from=builder --chown=mcp-agent:mcp-agent /app/node_modules ./node_modules
COPY --from=builder --chown=mcp-agent:mcp-agent /app/package.json ./
COPY --from=builder --chown=mcp-agent:mcp-agent /app/ecosystem.config.js ./

# Create necessary directories
RUN mkdir -p /var/log/cloudflare-mcp /var/lib/cloudflare-mcp /etc/cloudflare-mcp && \
    chown -R mcp-agent:mcp-agent /var/log/cloudflare-mcp /var/lib/cloudflare-mcp /etc/cloudflare-mcp

# Switch to non-root user
USER mcp-agent

# Expose port
EXPOSE 3003

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD node -e "require('http').get('http://localhost:3003/healthz', (res) => { process.exit(res.statusCode === 200 ? 0 : 1) })"

# Default command
CMD ["node", "dist/index.js"]

# Labels
LABEL maintainer="cloudflare-mcp@example.com" \
      description="Cloudflare MCP - Mesh Heartbeat and DNS Relay Agent" \
      version="1.1.0"
