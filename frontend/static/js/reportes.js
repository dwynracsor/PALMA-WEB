document.addEventListener('DOMContentLoaded', async () => {
  try { await api('/api/auth/me'); } catch { window.location.href = '/'; return; }
  await cargarTodo();
});

function esc(v) { return String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }
function fmtFecha(iso) { return iso ? new Date(iso).toLocaleString('es-CO', { day:'2-digit', month:'short', hour:'2-digit', minute:'2-digit' }) : '—'; }
function pill(text, cls) { return `<span class="px-2.5 py-1 rounded-full text-[10px] font-black uppercase tracking-wider ${cls}">${esc(text)}</span>`; }

function filtrosFecha() {
  const desde = document.getElementById('fDesde').value;
  const hasta = document.getElementById('fHasta').value;
  const p = new URLSearchParams();
  if (desde) p.set('desde', desde);
  if (hasta) p.set('hasta', hasta);
  return p.toString();
}

async function cargarTodo() {
  await Promise.all([cargarVentas(), cargarInventario(), cargarMermas(), cargarPedidos()]);
}

async function cargarVentas() {
  try {
    const q = filtrosFecha();
    const data = await api(`/api/reportes/ventas${q ? `?${q}` : ''}`);
    document.getElementById('vCount').textContent = `${data.resumen.cantidad_facturas} facturas`;
    document.getElementById('vTotal').textContent = money(data.resumen.total_ventas);
    document.getElementById('vSubtotal').textContent = money(data.resumen.subtotal);
    document.getElementById('vDescuentos').textContent = money(data.resumen.descuentos);
    document.getElementById('vTicket').textContent = money(data.resumen.ticket_promedio);
    document.getElementById('vMetodos').innerHTML = (data.por_metodo || []).map((m) =>
      pill(`${m.metodo_pago}: ${m.cantidad} · ${money(m.total)}`, 'bg-brand-muted text-brand')
    ).join('') || '<span class="text-gray-400">Sin ventas en el rango.</span>';
    const rows = data.ultimas_ventas || [];
    document.getElementById('vTabla').innerHTML = rows.length ? rows.map((v) => `
      <tr class="border-b border-gray-50">
        <td class="py-2 pr-2 font-bold text-gray-700">${esc(v.numero_factura)}</td>
        <td class="py-2 pr-2 text-gray-500">${fmtFecha(v.fecha_factura)}</td>
        <td class="py-2 pr-2 text-gray-500">${esc(v.metodo_pago)}</td>
        <td class="py-2 text-right font-black text-brand">${money(v.total)}</td>
      </tr>`).join('') : '<tr><td colspan="4" class="py-6 text-center text-gray-400">Sin ventas.</td></tr>';
  } catch (e) {
    document.getElementById('vTabla').innerHTML = `<tr><td colspan="4" class="py-6 text-center text-red-500">${esc(e.message)}</td></tr>`;
  }
}

async function cargarInventario() {
  try {
    const alerta = document.getElementById('fAlerta').value;
    const data = await api(`/api/reportes/inventario${alerta ? `?alerta=${encodeURIComponent(alerta)}` : ''}`);
    document.getElementById('iValor').textContent = money(data.resumen.valor_estimado_total);
    document.getElementById('iProductos').textContent = data.resumen.productos;
    document.getElementById('iSin').textContent = data.resumen.sin_stock;
    document.getElementById('iBajo').textContent = data.resumen.bajo_stock;
    const rows = data.items || [];
    const cls = { SIN_STOCK: 'bg-red-100 text-red-600', BAJO_STOCK: 'bg-yellow-100 text-yellow-700', OK: 'bg-green-100 text-green-700' };
    document.getElementById('iTabla').innerHTML = rows.length ? rows.map((i) => `
      <tr class="border-b border-gray-50">
        <td class="py-2 pr-2 font-semibold text-gray-700">${esc(i.nombre_producto)}<div class="text-[10px] text-gray-400">${esc(i.categoria)}</div></td>
        <td class="py-2 pr-2 text-gray-600">${i.stock_disponible}</td>
        <td class="py-2 pr-2 text-gray-400">${i.stock_minimo}</td>
        <td class="py-2 pr-2">${pill(i.alerta.replace('_',' '), cls[i.alerta] || 'bg-gray-100 text-gray-500')}</td>
        <td class="py-2 text-right font-bold text-gray-700">${money(i.valor_estimado)}</td>
      </tr>`).join('') : '<tr><td colspan="5" class="py-6 text-center text-gray-400">Sin productos.</td></tr>';
  } catch (e) {
    document.getElementById('iTabla').innerHTML = `<tr><td colspan="5" class="py-6 text-center text-red-500">${esc(e.message)}</td></tr>`;
  }
}

async function cargarMermas() {
  try {
    const p = new URLSearchParams(filtrosFecha());
    const estado = document.getElementById('fMermaEstado').value;
    const motivo = document.getElementById('fMermaMotivo').value;
    if (estado) p.set('estado', estado);
    if (motivo) p.set('motivo', motivo);
    const qs = p.toString();
    const data = await api(`/api/reportes/mermas${qs ? `?${qs}` : ''}`);
    const estados = Object.entries(data.resumen.por_estado || {}).map(([k,v]) => `${k}: ${v}`).join(' · ') || 'sin datos';
    document.getElementById('mResumen').textContent = `Total: ${data.resumen.total} · ${estados}`;
    const cls = { PENDIENTE: 'bg-yellow-100 text-yellow-700', APROBADA: 'bg-green-100 text-green-700', RECHAZADA: 'bg-red-100 text-red-600' };
    const rows = data.items || [];
    document.getElementById('mTabla').innerHTML = rows.length ? rows.map((m) => `
      <tr class="border-b border-gray-50">
        <td class="py-2 pr-2 text-gray-500">${fmtFecha(m.fecha_solicitud)}</td>
        <td class="py-2 pr-2 font-semibold text-gray-700">${esc(m.producto)}</td>
        <td class="py-2 pr-2 text-gray-600">${m.cantidad} ${esc(m.unidad_medida)}</td>
        <td class="py-2 pr-2 text-gray-500">${esc(m.motivo)}</td>
        <td class="py-2">${pill(m.estado, cls[m.estado] || 'bg-gray-100 text-gray-500')}</td>
      </tr>`).join('') : '<tr><td colspan="5" class="py-6 text-center text-gray-400">Sin mermas.</td></tr>';
  } catch (e) {
    document.getElementById('mTabla').innerHTML = `<tr><td colspan="5" class="py-6 text-center text-red-500">${esc(e.message)}</td></tr>`;
  }
}

async function cargarPedidos() {
  try {
    const p = new URLSearchParams(filtrosFecha());
    const estado = document.getElementById('fPedidoEstado').value;
    if (estado) p.set('estado', estado);
    const qs = p.toString();
    const data = await api(`/api/reportes/pedidos${qs ? `?${qs}` : ''}`);
    document.getElementById('pCount').textContent = data.resumen.cantidad_pedidos;
    document.getElementById('pTotal').textContent = money(data.resumen.total_pedidos);
    document.getElementById('pEstados').innerHTML = (data.resumen.por_estado || []).map((e) =>
      pill(`${e.estado}: ${e.cantidad}`, 'bg-gray-100 text-gray-600')
    ).join('') || '<span class="text-gray-400">Sin pedidos.</span>';
    const cls = { ENTREGADO:'bg-green-100 text-green-700', PAGADO:'bg-blue-100 text-blue-700', CANCELADO:'bg-red-100 text-red-600', VENCIDO:'bg-orange-100 text-orange-700', CREADO:'bg-gray-100 text-gray-600', PAGO_PENDIENTE:'bg-yellow-100 text-yellow-700', EN_PREPARACION:'bg-indigo-100 text-indigo-700', LISTO:'bg-teal-100 text-teal-700' };
    const rows = data.items || [];
    document.getElementById('pTabla').innerHTML = rows.length ? rows.map((p) => `
      <tr class="border-b border-gray-50">
        <td class="py-2 pr-2 font-bold text-gray-700">${esc(p.numero_pedido)}</td>
        <td class="py-2 pr-2 text-gray-500">${fmtFecha(p.fecha_creacion)}</td>
        <td class="py-2 pr-2 text-gray-600">${esc(p.cliente_nombre)}</td>
        <td class="py-2 pr-2">${pill(p.estado, cls[p.estado] || 'bg-gray-100 text-gray-500')}</td>
        <td class="py-2 text-right font-black text-brand">${money(p.total)}</td>
      </tr>`).join('') : '<tr><td colspan="5" class="py-6 text-center text-gray-400">Sin pedidos.</td></tr>';
  } catch (e) {
    document.getElementById('pTabla').innerHTML = `<tr><td colspan="5" class="py-6 text-center text-red-500">${esc(e.message)}</td></tr>`;
  }
}
