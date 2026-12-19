const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const source = fs.readFileSync(path.join(__dirname, '../src/services/csvService.ts'), 'utf8');
const code = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS },
}).outputText;
const calls = [];
const exportsObject = {};
vm.runInNewContext(code, {
  exports: exportsObject,
  require: () => ({ default: { post: async (...args) => { calls.push(args); return { data: {} }; } } }),
});

test('CSV prices reach the import request', async () => {
  const file = { text: async () => 'symbol,name,quantity,averageCost,currentPrice,currentValue\nTCS,TCS,5,2000,1800,9000' };
  const holdings = await exportsObject.parseCSVFile(file);
  assert.equal(holdings[0].currentPrice, 1800);
  assert.equal(holdings[0].currentValue, 9000);
  await exportsObject.importHoldingsToPortfolio('portfolio', holdings);
  assert.equal(calls[0][1].holdings[0].currentPrice, 1800);
  assert.equal(calls[0][1].holdings[0].currentValue, 9000);
});

test('rejects invalid and inconsistent CSV prices while accepting older CSVs', async () => {
  const file = text => ({ text: async () => text });
  const headers = 'symbol,name,quantity,averageCost,currentPrice,currentValue\n';
  await assert.rejects(exportsObject.parseCSVFile(file(headers + 'TCS,TCS,5,2000,bad,9000')), /non-negative/);
  await assert.rejects(exportsObject.parseCSVFile(file(headers + 'TCS,TCS,5,2000,1800,9999')), /must equal/);
  const legacy = await exportsObject.parseCSVFile(file('symbol,name,quantity,averageCost\nTCS,TCS,5,2000'));
  assert.equal(legacy[0].currentPrice, undefined);
  assert.equal(legacy[0].currentValue, undefined);
});
