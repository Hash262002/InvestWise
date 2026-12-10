const Portfolio = require('../../src/models/Portfolio');
const { startBatchConsumer, processBatch, stopBatchConsumer } = require('../../src/services/kafkaConsumer');

test('consumer preserves snapshot metrics in the portfolio schema', async () => {
  const metrics = {
    totalReturn: 7.14,
    totalInvested: 28000,
    currentValue: 30000,
    unrealizedGainLoss: 2000,
  };
  const bulkWrite = jest.spyOn(Portfolio, 'bulkWrite').mockResolvedValue({
    matchedCount: 1,
    modifiedCount: 1,
  });
  let eachMessage;
  const consumer = {
    run: jest.fn(async options => { eachMessage = options.eachMessage; }),
  };
  try {
    await startBatchConsumer(consumer);
    await eachMessage({
      topic: 'portfolio-analysis-results',
      partition: 0,
      message: { value: Buffer.from(JSON.stringify({
        portfolioId: 'portfolio-1',
        messageId: 'message-1',
        status: 'completed',
        completedAt: '2026-01-01T00:00:00Z',
        analysis: { metrics },
      })) },
    });
    await processBatch();
    const savedAnalysis = bulkWrite.mock.calls[0][0][0].updateOne.update.$set['analytics.lastAnalysis'];
    const document = new Portfolio({ analytics: { lastAnalysis: savedAnalysis } });
    expect(document.analytics.lastAnalysis.metrics.toObject()).toEqual(metrics);
  } finally {
    await stopBatchConsumer();
    bulkWrite.mockRestore();
  }
});
