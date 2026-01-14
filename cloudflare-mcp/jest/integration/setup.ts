/**
 * Integration test setup with real database connections
 */

import { setupTestEnvironment, teardownTestEnvironment } from '../utils/testHelpers.js';

// Extended timeout for integration tests
jest.setTimeout(30000);

// Global integration test environment setup
beforeAll(async () => {
  setupTestEnvironment();

  // Additional integration test setup
  process.env.INTEGRATION_TEST = 'true';

  // Mock external API calls to prevent real API requests during tests
  global.fetch = jest.fn();

  console.log('Integration test environment initialized');
});

afterAll(async () => {
  teardownTestEnvironment();

  // Cleanup integration test environment
  delete process.env.INTEGRATION_TEST;

  console.log('Integration test environment cleaned up');
});

// Mock external dependencies for integration tests
jest.mock('../../src/utils/logger.js', () => ({
  logger: {
    info: jest.fn(),
    warn: jest.fn(),
    error: jest.fn(),
    debug: jest.fn(),
  },
}));