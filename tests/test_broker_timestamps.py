import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parent.parent


def test_broker_timestamps_and_dashboard_order_dates():
    node = shutil.which("node")
    if not node or not (ROOT / "node_modules/typescript").is_dir():
        pytest.skip("Node and local TypeScript are required")
    script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const Module = require('node:module');
const ts = require('typescript');
const root = process.cwd();
const RealDate = Date;
global.Date = class extends RealDate {
  constructor(value) { super(arguments.length ? value : '2026-11-24T15:30:00Z'); }
  static now() { return RealDate.parse('2026-11-24T15:30:00Z'); }
};
const files = new Map();
const mockFs = {
  async readFile(p, encoding) {
    const value = files.get(path.relative(root, p));
    if (value === undefined) throw new Error('ENOENT');
    return encoding ? value : Buffer.from(value);
  },
  async stat() { return { mtime: new Date() }; },
};
let cockpit;
function load(rel) {
  const filename = path.join(root, rel);
  const m = new Module(filename, module);
  m.paths = module.paths;
  m.require = id => id === 'fs/promises' ? mockFs : id === '@/lib/cockpit' ? cockpit : require(id);
  m._compile(ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true },
  }).outputText, filename);
  return m.exports;
}
cockpit = load('src/lib/cockpit.ts');
const seconds = 1795533252;
for (const raw of [seconds, String(seconds), seconds * 1000, String(seconds * 1000), seconds * 1e6, String(seconds * 1e6), '2026-11-24T15:14:12Z']) {
  for (const key of ['created_at', 'create_time', 'order_time']) {
    assert.equal(cockpit.brokerOrderTimestamp({ [key]: raw }), seconds, `${key}: ${raw}`);
  }
}
for (const raw of [null, undefined, '', '  ', 'not a timestamp', NaN, Infinity, 1e30, true, {}]) {
  assert.equal(cockpit.brokerOrderTimestamp({ create_time: raw }), null);
}
assert.equal(cockpit.brokerOrderTimestamp({ create_time: seconds * 1e6 + 123456 }), seconds + 0.123456);
function install(orders) {
  const payloads = {
    funds: { data: { total_asset: '99995.445', balance: '96779.555', mv: '3215.89' } },
    positions: { data: { positions: [{ symbol: 'BMY', qty: '29' }, { symbol: 'TEAM', qty: '10' }] } },
    orders: { data: { orders } },
  };
  const hashes = {};
  for (const [name, payload] of Object.entries(payloads)) {
    const raw = JSON.stringify(payload);
    files.set(`state/broker_live/${name}.json`, raw);
    hashes[name] = crypto.createHash('sha256').update(raw).digest('hex');
  }
  files.set('state/broker_live/snapshot.json', JSON.stringify({ account_id: '5830147', observed_at: Date.now() / 1000, sha256: hashes }));
}
(async () => {
  cockpit.loadCockpit = async () => ({ policy: { accounts: { competition_id: '5830147' } }, stamps: { policy: { as_of: null, stale: true, source: 'test' } } });
  const challenge = load('src/lib/challenge.ts');
  install([]);
  assert.equal((await cockpit.liveBroker('5830147')).orders_today, 0);
  assert.deepEqual((await challenge.loadChallenge()).ordersToday, []);
  install([
    { create_time: '1795533252000000', symbol: 'BMY', qty: '29', cum_qty: '29', avg_fill_price: '61.635' },
    { create_time: '1795533217000000', symbol: 'TEAM', qty: '10', cum_qty: '10', avg_fill_price: '143.105' },
    { create_time: 'bad', symbol: 'INVALID' },
    { symbol: 'MISSING' },
    { create_time: RealDate.parse('2026-11-24T04:59:59Z') * 1000, symbol: 'PREVIOUS_ET_DAY' },
    { create_time: RealDate.parse('2026-11-24T05:00:00Z') * 1000, symbol: 'ET_MIDNIGHT' },
  ]);
  const broker = await cockpit.liveBroker('5830147');
  assert.equal(broker.orders_today, 3);
  assert.equal(broker.positions.length, 2);
  assert.equal(broker.orders_raw.length, 6);
  const result = await challenge.loadChallenge();
  assert.deepEqual(result.ordersToday.map(o => o.code), ['BMY', 'TEAM', 'ET_MIDNIGHT']);
  assert.equal(result.ordersToday[0].ts, seconds);
  assert.equal(cockpit.etParts(new Date(result.ordersToday[0].ts * 1000)).hm, '10:14');
  assert.equal(result.ordersToday[0].filled, 29);
  assert.equal(result.ordersToday[0].avg_fill, 61.635);
  assert.equal(result.guardrails.orders_today, 3);
  assert.equal(await cockpit.liveBroker('5297175'), null);
  files.set('state/broker_live/orders.json', '{}');
  assert.equal(await cockpit.liveBroker('5830147'), null);
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
    result = subprocess.run([node, "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
