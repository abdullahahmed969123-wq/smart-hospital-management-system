const assert = require('node:assert/strict');
const { test } = require('node:test');
const { toNodeConnectString } = require('../dist/database/oracle');
const OracleModel = require('../dist/database/oracleModel').default;

test('converts the shared TCPS URL to an Oracle Net descriptor', () => {
  assert.equal(
    toNodeConnectString('tcps://db.freesql.com:2484/26ai_un3c1'),
    '(DESCRIPTION=(ADDRESS=(PROTOCOL=TCPS)(HOST=db.freesql.com)(PORT=2484))(CONNECT_DATA=(SERVICE_NAME=26ai_un3c1))(SECURITY=(SSL_SERVER_DN_MATCH=YES)))'
  );
});

test('rejects malformed TCPS connection URLs', () => {
  assert.throws(() => toNodeConnectString('tcps://db.freesql.com/'));
});

test('aggregates inventory sales by month without including another user', async () => {
  const model = new OracleModel('sale');
  model.findAllDocuments = async () => [
    { user: 'user-1', date: '2024-01-03T00:00:00.000Z', quantity: 2, totalPrice: 10 },
    { user: 'user-1', date: '2024-01-14T00:00:00.000Z', quantity: 1, totalPrice: 5 },
    { user: 'user-2', date: '2024-01-04T00:00:00.000Z', quantity: 8, totalPrice: 80 }
  ];

  const result = await model.aggregate([
    { $match: { user: 'user-1', date: { $exists: true, $ne: null } } },
    {
      $group: {
        _id: { month: { $month: '$date' }, year: { $year: '$date' } },
        totalQuantity: { $sum: '$quantity' },
        totalRevenue: { $sum: '$totalPrice' }
      }
    },
    { $project: { month: '$_id.month', year: '$_id.year', totalQuantity: 1, totalRevenue: 1, _id: 0 } }
  ]);

  assert.deepEqual(result, [{ month: 1, year: 2024, totalQuantity: 3, totalRevenue: 15 }]);
});
