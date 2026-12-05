// US10: isolated unit tests of the existing student request filtering function.
// Run from the repository root: node --test tests/test_us10.cjs
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'app.js'), 'utf8');

const fixtures = [
  {id: 1, reference: 'REQ-00001', title: 'Wi-Fi access', message: 'Laptop cannot connect', department_name: 'IT Helpdesk', status: 'Received'},
  {id: 2, reference: 'REQ-00002', title: 'Tuition receipt', message: 'Payment confirmation missing', department_name: 'Finance', status: 'Resolved'},
  {id: 3, reference: 'REQ-00003', title: 'Portal password', message: 'Need a reset', department_name: 'IT Helpdesk', status: 'In Progress'},
  {id: 4, reference: 'REQ-00004', title: 'Question', message: 'Нужна помощь', department_name: null, status: 'Escalated'}
];
function harness(rows = fixtures) {
  const list = {innerHTML: ''}, count = {textContent: ''};
  const inert = {addEventListener() {}};
  const context = vm.createContext({
    document: {
      getElementById(id) { return id === 'student-request-filter-count' ? count : inert; },
      querySelector(selector) { return selector === '.request-list' ? list : null; },
      addEventListener() {}
    },
    setInterval() {},
    // Prevent the application's startup session request from reaching a server.
    fetch() { return new Promise(() => {}); }
  });
  vm.runInContext(source, context, {filename: 'static/app.js'});
  context.fixtureRows = rows.map(r => ({...r}));
  // Stub presentation only; the real filtering function remains unchanged.
  vm.runInContext('state.requests = fixtureRows; studentCard = r => `<item>${r.reference}</item>`;', context);
  return function run(filters = {}) {
    context.filtersUnderTest = {query: '', status: '', department: '', ...filters};
    vm.runInContext('Object.assign(studentRequestFilters, filtersUnderTest); renderStudentRequestList();', context);
    return {ids: [...list.innerHTML.matchAll(/<item>(.*?)<\/item>/g)].map(m => m[1]), count: count.textContent, html: list.innerHTML};
  };
}
function expect(filters, ids) {
  const result = harness()(filters);
  assert.deepEqual(result.ids, ids);
  assert.equal(result.count, `Showing ${ids.length} of 4 requests`);
}
test('US10: no filters returns all owned requests', () => expect({}, fixtures.map(r => r.reference)));
test('US10: reference search', () => expect({query: 'req-00003'}, ['REQ-00003']));
test('US10: subject search ignores case and surrounding spaces', () => expect({query: '  WI-FI  '}, ['REQ-00001']));
test('US10: message search', () => expect({query: 'confirmation missing'}, ['REQ-00002']));
test('US10: department text search', () => expect({query: 'it helpdesk'}, ['REQ-00001', 'REQ-00003']));
test('US10: non-English message search', () => expect({query: 'ПОМОЩЬ'}, ['REQ-00004']));
test('US10: exact status filter', () => expect({status: 'Resolved'}, ['REQ-00002']));
test('US10: Open includes unresolved and escalated requests', () => expect({status: 'Open'}, ['REQ-00001', 'REQ-00003', 'REQ-00004']));
test('US10: department filter', () => expect({department: 'IT Helpdesk'}, ['REQ-00001', 'REQ-00003']));
test('US10: unassigned requests appear in staff review queue', () => expect({department: 'Staff review queue'}, ['REQ-00004']));
test('US10: search, status and department filters combine', () => expect({query: 'portal', status: 'In Progress', department: 'IT Helpdesk'}, ['REQ-00003']));
test('US10: no matching requests shows empty-filter message', () => {
  const r = harness()({query: 'nonexistent'});
  assert.deepEqual(r.ids, []);
  assert.equal(r.count, 'Showing 0 of 4 requests');
  assert.match(r.html, /No requests match these filters/);
});
test('US10: resetting filter values restores all requests', () => {
  const run = harness();
  assert.deepEqual(run({status: 'Resolved'}).ids, ['REQ-00002']);
  assert.deepEqual(run().ids, fixtures.map(r => r.reference));
});
