/** Tests the same JavaScript functions that run in the browser. No live user data. */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext, createContext } from 'node:vm';
import { webcrypto } from 'node:crypto';

const listeners = {};
const root = { innerHTML: '' };
const modal = { querySelector: () => null, close() {} };
const document = {
  querySelector: selector => selector === '#root' ? root : modal,
  addEventListener: (event, handler) => { listeners[event] = handler; }
};
const ctx = createContext({
  document, window: { addEventListener() {} }, location: { hash: '' },
  crypto: webcrypto, URL, Intl, console, setTimeout, clearTimeout
});
const source = readFileSync(new URL('../gullak/static/app.js', import.meta.url), 'utf8');
// Avoid the automatic network bootstrap when exercising pure render functions.
runInNewContext(source.replace(/void start\(\);\s*$/, ''), ctx);
const run = code => runInNewContext(code, ctx);
assert.equal(run('paise("100.01")'), 10001);
assert.equal(run('paise("0.10")'), 10);
assert.equal(run('paise("1000000000")'), 100000000000);
for (const input of ['-1','1e3','1.234','1000000000.01','abc','']) {
  assert.throws(() => run('paise('+JSON.stringify(input)+')'));
}
assert.equal(run('esc(\'<img src=x onerror="a">\')'), '&lt;img src=x onerror=&quot;a&quot;&gt;');
assert.match(run('randomKey()'), /^[a-f0-9]{32}$/);
assert.notEqual(run('randomKey()'), run('randomKey()'));
assert.match(run('money(123456789)'), /12,34,567.89/);
run(`session={username:"test-workspace",csrf:"token"};
data={today:"2026-12-22",accounts:[],scores:[],payments:[],payment_count:0,stats:{
  total_balance:0,card_balance:0,credit_limit:0,utilization:null,due_30:0,overdue:0,overdue_count:0,due_accounts:[]
},actions:[],preferences:{budget:null,target:30,review_date:null},saved_plan:null};`);
assert.match(run('overviewPage()'), /Start with your actual balances/);
assert.match(run('accountsPage()'), /No accounts yet/);
assert.match(run('planPage()'), /Calculate plan/);
assert.match(run('progressPage()'), /No score recorded for this bureau/);
assert.match(run('settingsPage()'), /Download data \(JSON\)/);
run(`data.accounts=[{id:1,name:"<test>",kind:"card",balance:7500000,credit_limit:10000000,due:500000,due_date:"2026-12-25",as_of:"2026-12-22",version:1}];
data.stats={total_balance:7500000,card_balance:7500000,credit_limit:10000000,utilization:75,due_30:500000,overdue:0,overdue_count:0,due_accounts:data.accounts};
data.scores=[{id:1,bureau:"CIBIL",score:680,observed_on:"2026-11-22"},{id:2,bureau:"CIBIL",score:700,observed_on:"2026-12-22"}];
data.actions=[{priority:"next",title:"Review <credit>",detail:"<script>",link:"plan",amount:500000}];`);
assert.match(run('overviewPage()'), /75%/);
assert.match(run('overviewPage()'), /700/);
assert.match(run('overviewPage()'), /&lt;script&gt;/);
assert.doesNotMatch(run('overviewPage()'), /<script>/);
assert.match(run('accountsPage()'), /&lt;test&gt;/);
assert.match(run('accountsPage()'), /Record payment/);
assert.match(run('progressPage()'), /\+20/);
assert.match(run('progressPage()'), /score-chart/);
run('bureauFilter="Experian"');
assert.match(run('progressPage()'), /No score recorded for this bureau/);
assert.equal(typeof listeners.submit, 'function');
assert.equal(typeof listeners.click, 'function');
assert.equal(typeof listeners.input, 'function');
console.log('Frontend JavaScript checks passed: currency parsing and formatting, escaping, secure request keys, empty and populated views, score filtering, action bindings.');
