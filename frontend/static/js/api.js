async function getCsrf() {
  const res = await fetch('/api/auth/csrf', { credentials: 'same-origin' });
  const data = await res.json();
  return data.csrfToken;
}

async function api(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    headers['X-CSRFToken'] = await getCsrf();
  }
  const res = await fetch(path, {
    credentials: 'same-origin',
    ...options,
    method,
    headers,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const text = await res.text();
  let data;
  try { data = text ? JSON.parse(text) : null; } catch { data = { detail: text }; }
  if (!res.ok) {
    const msg = (data && (data.detail || data.message)) || `Error ${res.status}`;
    throw new Error(msg);
  }
  return data;
}

function money(v) {
  return '$' + Number(v || 0).toLocaleString('es-CO', { maximumFractionDigits: 2 });
}

function fmtQty(item) {
  if (item.tipo_venta === 'PESO' || item.unidad_medida === 'G' || item.unidad_medida === 'KG') {
    const g = Number(item.cantidad);
    if (item.unidad_medida === 'KG') return `${g} kg`;
    return g >= 1000 ? `${(g/1000).toFixed(3)} kg (${g} g)` : `${g} g`;
  }
  return `${Number(item.cantidad)} und`;
}
