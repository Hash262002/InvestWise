const crypto = require('crypto');

function encryptionKey() {
  const encoded = process.env.LLM_CREDENTIAL_ENCRYPTION_KEY;
  if (!encoded || !/^[0-9a-fA-F]{64}$/.test(encoded)) {
    const error = new Error('LLM_CREDENTIAL_ENCRYPTION_KEY must be 64 hexadecimal characters');
    error.code = 'LLM_ENCRYPTION_NOT_CONFIGURED';
    throw error;
  }
  return Buffer.from(encoded, 'hex');
}

function encryptApiKey(apiKey, userId, provider) {
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv('aes-256-gcm', encryptionKey(), iv);
  cipher.setAAD(Buffer.from(`${userId}:${provider}`));
  const ciphertext = Buffer.concat([cipher.update(apiKey, 'utf8'), cipher.final()]);
  return {
    ciphertext: ciphertext.toString('base64'),
    iv: iv.toString('base64'),
    tag: cipher.getAuthTag().toString('base64'),
  };
}

function decryptApiKey(encrypted, userId, provider) {
  const decipher = crypto.createDecipheriv(
    'aes-256-gcm', encryptionKey(), Buffer.from(encrypted.iv, 'base64')
  );
  decipher.setAAD(Buffer.from(`${userId}:${provider}`));
  decipher.setAuthTag(Buffer.from(encrypted.tag, 'base64'));
  return Buffer.concat([
    decipher.update(Buffer.from(encrypted.ciphertext, 'base64')),
    decipher.final(),
  ]).toString('utf8');
}

module.exports = { encryptApiKey, decryptApiKey };
