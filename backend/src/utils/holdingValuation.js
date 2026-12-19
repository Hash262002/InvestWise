const getHoldingCurrentValue = holding => (
  holding.currentValue === 0 && !holding.marketData?.lastUpdated
    ? (holding.totalCost ?? holding.currentValue)
    : holding.currentValue
);

module.exports = { getHoldingCurrentValue };
