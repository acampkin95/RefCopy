/** @type {import('jest').Config} */
module.exports = {
  preset: 'ts-jest',
  testEnvironment: 'node',
  roots: ['<rootDir>/jest'],
  moduleNameMapper: {
    '^(\\.{1,2}/.*)\\.js$': '$1',
  },
  transform: {
    '^.+\\.tsx?$': [
      'ts-jest',
      {
        tsconfig: 'tsconfig.json',
        useESM: true,
      },
    ],
  },
  coverageDirectory: 'coverage',
  testMatch: [
    '**/jest/**/*.test.ts',
    '**/jest/**/*.spec.ts',
  ],
  collectCoverageFrom: [
    'src/**/*.ts',
    '!src/index.ts',
    '!src/**/*.d.ts',
    '!src/**/__tests__/**',
    '!src/**/*.test.ts',
    '!src/**/*.spec.ts',
  ],
  coverageReporters: ['text', 'lcov', 'html'],
  setupFilesAfterEnv: ['<rootDir>/jest/setup.ts'],
  testTimeout: 30000,
  verbose: true,
  // Separate unit and integration tests
  projects: [
    {
      displayName: 'unit',
      preset: 'ts-jest',
      testEnvironment: 'node',
      roots: ['<rootDir>/jest'],
      moduleNameMapper: {
        '^(\\.{1,2}/.*)\\.js$': '$1',
      },
      transform: {
        '^.+\\.tsx?$': [
          'ts-jest',
          {
            tsconfig: 'tsconfig.json',
            useESM: true,
          },
        ],
      },
      testMatch: ['**/jest/tools/**/*.test.ts', '**/jest/utils/**/*.test.ts'],
      setupFilesAfterEnv: ['<rootDir>/jest/setup.ts'],
      testTimeout: 10000,
    },
    {
      displayName: 'integration',
      preset: 'ts-jest',
      testEnvironment: 'node',
      roots: ['<rootDir>/jest'],
      moduleNameMapper: {
        '^(\\.{1,2}/.*)\\.js$': '$1',
      },
      transform: {
        '^.+\\.tsx?$': [
          'ts-jest',
          {
            tsconfig: 'tsconfig.json',
            useESM: true,
          },
        ],
      },
      testMatch: ['**/jest/services/**/*.test.ts', '**/jest/integration/**/*.test.ts'],
      setupFilesAfterEnv: ['<rootDir>/jest/integration/setup.ts'],
      testTimeout: 30000,
    },
  ],
};
