const express = require('express');
const crypto = require('crypto');
const mongoose = require('mongoose');
const User = require('../models/User');
const Portfolio = require('../models/Portfolio');
const { decryptApiKey } = require('../services/llmCredentials');
const logger = require('../utils/logger');

const router = express.Router();

router.post('/llm-credential', async (req, res) => {
  res.set('Cache-Control', 'no-store');
  const expected = process.env.AI_SERVICE_TOKEN;
  const provided = req.get('Authorization') || '';
  if (!expected || expected.length < 32) {
    logger.error('AI_SERVICE_TOKEN must contain at least 32 characters');
    return res.status(503).json({ error: 'Service unavailable' });
  }
  const expectedBuffer = Buffer.from(`Bearer ${expected}`);
  const providedBuffer = Buffer.from(provided);
  if (expectedBuffer.length !== providedBuffer.length ||
      !crypto.timingSafeEqual(expectedBuffer, providedBuffer)) {
    return res.status(401).json({ error: 'Unauthorized' });
  }
  const { userId, portfolioId } = req.body;
  if (!mongoose.isValidObjectId(userId) || !mongoose.isValidObjectId(portfolioId)) {
    return res.status(400).json({ error: 'Invalid request' });
  }
  try {
    const portfolio = await Portfolio.exists({ _id: portfolioId, user: userId, isActive: true });
    if (!portfolio) return res.status(404).json({ error: 'Portfolio not found' });
    const user = await User.findOne({ _id: userId, isActive: true })
      .select('+apiKey.ciphertext +apiKey.iv +apiKey.tag');
    if (!user || !user.llmClient || !user.apiKey || !user.apiKey.ciphertext) {
      return res.status(404).json({ error: 'No API key configured' });
    }
    return res.json({
      provider: user.llmClient,
      apiKey: decryptApiKey(user.apiKey, userId, user.llmClient),
    });
  } catch (error) {
    logger.error('Failed to retrieve AI credential');
    return res.status(500).json({ error: 'Failed to retrieve AI credential' });
  }
});

module.exports = router;
