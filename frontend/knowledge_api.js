/* Knowledge API and contract-driven form helpers. */
(function (root) {
  const common = {
    name: ['名称', 'required'], description: ['描述', 'nullable'], tags: ['标签', 'strings', '[]'], source: ['来源', 'nullable']
  };
  const schemas = {
    operator: { label: '算子知识', path: 'operators', fields: { ...common, category: ['类别', 'text', 'general'], formula: ['公式', 'nullable'], inputs: ['输入张量', 'tensors', '[]'], outputs: ['输出张量', 'tensors', '[]'], supported_dtypes: ['支持的数据类型', 'strings', '["float32"]'], reference_implementation: ['参考实现', 'nullable'] } },
    kernel: { label: 'Kernel 知识', path: 'kernels', fields: { ...common, operator_id: ['算子 ID', 'required'], language: ['语言', 'required', 'triton'], code: ['源代码', 'required'], framework: ['框架', 'nullable'], supported_dtypes: ['支持的数据类型', 'strings', '["float32"]'], supported_shapes: ['支持的形状', 'shapes', '[]'], launch_config: ['启动配置', 'object', '{}'], hardware_ids: ['硬件 ID', 'strings', '[]'], correctness_passed: ['正确性验证', 'nullableBoolean'], performance_metrics: ['性能指标', 'object', '{}'] } },
    hardware: { label: '硬件知识', path: 'hardware', fields: { ...common, vendor: ['厂商', 'required'], model: ['型号', 'required'], device_type: ['设备类型', 'text', 'GPU'], architecture: ['架构', 'nullable'], memory_capacity_gb: ['内存容量 (GB)', 'number'], compute_capability: ['计算能力', 'nullable'], software_stack: ['软件环境', 'object', '{}'], specification_source: ['规格来源', 'nullable'] } },
    experience: { label: '优化经验', path: 'experiences', fields: { ...common, operator_id: ['算子 ID', 'required'], kernel_id: ['Kernel ID', 'nullable'], hardware_id: ['硬件 ID', 'nullable'], optimization_method: ['优化方法', 'required'], conditions: ['适用条件', 'object', '{}'], before_metrics: ['优化前指标', 'object', '{}'], after_metrics: ['优化后指标', 'object', '{}'], conclusion: ['结论', 'required'], evidence: ['依据', 'nullable'] } },
    failure: { label: '失败案例', path: 'failures', fields: { ...common, operator_id: ['算子 ID', 'nullable'], kernel_id: ['Kernel ID', 'nullable'], hardware_id: ['硬件 ID', 'nullable'], failure_stage: ['失败阶段', 'stage', 'other'], error_code: ['错误代码', 'nullable'], error_message: ['错误信息', 'required'], context: ['上下文', 'object', '{}'], possible_cause: ['可能原因', 'nullable'], resolution: ['解决方法', 'nullable'], resolved: ['已解决', 'boolean', 'false'] } }
  };
  function parseFields(type, values, partial) {
    const result = {};
    for (const [key, [, kind, fallback]] of Object.entries(schemas[type].fields)) {
      if (!(key in values)) continue;
      const raw = values[key];
      if (raw === '' && fallback !== undefined && !partial) { result[key] = JSON.parse(['strings','shapes','tensors','object','boolean'].includes(kind) ? fallback : JSON.stringify(fallback)); continue; }
      if (kind === 'nullable') { result[key] = raw === '' ? null : raw; continue; }
      if (kind === 'nullableBoolean') { if (!['', 'true', 'false'].includes(raw)) throw new Error(`${key} 必须为 true、false 或空`); result[key] = raw === '' ? null : raw === 'true'; continue; }
      if (kind === 'boolean') { if (!['true', 'false'].includes(raw)) throw new Error(`${key} 必须为布尔值`); result[key] = raw === 'true'; continue; }
      if (kind === 'number') { const n = Number(raw); if (raw !== '' && (!Number.isFinite(n) || n <= 0)) throw new Error(`${key} 必须大于 0`); result[key] = raw === '' ? null : n; continue; }
      if (['strings', 'tensors', 'shapes', 'object'].includes(kind)) {
        let value; try { value = JSON.parse(raw); } catch { throw new Error(`${key} 必须是有效 JSON`); }
        const ints = a => Array.isArray(a) && a.every(Number.isInteger);
        const valid = kind === 'object' ? value !== null && typeof value === 'object' && !Array.isArray(value) : Array.isArray(value) && (kind === 'strings' ? value.every(v => typeof v === 'string') : kind === 'shapes' ? value.every(ints) : value.every(v => v && typeof v === 'object' && !Array.isArray(v) && typeof v.name === 'string' && v.name.length > 0 && (v.shape === undefined || ints(v.shape)) && (v.dtype === undefined || typeof v.dtype === 'string' && v.dtype.length > 0)));
        if (!valid) throw new Error(`${key} 的 JSON 类型不符合契约`);
        result[key] = value; continue;
      }
      if (kind === 'required' && !raw.length) throw new Error(`${key} 不能为空`);
      if (kind === 'stage' && !['generation','compilation','execution','correctness','performance','other'].includes(raw)) throw new Error(`${key} 不是有效阶段`);
      result[key] = raw;
    }
    return result;
  }
  function changedFields(current, original) { return Object.fromEntries(Object.entries(current).filter(([key, value]) => JSON.stringify(value) !== JSON.stringify(original[key]))); }
  function createApi(base, fetcher) {
    async function request(type, id, options = {}, query = '') {
      const path = `${base}/knowledge/${schemas[type].path}${id === undefined ? '' : '/' + encodeURIComponent(id)}${query}`;
      let response; try { response = await fetcher(path, options); } catch (e) { throw new Error(`网络请求失败：${e.message}`); }
      const data = await response.json().catch(() => ({}));
      if (!response.ok) { const detail = data.detail ?? data.message ?? '请求失败'; throw new Error(`HTTP ${response.status}：${typeof detail === 'string' ? detail : JSON.stringify(detail)}`); }
      return data;
    }
    const body = (method, data) => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
    return {
      list: (type, { limit = 20, offset = 0, keyword = '' } = {}) => { const q = new URLSearchParams({ limit, offset }); if (keyword) q.set('keyword', keyword); return request(type, undefined, {}, '?' + q); },
      get: (type, id) => request(type, id), create: (type, data) => request(type, undefined, body('POST', data)),
      update: (type, id, data) => request(type, id, body('PUT', data)), delete: (type, id) => request(type, id, { method: 'DELETE' })
    };
  }
  const exported = { schemas, parseFields, changedFields, createApi };
  if (typeof module !== 'undefined' && module.exports) module.exports = exported;
  else root.Knowledge = exported;
})(typeof window !== 'undefined' ? window : globalThis);
