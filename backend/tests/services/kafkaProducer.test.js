jest.mock('../../src/config/kafka', () => ({ getProducer: jest.fn() }));

const { getProducer } = require('../../src/config/kafka');
const { sendAnalysisRequest } = require('../../src/services/kafkaProducer');

test('sends stored prices and values, including legacy and zero-price holdings', async () => {
  const send = jest.fn().mockResolvedValue();
  getProducer.mockReturnValue({ send });
  const holding = {
    symbol: 'TCS', name: 'TCS', assetType: 'stock', sector: 'IT', exchange: 'NSE',
    quantity: 5, averageCost: 2000, totalCost: 10000, currentValue: 9000, isActive: true,
  };
  await sendAnalysisRequest('portfolio', 'user', {
    name: 'Test', totalInvested: 30000, currentValue: 18000, currency: 'INR', type: 'growth',
    holdings: [
      { ...holding, marketData: { currentPrice: 1800 } },
      { ...holding, symbol: 'LEGACY', marketData: { currentPrice: 0 } },
      { ...holding, symbol: 'ZERO', currentValue: 0, marketData: { currentPrice: 0, lastUpdated: new Date() } },
      { ...holding, symbol: 'OLD-ZERO', currentValue: 0, marketData: { currentPrice: 0 } },
      { ...holding, symbol: 'INACTIVE', isActive: false },
    ],
  });
  const message = JSON.parse(send.mock.calls[0][0].messages[0].value);
  expect(message.portfolio.holdings).toHaveLength(4);
  expect(message.portfolio.holdings.map(h => [h.symbol, h.currentPrice, h.currentValue])).toEqual([
    ['TCS', 1800, 9000], ['LEGACY', 1800, 9000], ['ZERO', 0, 0], ['OLD-ZERO', 2000, 10000],
  ]);
});

test('does not send a holding with a missing current value', async () => {
  const send = jest.fn();
  getProducer.mockReturnValue({ send });
  await expect(sendAnalysisRequest('portfolio', 'user', {
    holdings: [{ symbol: 'TCS', isActive: true }],
  })).rejects.toThrow('Missing or invalid current value');
  expect(send).not.toHaveBeenCalled();
});
