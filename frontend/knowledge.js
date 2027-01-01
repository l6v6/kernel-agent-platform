(function () {
  const { schemas, parseFields, changedFields, createApi } = window.Knowledge;
  const api = createApi(window.location.port === '8765' ? 'http://127.0.0.1:8000/api' : '/api', window.fetch.bind(window));
  const $ = selector => document.querySelector(selector);
  const state = { type: 'operator', offset: 0, limit: 20, total: 0, keyword: '', selected: null, editing: false, listRequest: 0, detailRequest: 0, editSession: 0 };
  const message = (text, error = false) => { $('#knowledge-message').textContent = text; $('#knowledge-message').classList.toggle('error', error); };
  const element = (tag, text, className) => { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; if (className) node.className = className; return node; };
  const display = value => value === null || value === undefined ? '—' : typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value);
  const validationLabels = {
    unverified: '待验证', mock_verified: '模拟验证通过', correctness_verified: '正确性已验证', performance_verified: '实测已验证',
  };
  const stageLabels = {
    generation: '代码生成', compilation: '内核编译', execution: 'GPU 执行', correctness: '正确性检查',
    performance: '性能测量', other: '其他',
  };
  const readOnlyLabels = { id: '记录编号', validation_status: '验证状态', created_at: '创建时间', updated_at: '更新时间' };
  function displayField(key, value) {
    if (key === 'validation_status') return validationLabels[value] || '未知状态';
    if (key === 'failure_stage') return stageLabels[value] || display(value);
    if (key === 'correctness_passed') return value == null ? '尚未测试' : value ? '通过' : '未通过';
    if (key === 'resolved') return value ? '已解决' : '待解决';
    return display(value);
  }
  function hidePanels() { $('#knowledge-detail').classList.add('hidden'); $('#knowledge-editor').classList.add('hidden'); state.selected = null; state.detailRequest++; state.editSession++; }
  function renderTypes() {
    const container = $('#knowledge-types'); container.replaceChildren();
    for (const [type, schema] of Object.entries(schemas)) {
      const button = element('button', schema.label, type === state.type ? 'type-button active' : 'type-button'); button.type = 'button'; button.setAttribute('aria-pressed', String(type === state.type));
      button.addEventListener('click', () => { if (state.type === type) return; state.type = type; state.offset = 0; hidePanels(); renderTypes(); loadList(); }); container.append(button);
    }
  }
  async function loadList(isCurrent = () => true, reportStatus = true) {
    const request = ++state.listRequest; const type = state.type;
    if (reportStatus) message('正在加载知识列表……');
    $('#knowledge-list').replaceChildren(); $('#knowledge-prev').disabled = true; $('#knowledge-next').disabled = true;
    try {
      const data = await api.list(type, { limit: state.limit, offset: state.offset, keyword: state.keyword });
      if (request !== state.listRequest || !isCurrent()) return;
      state.total = data.total; state.offset = data.offset; state.limit = data.limit;
      const list = $('#knowledge-list'); list.replaceChildren();
      if (!data.items.length) list.append(element('p', '没有符合条件的知识记录。', 'empty-state'));
      for (const item of data.items) {
        const row = element('div', undefined, 'knowledge-row'); const content = element('div');
        const title = element('button', item.name, 'task-link'); title.type = 'button'; title.addEventListener('click', () => loadDetail(item.id)); content.append(title, element('p', item.description || '暂无描述', 'knowledge-description'));
        const meta = element('span', `编号 ${item.id} · ${displayField('validation_status', item.validation_status)}`, 'knowledge-meta'); row.append(content, meta); list.append(row);
      }
      $('#knowledge-page').textContent = `第 ${Math.floor(data.offset / data.limit) + 1} 页 · 共 ${data.total} 条`;
      $('#knowledge-prev').disabled = data.offset <= 0; $('#knowledge-next').disabled = data.offset + data.limit >= data.total;
      if (reportStatus) message('');
    } catch (error) { if (request === state.listRequest && isCurrent()) { $('#knowledge-page').textContent = ''; if (reportStatus) message(`加载失败：${error.message}。请检查后端服务后重试。`, true); } }
  }
  async function loadDetail(id) {
    hidePanels(); const request = ++state.detailRequest; const type = state.type; message('正在加载详情……');
    try { const record = await api.get(type, id); if (request !== state.detailRequest) return; state.selected = record; $('#knowledge-editor').classList.add('hidden'); renderDetail(record); message(''); }
    catch (error) { if (request === state.detailRequest) message(`获取详情失败：${error.message}`, true); }
  }
  const openRecord = window.Knowledge.openRecord = async (type, id) => {
    if (!Object.hasOwn(schemas, type)) return;
    state.type = type; state.offset = 0; state.keyword = '';
    $('#knowledge-search input').value = '';
    renderTypes();
    $('#knowledge').scrollIntoView({ behavior: 'instant', block: 'start' });
    loadList(() => true, false);
    await loadDetail(id);
    if (state.type === type && state.selected?.id === id) {
      $('#knowledge-detail').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };
  function openLinkedRecord() {
    const parts = (window.location.hash || '').split('/');
    if (parts.length !== 3 || parts[0] !== '#knowledge') return false;
    try {
      const [type, id] = parts.slice(1).map(decodeURIComponent);
      if (!id || !Object.hasOwn(schemas, type)) return false;
      openRecord(type, id);
      return true;
    } catch (error) {
      if (!(error instanceof URIError)) throw error;
      return false;
    }
  }
  window.addEventListener?.('hashchange', openLinkedRecord);
  document.querySelector('#knowledge-references').addEventListener('click', (event) => {
    const link = event.target.closest('a[href]');
    if (link && link.hash === window.location.hash && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      openLinkedRecord();
    }
  });
  function renderDetail(record) {
    const fields = $('#knowledge-detail-fields'); fields.replaceChildren();
    for (const [key, value] of Object.entries(record)) { const row = element('div'); row.append(element('dt', schemas[state.type].fields[key]?.[0] || readOnlyLabels[key] || key)); const dd = element('dd'); const pre = element('pre', displayField(key, value)); dd.append(pre); row.append(dd); fields.append(row); }
    $('#knowledge-detail').classList.remove('hidden');
  }
  function openEditor(record = null) {
    state.editSession++; $('#knowledge-form').querySelector('[type=submit]').disabled = false;
    state.editing = Boolean(record); const fields = $('#knowledge-fields'); fields.replaceChildren();
    $('#knowledge-editor-title').textContent = record ? '编辑知识' : `新增${schemas[state.type].label}`; $('#knowledge-form-message').textContent = '';
    for (const [key, [label, kind, fallback]] of Object.entries(schemas[state.type].fields)) {
      const wrapper = element('label'); wrapper.append(document.createTextNode(`${label}${kind === 'required' ? ' *' : ''}`));
      let input;
      if (['stage', 'boolean', 'nullableBoolean'].includes(kind)) {
        input = element('select'); const choices = kind === 'stage' ? ['generation','compilation','execution','correctness','performance','other'] : kind === 'boolean' ? ['false','true'] : ['', 'true', 'false'];
        for (const choice of choices) {
          const text = kind === 'stage' ? stageLabels[choice] : choice === '' ? '尚未测试'
            : key === 'resolved' ? (choice === 'true' ? '已解决' : '待解决')
            : (choice === 'true' ? '通过' : '未通过');
          const option = element('option', text); option.value = choice; input.append(option);
        }
      } else { input = element(['strings','tensors','shapes','object'].includes(kind) || ['code','description','formula','reference_implementation','conclusion','error_message','evidence','possible_cause','resolution'].includes(key) ? 'textarea' : 'input'); if (input.tagName === 'TEXTAREA') input.rows = ['code','reference_implementation'].includes(key) ? 5 : 2; }
      input.name = key; if (kind === 'required') input.required = true;
      const value = record ? record[key] : fallback; input.value = value === undefined || value === null ? '' : typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value);
      wrapper.append(input); fields.append(wrapper);
    }
    $('#knowledge-editor').classList.remove('hidden'); $('#knowledge-editor').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  $('#knowledge-search').addEventListener('submit', event => { event.preventDefault(); state.keyword = event.currentTarget.elements.keyword.value.trim(); state.offset = 0; hidePanels(); loadList(); });
  $('#knowledge-create').addEventListener('click', () => { hidePanels(); openEditor(); });
  $('#knowledge-edit').addEventListener('click', () => { if (state.selected) openEditor(state.selected); });
  $('#knowledge-cancel').addEventListener('click', () => { state.editSession++; $('#knowledge-editor').classList.add('hidden'); });
  $('#knowledge-prev').addEventListener('click', () => { state.offset = Math.max(0, state.offset - state.limit); hidePanels(); loadList(); });
  $('#knowledge-next').addEventListener('click', () => { if (state.offset + state.limit < state.total) { state.offset += state.limit; hidePanels(); loadList(); } });
  $('#knowledge-delete').addEventListener('click', async () => {
    const record = state.selected; const type = state.type; if (!record || !window.confirm(`确定删除“${record.name}”吗？`)) return;
    const button = $('#knowledge-delete'); button.disabled = true;
    try { await api.delete(type, record.id); if (type !== state.type) return; hidePanels(); if (state.offset > 0 && state.offset >= state.total - 1) state.offset = Math.max(0, state.offset - state.limit); await loadList(); message('删除成功。'); } catch (error) { message(`删除失败：${error.message}`, true); } finally { button.disabled = false; }
  });
  $('#knowledge-form').addEventListener('submit', async event => {
    event.preventDefault(); const form = event.currentTarget; const submit = form.querySelector('[type=submit]'); const type = state.type; const record = state.selected; const session = state.editSession;
    try {
      const values = Object.fromEntries(new FormData(form).entries()); const parsed = parseFields(type, values, state.editing); const data = state.editing ? changedFields(parsed, record) : parsed;
      if (state.editing && !Object.keys(data).length) { $('#knowledge-form-message').textContent = '没有需要保存的修改。'; return; }
      submit.disabled = true; $('#knowledge-form-message').textContent = '';
      const saved = state.editing ? await api.update(type, record.id, data) : await api.create(type, data);
      if (session !== state.editSession) return; state.offset = 0; await loadList(() => session === state.editSession); if (session !== state.editSession) return; state.selected = saved; $('#knowledge-editor').classList.add('hidden'); renderDetail(saved); message('保存成功。');
    } catch (error) { if (session === state.editSession) $('#knowledge-form-message').textContent = `保存失败：${error.message}`; } finally { if (session === state.editSession) submit.disabled = false; }
  });
  if (!openLinkedRecord()) { renderTypes(); loadList(); }
})();
