module.exports = {
  apps: [
    {
      name: 'cloudflare-mcp',
      script: './dist/index.js',
      cwd: '/opt/cloudflare-mcp',

      // Instances and execution mode
      instances: 1,
      exec_mode: 'fork', // Use fork mode for MCP stdio transport

      // Environment
      env: {
        NODE_ENV: 'production',
        CLOUDFLARE_MCP_LOG_LEVEL: 'info',
        CLOUDFLARE_MCP_HOST: '0.0.0.0',
        CLOUDFLARE_MCP_PORT: '3003',
        CLOUDFLARE_MCP_DB_PATH: '/var/lib/cloudflare-mcp/mesh-registry.db',
      },

      // Environment file (overrides env above)
      env_file: '/etc/cloudflare-mcp/cloudflare-mcp.env',

      // Restart configuration
      autorestart: true,
      max_restarts: 10,
      min_uptime: '10s',
      restart_delay: 5000,
      exp_backoff_restart_delay: 100,

      // Watch and ignore patterns
      watch: false,
      ignore_watch: [
        'node_modules',
        '*.log',
        '*.db',
        '*.db-shm',
        '*.db-wal',
        'data',
        'logs'
      ],

      // Logging
      error_file: '/var/log/cloudflare-mcp/error.log',
      out_file: '/var/log/cloudflare-mcp/output.log',
      log_file: '/var/log/cloudflare-mcp/combined.log',
      log_date_format: 'YYYY-MM-DD HH:mm:ss Z',
      merge_logs: true,

      // Advanced features
      time: true, // Prefix logs with timestamp
      kill_timeout: 5000, // Time to wait for graceful shutdown
      wait_ready: false, // Don't wait for ready signal (stdio-based)
      listen_timeout: 10000,
      shutdown_with_message: true,

      // Resource limits
      max_memory_restart: '2G',

      // User/Group (if PM2 running as root)
      // uid: "mcp-agent",
      // gid: "mcp-agent",

      // Source map support
      source_map_support: true,

      // Metadata
      vizion: false, // Disable git metadata

      // Health monitoring
      max_memory_restart: '2G',
      min_uptime: '10s',
    },
  ],

  // Deployment configuration (optional)
  deploy: {
    production: {
      user: 'deploy',
      host: 'acdev.host',
      ref: 'origin/main',
      repo: 'git@github.com:yourusername/cloudflare-mcp.git',
      path: '/opt/cloudflare-mcp',
      'post-deploy':
        'npm install && npm run build && pm2 reload ecosystem.config.js --env production',
      'pre-deploy-local': "echo 'Deploying to production server'",
    },
  },
};
