let pedidos = [];
let pedidoActual = null;

const ESTADOS = {
  CREADO: { label: 'Creado', clase: 'bg-gray-100 text-gray-600' },
  PAGO_PENDIENTE: { label: 'Pago pendiente', clase: 'bg-yellow-100 text-yellow-700' },
  PAGADO: { label: 'Pagado', clase: 'bg-blue-100 text-blue-700' },
  EN_PREPARACION: { label: 'En preparación', clase: 'bg-indigo-100 text-indigo-700' },
  LISTO: { label: 'Listo', clase: 'bg-teal-100 text-teal-700' },
  ENTREGADO: { label: 'Entregado', clase: 'bg-green-100 text-green-700' },
  CANCELADO: { label: 'Cancelado', clase: 'bg-red-100 text-red-600' },
  VENCIDO: { label: 'Vencido', clase: 'bg-orange-100 text-orange-700' },
};

const TRANSICIONES = {
  CREADO: ['PAGO_PENDIENTE', 'PAGADO', 'CANCELADO'],
  PAGO_PENDIENTE: ['PAGADO', 'CANCELADO'],
  PAGADO: ['EN_PREPARACION', 'CANCELADO'],
  EN_PREPARACION: ['LISTO', 'CANCELADO'],
  LISTO: ['ENTREGADO', 'CANCELADO'],
  ENTREGADO: [],
  CANCELADO: [],
  VENCIDO: [],
};

document.addEventListener('DOMContentLoaded', async () => {
  try { await api('/api/auth/me'); } catch { window.location.href = '/'; return; }
  await cargarPedidos();
});

function esc(v) { return String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }
function fmtFecha(iso) { return iso ? new Date(iso).toLocaleString('es-CO', { day:'2-digit', month:'short', hour:'2-digit', minute:'2-digit' }) : '—'; }
function badge(estado) { const e = ESTADOS[estado] || { label: estado, clase: 'bg-gray-100 text-gray-500' }; return `<span class="px-2.5 py-1 rounded-full text-[10px] font-black uppercase tracking-wider ${e.clase}">${e.label}</span>`; }

async function cargarPedidos() {
  try {
    pedidos = await api('/api/pedidos');
    render();
    if (pedidoActual) {
      const actualizado = pedidos.find((p) => p.id === pedidoActual.id);
      if (actualizado) seleccionar(actualizado.id); else limpiarDetalle();
    }
  } catch (e) {
    document.getElementById('tbody').innerHTML = `<tr><td colspan="5" class="px-4 py-10 text-center text-red-500">${esc(e.message)}</td></tr>`;
  }
}

function render() {
  const q = (document.getElementById('q').value || '').toLowerCase().trim();
  const estado = document.getElementById('fEstado').value;
  const lista = pedidos.filter((p) => {
    if (estado && p.estado !== estado) return false;
    if (!q) return true;
    return [p.numero_pedido, p.cliente_nombre, p.cliente_telefono].some((v) => String(v || '').toLowerCase().includes(q));
  });
  const tbody = document.getElementById('tbody');
  if (!lista.length) { tbody.innerHTML = '<tr><td colspan="5" class="px-4 py-10 text-center text-gray-400">No hay pedidos.</td></tr>'; return; }
  tbody.innerHTML = lista.map((p) => `
    <tr onclick="seleccionar(${p.id})" class="border-t border-gray-50 hover:bg-brand-muted/30 cursor-pointer ${pedidoActual?.id === p.id ? 'bg-brand-muted/40' : ''}">
      <td class="px-4 py-3">
        <div class="font-bold text-gray-800">${esc(p.numero_pedido)}</div>
        <div class="text-[10px] font-bold text-gray-400">${fmtFecha(p.fecha_creacion)}</div>
      </td>
      <td class="px-4 py-3">
        <div class="font-semibold text-gray-700">${esc(p.cliente_nombre)}</div>
        <div class="text-[10px] text-gray-400 font-semibold">${esc(p.cliente_telefono)}</div>
      </td>
      <td class="px-4 py-3 text-xs font-semibold text-gray-500">${p.tipo_entrega === 'DOMICILIO' ? 'Domicilio' : 'Retiro'}</td>
      <td class="px-4 py-3 text-right font-black text-brand">${money(p.total)}</td>
      <td class="px-4 py-3 text-center">${badge(p.estado)}</td>
    </tr>`).join('');
}

function seleccionar(id) {
  const p = pedidos.find((x) => x.id === id);
  if (!p) return;
  pedidoActual = p;
  document.getElementById('detalleVacio').classList.add('hidden');
  document.getElementById('detalle').classList.remove('hidden');
  document.getElementById('dNumero').textContent = p.numero_pedido;
  document.getElementById('dCliente').textContent = p.cliente_nombre;
  document.getElementById('dContacto').textContent = [p.cliente_telefono, p.cliente_email].filter(Boolean).join(' · ');
  document.getElementById('dEstado').outerHTML = `<span id="dEstado">${badge(p.estado)}</span>`;
  document.getElementById('dEntrega').textContent = p.tipo_entrega === 'DOMICILIO' ? 'Domicilio' : 'Retiro en tienda';
  document.getElementById('dExpira').textContent = fmtFecha(p.reserva_expira_en);
  const dir = [p.cliente_direccion, p.cliente_notas, p.motivo_cancelacion ? `Motivo: ${p.motivo_cancelacion}` : ''].filter(Boolean).join(' · ');
  document.getElementById('dDireccion').textContent = dir;
  document.getElementById('dDireccionWrap').classList.toggle('hidden', !dir);
  document.getElementById('dTotal').textContent = money(p.total);
  document.getElementById('dItems').innerHTML = (p.items || []).map((i) => `
    <div class="flex justify-between gap-3 text-xs border-b border-gray-50 pb-2">
      <div>
        <div class="font-bold text-gray-700">${esc(i.nombre_producto)}</div>
        <div class="text-gray-400 font-semibold">${i.unidad_medida === 'G' ? `${Number(i.cantidad)} g` : `${Number(i.cantidad)} und`}${i.promocion ? ` · ${esc(i.promocion)}` : ''}</div>
      </div>
      <div class="text-right">
        <div class="font-black text-brand">${money(i.subtotal_linea)}</div>
        <div class="text-[10px] text-gray-400">${esc(i.reserva_estado || '')}</div>
      </div>
    </div>`).join('');

  const pago = p.ultimo_pago;
  const pagoEl = document.getElementById('dPagoEstado');
  if (pagoEl) {
    pagoEl.textContent = pago
      ? `Último: ${pago.estado} · ${pago.es_prueba ? 'SIMULADO' : 'REAL'} · ${pago.referencia} · ${fmtFecha(pago.fecha_creacion)}`
      : 'Sin pago registrado.';
  }

  const opciones = TRANSICIONES[p.estado] || [];
  const sel = document.getElementById('nuevoEstado');
  sel.innerHTML = opciones.length
    ? opciones.map((e) => `<option value="${e}">${ESTADOS[e].label}</option>`).join('')
    : '<option value="">Sin acciones</option>';
  sel.disabled = opciones.length === 0;
  document.getElementById('motivoEstado').value = '';
  document.getElementById('dAyuda').textContent = opciones.length
    ? 'El stock se descuenta al marcar ENTREGADO. Cancelar/vencer libera la reserva.'
    : 'Este pedido está en un estado final.';
  render();
}

function limpiarDetalle() {
  pedidoActual = null;
  document.getElementById('detalle').classList.add('hidden');
  document.getElementById('detalleVacio').classList.remove('hidden');
}

async function cambiarEstado() {
  if (!pedidoActual) return;
  const estado = document.getElementById('nuevoEstado').value;
  if (!estado) return;
  const motivo = document.getElementById('motivoEstado').value.trim();
  if (estado === 'CANCELADO' && !motivo && !confirm('¿Cancelar este pedido sin motivo?')) return;
  try {
    await api(`/api/pedidos/${pedidoActual.id}/estado`, { method: 'POST', body: { estado, motivo, observacion: motivo } });
    await cargarPedidos();
  } catch (e) {
    alert(e.message);
  }
}

async function simularPago(resultado) {
  if (!pedidoActual) return;
  if (!confirm(`¿Registrar pago SIMULADO como ${resultado}? No se procesa dinero real.`)) return;
  try {
    await api(`/api/pedidos/${pedidoActual.id}/pago-simulado`, { method: 'POST', body: { resultado } });
    await cargarPedidos();
  } catch (e) {
    alert(e.message);
  }
}
