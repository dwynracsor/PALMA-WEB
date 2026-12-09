let promociones = [];
let productos = [];

const TIPO_LABEL = {
  PORCENTAJE: 'Porcentaje',
  PRECIO_ESPECIAL: 'Precio especial',
};

document.addEventListener('DOMContentLoaded', async () => {
  try {
    await api('/api/auth/me');
  } catch {
    window.location.href = '/';
    return;
  }
  await Promise.all([cargarProductos(), cargarPromociones()]);
});

function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function fmtFecha(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('es-CO', {
    day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}

function toLocalInput(iso) {
  const d = iso ? new Date(iso) : new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function fromLocalInput(value) {
  return new Date(value).toISOString();
}

function estadoPromo(p) {
  if (!p.activa) return { texto: 'Inactiva', clase: 'bg-gray-100 text-gray-500' };
  if (p.vigente) return { texto: 'Vigente', clase: 'bg-green-100 text-green-700' };
  const ahora = new Date();
  if (new Date(p.fecha_inicio) > ahora) return { texto: 'Programada', clase: 'bg-blue-100 text-blue-700' };
  return { texto: 'Vencida', clase: 'bg-yellow-100 text-yellow-700' };
}

async function cargarProductos() {
  productos = await api('/api/productos');
  const select = document.getElementById('productoSelect');
  select.innerHTML = productos
    .map((p) => `<option value="${p.id}">${esc(p.nombre_producto)} · ${esc(p.sku_codigo_barras || 'sin SKU')}</option>`)
    .join('');
}

async function cargarPromociones() {
  try {
    promociones = await api('/api/promociones');
    render();
  } catch (e) {
    document.getElementById('tbody').innerHTML = `<tr><td colspan="7" class="px-5 py-10 text-center text-red-500 font-semibold">${esc(e.message)}</td></tr>`;
  }
}

function render() {
  const soloVigentes = document.getElementById('soloVigentes').checked;
  const visibles = soloVigentes ? promociones.filter((p) => p.vigente) : promociones;

  document.getElementById('statTotal').textContent = promociones.length;
  document.getElementById('statVigentes').textContent = promociones.filter((p) => p.vigente).length;
  document.getElementById('statInactivas').textContent = promociones.filter((p) => !p.activa).length;

  const tbody = document.getElementById('tbody');
  if (!visibles.length) {
    tbody.innerHTML = '<tr><td colspan="7" class="px-5 py-10 text-center text-gray-400 font-semibold">No hay promociones para mostrar.</td></tr>';
    return;
  }

  tbody.innerHTML = visibles.map((p) => {
    const estado = estadoPromo(p);
    const precioPromo = p.precio_promocional != null
      ? `<span class="font-black text-brand">${money(p.precio_promocional)}</span>`
      : '<span class="text-[11px] font-bold text-gray-400">Sin beneficio</span>';
    const desactivar = p.activa
      ? `<button onclick="desactivarPromocion(${p.id})" class="px-3 py-1.5 rounded-lg bg-red-50 text-red-500 text-[10px] font-black uppercase tracking-wider hover:bg-red-100 transition-colors">Desactivar</button>`
      : '';
    return `
      <tr class="border-t border-gray-50 hover:bg-gray-50/60">
        <td class="px-5 py-4">
          <div class="font-bold text-gray-800">${esc(p.nombre_producto)}</div>
          <div class="text-[10px] font-bold text-gray-400">${esc(p.sku_codigo_barras || 'Sin SKU')}</div>
        </td>
        <td class="px-5 py-4">
          <div class="font-semibold text-gray-700">${esc(p.descripcion)}</div>
          <div class="text-[10px] font-bold text-gray-400 uppercase tracking-wider">${esc(TIPO_LABEL[p.tipo] || p.tipo)}</div>
        </td>
        <td class="px-5 py-4 text-[11px] font-semibold text-gray-500">
          <div>${fmtFecha(p.fecha_inicio)}</div>
          <div class="text-gray-400">hasta ${fmtFecha(p.fecha_fin)}</div>
        </td>
        <td class="px-5 py-4 text-right text-gray-500 font-semibold">${money(p.precio_base)}</td>
        <td class="px-5 py-4 text-right">${precioPromo}</td>
        <td class="px-5 py-4 text-center">
          <span class="inline-flex px-2.5 py-1 rounded-full text-[10px] font-black uppercase tracking-wider ${estado.clase}">${estado.texto}</span>
        </td>
        <td class="px-5 py-4 text-right whitespace-nowrap">
          <button onclick="abrirModal(${p.id})" class="px-3 py-1.5 rounded-lg bg-brand-muted text-brand text-[10px] font-black uppercase tracking-wider hover:bg-brand hover:text-white transition-colors">Editar</button>
          ${desactivar}
        </td>
      </tr>`;
  }).join('');
}

function actualizarAyudaValor() {
  const tipo = document.getElementById('tipoSelect').value;
  document.getElementById('valorAyuda').textContent = tipo === 'PORCENTAJE'
    ? 'Porcentaje entre 1 y 99.'
    : 'Precio final menor que el precio de venta.';
}

function abrirModal(id = null) {
  const promo = id ? promociones.find((p) => p.id === id) : null;
  document.getElementById('modalTitle').textContent = promo ? 'Editar promoción' : 'Nueva promoción';
  document.getElementById('promoId').value = promo?.id || '';
  document.getElementById('productoSelect').value = promo?.id_producto || productos[0]?.id || '';
  document.getElementById('tipoSelect').value = promo?.tipo || 'PORCENTAJE';
  document.getElementById('valorInput').value = promo?.valor ?? '';
  document.getElementById('inicioInput').value = toLocalInput(promo?.fecha_inicio || new Date());
  const fin = promo?.fecha_fin ? new Date(promo.fecha_fin) : new Date(Date.now() + 7 * 24 * 60 * 60 * 1000);
  document.getElementById('finInput').value = toLocalInput(fin);
  document.getElementById('activaInput').checked = promo ? promo.activa : true;
  actualizarAyudaValor();
  const modal = document.getElementById('promoModal');
  modal.classList.remove('hidden');
  modal.classList.add('flex');
}

function cerrarModal() {
  const modal = document.getElementById('promoModal');
  modal.classList.add('hidden');
  modal.classList.remove('flex');
}

async function guardarPromocion(event) {
  event.preventDefault();
  const id = document.getElementById('promoId').value;
  const payload = {
    id_producto: Number(document.getElementById('productoSelect').value),
    tipo: document.getElementById('tipoSelect').value,
    valor: Number(document.getElementById('valorInput').value),
    fecha_inicio: fromLocalInput(document.getElementById('inicioInput').value),
    fecha_fin: fromLocalInput(document.getElementById('finInput').value),
    activa: document.getElementById('activaInput').checked,
  };
  try {
    if (id) await api(`/api/promociones/${id}`, { method: 'PUT', body: payload });
    else await api('/api/promociones', { method: 'POST', body: payload });
    cerrarModal();
    await cargarPromociones();
  } catch (e) {
    alert(e.message);
  }
}

async function desactivarPromocion(id) {
  if (!confirm('¿Desactivar esta promoción? Dejará de aplicarse de inmediato.')) return;
  try {
    await api(`/api/promociones/${id}/desactivar`, { method: 'POST' });
    await cargarPromociones();
  } catch (e) {
    alert(e.message);
  }
}
