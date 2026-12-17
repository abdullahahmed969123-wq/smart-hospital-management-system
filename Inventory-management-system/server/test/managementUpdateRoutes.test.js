const assert = require('node:assert/strict');
const { test } = require('node:test');

const brandRoutes = require('../dist/modules/brand/brand.routes').default;
const brandController = require('../dist/modules/brand/brand.controllers').default;
const categoryRoutes = require('../dist/modules/category/category.routes').default;
const categoryController = require('../dist/modules/category/category.controllers').default;
const purchaseRoutes = require('../dist/modules/purchase/purchase.routes').default;
const purchaseController = require('../dist/modules/purchase/purchase.controller').default;

const getPatchHandler = (router) => {
  const layer = router.stack.find(
    (item) => item.route?.path === '/:id' && item.route.methods.patch
  );
  assert.ok(layer, 'expected a PATCH /:id route');

  const handlers = layer.route.stack;
  return handlers[handlers.length - 1].handle;
};

test('category, brand, and purchase PATCH routes use their update controllers', () => {
  assert.equal(getPatchHandler(categoryRoutes), categoryController.update);
  assert.equal(getPatchHandler(brandRoutes), brandController.update);
  assert.equal(getPatchHandler(purchaseRoutes), purchaseController.update);
});
