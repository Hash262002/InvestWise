const { v4: uuidv4 } = require('uuid');
const { getProducer } = require('../config/kafka');
const logger = require('../utils/logger');
const { getHoldingCurrentValue } = require('../utils/holdingValuation');

/**
 * Send analysis request to Kafka topic
 */
const sendAnalysisRequest = async (portfolioId, userId, portfolio) => {
  const producer = getProducer();
  
  if (!producer) {
    throw new Error('Kafka producer not connected');
  }

  const message = {
    messageId: uuidv4(),
    portfolioId: portfolioId.toString(),
    userId: userId.toString(),
    portfolio: {
      name: portfolio.name,
      totalInvested: portfolio.totalInvested,
      currentValue: portfolio.currentValue,
      currency: portfolio.currency,
      type: portfolio.type,
      holdings: portfolio.holdings
        .filter(h => h.isActive)
        .map(h => {
          const currentValue = getHoldingCurrentValue(h);
          if (!Number.isFinite(currentValue)) {
            throw new Error(`Missing or invalid current value for holding ${h.symbol}`);
          }
          const currentPrice = h.marketData?.currentPrice ||
            (h.quantity > 0 ? currentValue / h.quantity : 0);
          if (!Number.isFinite(currentPrice)) {
            throw new Error(`Missing or invalid current price for holding ${h.symbol}`);
          }
          return {
            symbol: h.symbol,
            name: h.name,
            assetType: h.assetType,
            sector: h.sector,
            exchange: h.exchange,
            quantity: h.quantity,
            averageCost: h.averageCost,
            totalCost: h.totalCost,
            currentPrice,
            currentValue,
            isActive: h.isActive
          };
        }),
    },
    requestedAt: new Date().toISOString(),
  };

  const topic = process.env.KAFKA_REQUEST_TOPIC || 'portfolio-analysis-requests';

  try {
    await producer.send({
      topic,
      messages: [
        {
          key: portfolioId.toString(),
          value: JSON.stringify(message),
          headers: {
            'correlation-id': message.messageId,
            'source': 'backend-service',
          },
        },
      ],
    });

    logger.info('Analysis request sent to Kafka', {
      messageId: message.messageId,
      portfolioId,
      topic,
    });

    return message.messageId;
  } catch (error) {
    logger.error('Failed to send analysis request:', error);
    throw error;
  }
};

module.exports = {
  sendAnalysisRequest,
};
