/**
 * Global Jest setup for all tests
 */

// Increase timeout for async operations
jest.setTimeout(10000);

// Mock console methods to reduce noise in test output
const originalError = console.error;
const originalWarn = console.warn;

beforeAll(() => {
  console.error = jest.fn();
  console.warn = jest.fn();
});

afterAll(() => {
  console.error = originalError;
  console.warn = originalWarn;
});

// Global test environment setup
beforeEach(() => {
  // Reset all mocks before each test
  jest.clearAllMocks();
});

afterEach(() => {
  // Clean up any hanging promises or timers
  jest.runOnlyPendingTimers();
  jest.useRealTimers();
});