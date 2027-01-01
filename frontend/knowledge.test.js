const test = require('node:test');
const assert = require('node:assert/strict');
const { createApi, parseFields, changedFields, schemas } = require('./knowledge_api.js');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}

function setupPage(hash = '') {
  class Node {
    constructor(tag = 'div') {
      this.tagName = tag.toUpperCase(); this.children = []; this.listeners = {}; this.textContent = ''; this.disabled = false;
      const classes = new Set();
      this.classList = { add: name => classes.add(name), remove: name => classes.delete(name), contains: name => classes.has(name), toggle: (name, on) => on ? classes.add(name) : classes.delete(name) };
    }
    append(...nodes) { this.children.push(...nodes); }
    replaceChildren(...nodes) { this.children = nodes; }
    addEventListener(name, handler) { this.listeners[name] = handler; }
    setAttribute() {}
    scrollIntoView() {}
    querySelector() { return submit; }
    fire(name) { return this.listeners[name]({ preventDefault() {}, currentTarget: this }); }
  }
  const nodes = new Map(); const submit = new Node('button');
  const document = { querySelector: selector => { if (!nodes.has(selector)) nodes.set(selector, new Node()); return nodes.get(selector); }, createElement: tag => new Node(tag), createTextNode: text => ({ textContent: text }) };
  const requests = [];
  const api = {
    list: () => Promise.resolve({ items: [{ id: 'a', name: 'A' }, { id: 'b', name: 'B' }], total: 2, offset: 0, limit: 20 }),
    get: (type, id) => { const request = deferred(); requests.push({ kind: 'get', type, id, ...request }); return request.promise; },
    create: () => { const request = deferred(); requests.push({ kind: 'save', ...request }); return request.promise; },
    update: () => { const request = deferred(); requests.push({ kind: 'save', ...request }); return request.promise; },
    delete: () => { requests.push({ kind: 'delete' }); return Promise.resolve(); }
  };
  const listeners = {};
  const window = { Knowledge: { schemas, parseFields: () => ({ name: 'changed' }), changedFields, createApi: () => api }, location: { port: '', hash }, addEventListener: (name, callback) => { listeners[name] = callback; }, fetch() {}, confirm: () => true };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, 'knowledge.js'), 'utf8'), { window, document, FormData: class { entries() { return []; } } });
  const node = name => document.querySelector('#knowledge-' + name);
  const select = index => node('list').children[index].children[0].children[0].fire('click');
  const goTo = hash => { window.location.hash = hash; listeners.hashchange(); };
  return { node, select, requests, submit, api, goTo, openRecord: window.Knowledge.openRecord };
}
const tick = () => new Promise(resolve => setImmediate(resolve));

test('知识深链接在页面加载和来源切换时都打开对应记录', async () => {
  const page = setupPage('#knowledge/kernel/kernel-01');
  assert.deepEqual(page.requests.map(r => [r.type, r.id]), [['kernel', 'kernel-01']]);
  page.goTo('#knowledge/failure/failure-02');
  assert.deepEqual(page.requests.map(r => [r.type, r.id]), [['kernel', 'kernel-01'], ['failure', 'failure-02']]);
  page.requests[1].resolve({ id: 'failure-02', name: '失败记录' });
  page.requests[0].resolve({ id: 'kernel-01', name: '旧记录' });
  await tick();
  assert.equal(page.node('detail-fields').children[0].children[1].children[0].textContent, 'failure-02');
});

test('点击案例可打开对应知识类型，验证状态显示中文', async () => {
  const page = setupPage();
  await tick();
  const opened = page.openRecord('kernel', 'verified-kernel');
  const request = page.requests.at(-1);
  assert.equal(request.type, 'kernel');
  assert.equal(request.id, 'verified-kernel');
  request.resolve({ id: 'verified-kernel', name: '示例', validation_status: 'performance_verified' });
  await opened;
  const field = page.node('detail-fields').children.at(-1);
  assert.equal(field.children[0].textContent, '验证状态');
  assert.equal(field.children[1].children[0].textContent, '实测已验证');
});

test('加载另一条详情时立即隐藏旧详情并清除删除目标', async () => {
  const page = setupPage(); await tick();
  page.select(0); page.requests[0].resolve({ id: 'a', name: 'A' }); await tick();
  page.select(1);
  assert.equal(page.node('detail').classList.contains('hidden'), true);
  await page.node('delete').fire('click');
  assert.equal(page.requests.some(request => request.kind === 'delete'), false);
});

for (const action of ['record', 'type', 'create']) {
  test(`过期保存响应和 finally 不影响新会话：${action}`, async () => {
    const page = setupPage(); await tick();
    page.select(0); page.requests[0].resolve({ id: 'a', name: 'A' }); await tick();
    page.node('edit').fire('click'); const saving = page.node('form').fire('submit');
    const save = page.requests.find(request => request.kind === 'save');
    if (action === 'record') { page.select(1); page.requests.at(-1).resolve({ id: 'b', name: 'B' }); await tick(); page.node('edit').fire('click'); }
    if (action === 'type') { page.node('types').children[1].fire('click'); page.node('create').fire('click'); }
    if (action === 'create') page.node('create').fire('click');
    const secondSaving = page.node('form').fire('submit');
    const secondSave = page.requests.filter(request => request.kind === 'save').at(-1);
    assert.notEqual(secondSave, save);
    save.resolve({ id: 'a', name: 'stale' }); await saving;
    assert.equal(page.node('editor').classList.contains('hidden'), false);
    assert.equal(page.submit.disabled, true);
    secondSave.resolve({ id: 'new', name: 'new' }); await secondSaving;
  });
}

test('保存后列表刷新期间切换编辑器不会覆盖新会话', async () => {
  const page = setupPage(); await tick();
  page.node('create').fire('click'); const saving = page.node('form').fire('submit');
  const list = deferred(); page.api.list = () => list.promise;
  page.requests.find(request => request.kind === 'save').resolve({ id: 'a', name: 'A' }); await tick();
  page.node('create').fire('click'); page.node('form-message').textContent = '新会话';
  list.resolve({ items: [], total: 0, offset: 0, limit: 20 }); await saving;
  assert.equal(page.node('editor').classList.contains('hidden'), false);
  assert.equal(page.node('form-message').textContent, '新会话');
  assert.notEqual(page.node('message').textContent, '保存成功。');
});

test('过期保存失败不会污染新编辑器', async () => {
  const page = setupPage(); await tick();
  page.node('create').fire('click'); const saving = page.node('form').fire('submit');
  page.node('create').fire('click'); page.node('form-message').textContent = '新会话';
  page.requests.find(request => request.kind === 'save').reject(new Error('旧请求失败')); await saving;
  assert.equal(page.node('form-message').textContent, '新会话');
});

test('列表分页搜索与记录路径使用契约地址', async () => {
  const calls = [];
  const api = createApi('/api', async (url, options) => { calls.push([url, options]); return { ok: true, json: async () => ({ items: [], total: 0, limit: 20, offset: 20 }) }; });
  await api.list('operator', { keyword: 'a & b', limit: 20, offset: 20 });
  await api.get('hardware', 'a/b');
  assert.equal(calls[0][0], '/api/knowledge/operators?limit=20&offset=20&keyword=a+%26+b');
  assert.equal(calls[1][0], '/api/knowledge/hardware/a%2Fb');
});

test('PUT 保留局部更新及显式 null 并展示服务端错误', async () => {
  let request;
  const api = createApi('/api', async (url, options) => { request = [url, options]; return { ok: false, status: 409, json: async () => ({ detail: '存在关联' }) }; });
  await assert.rejects(api.update('kernel', '1', { framework: null }), /409.*存在关联/);
  assert.equal(request[1].method, 'PUT');
  assert.deepEqual(JSON.parse(request[1].body), { framework: null });
});

test('五类字段转换保留 JSON 类型、布尔值与 nullable', () => {
  assert.deepEqual(Object.keys(schemas), ['operator', 'kernel', 'hardware', 'experience', 'failure']);
  const data = parseFields('kernel', { name: 'k', operator_id: 'op', code: 'x', tags: '["a"]', supported_shapes: '[[1,2]]', launch_config: '{"n":4}', correctness_passed: 'false', framework: '' }, false);
  assert.deepEqual(data.tags, ['a']);
  assert.deepEqual(data.supported_shapes, [[1, 2]]);
  assert.deepEqual(data.launch_config, { n: 4 });
  assert.equal(data.correctness_passed, false);
  assert.equal(data.framework, null);
  assert.throws(() => parseFields('hardware', { name: 'h', vendor: 'v', model: 'm', memory_capacity_gb: '-1' }, false), /memory_capacity_gb/);
  assert.throws(() => parseFields('operator', { name: 'n', inputs: '[{"name":"x","shape":["bad"]}]' }, false), /inputs/);
});

test('编辑只提交改变的字段，包括显式清空', () => {
  assert.deepEqual(changedFields({ name: 'n', description: null, tags: ['a'] }, { name: 'n', description: 'old', tags: ['a'] }), { description: null });
});
