const { encryptApiKey, decryptApiKey } = require('../../src/services/llmCredentials');

describe('LLM credential encryption', () => {
  beforeEach(() => {
    process.env.LLM_CREDENTIAL_ENCRYPTION_KEY = 'ab'.repeat(32);
  });

  afterEach(() => {
    delete process.env.LLM_CREDENTIAL_ENCRYPTION_KEY;
  });

  test('encrypts using unique nonces and decrypts for the correct user and provider', () => {
    const first = encryptApiKey('test-api-key', 'user-1', 'openai');
    const second = encryptApiKey('test-api-key', 'user-1', 'openai');
    expect(first.ciphertext).not.toContain('test-api-key');
    expect(first.iv).not.toEqual(second.iv);
    expect(decryptApiKey(first, 'user-1', 'openai')).toBe('test-api-key');
    expect(() => decryptApiKey(first, 'user-2', 'openai')).toThrow();
    expect(() => decryptApiKey(first, 'user-1', 'gemini')).toThrow();
  });

  test('rejects missing encryption configuration and tampered ciphertext', () => {
    const encrypted = encryptApiKey('test-api-key', 'user-1', 'gemini');
    encrypted.tag = Buffer.alloc(16).toString('base64');
    expect(() => decryptApiKey(encrypted, 'user-1', 'gemini')).toThrow();
    delete process.env.LLM_CREDENTIAL_ENCRYPTION_KEY;
    expect(() => encryptApiKey('test-api-key', 'user-1', 'openai')).toThrow();
  });
});
