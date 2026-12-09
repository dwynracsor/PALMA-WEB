let productos = [];
let categorias = [];
let carrito = [];
let productoPesoActual = null;
let usuarioActual = null;
let cajaActual = null;
let ultimaVenta = null;
let idempotencyKey = null;

function nuevaClaveIdempotencia() {
  idempotencyKey = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
}

document.addEventListener('DOMContentLoaded', async () => {
  document.getElementById('barcodeInput').addEventListener('keydown', async (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      await agregarPorBarcode(e.target.value.trim());
      e.target.value = '';
    }
  });
  document.getElementById('pesoInput').addEventListener('input', actualizarPreviewPeso);
  document.getElementById('pesoUnidad').addEventListener('change', actualizarPreviewPeso);

  try {
    usuarioActual = await api('/api/auth/me');
    document.getElementById('userName').textContent = usuarioActual.nombre_completo;
  } catch (e) {
    window.location.href = '/';
    return;
  }

  await refrescarCaja();
  await cargarCategorias();
  await cargarProductos();
  renderCarrito();
});

async function refrescarCaja() {
  try {
    cajaActual = await api('/api/caja/actual');
  } catch { cajaActual = null; }
  const el = document.getElementById('cajaEstado');
  const btn = document.getElementById('btnAbrirCaja');
  if (cajaActual) {
    el.textContent = `Caja ABIERTA #${cajaActual.id} · ${cajaActual.empleado}`;
    el.className = 'text-[10px] text-green-700 font-semibold';
    btn.textContent = 'Caja abierta';
    btn.disabled = true;
    btn.classList.add('opacity-50');
  } else {
    el.textContent = 'Caja cerrada: abre caja para facturar';
    el.className = 'text-[10px] text-red-500 font-semibold';
    btn.textContent = 'Abrir caja';
    btn.disabled = false;
    btn.classList.remove('opacity-50');
  }
}

async function abrirCaja() {
  const monto = prompt('Monto inicial en caja:', '0');
  if (monto === null) return;
  try {
    await api('/api/caja/abrir', { method: 'POST', body: { monto_inicial: Number(monto || 0) } });
    await refrescarCaja();
  } catch (e) { alert(e.message); }
}

async function cerrarCaja() {
  if (!cajaActual) return alert('No hay caja abierta.');
  const monto = prompt('Monto final real contado en caja:', '0');
  if (monto === null) return;
  try {
    await api('/api/caja/cerrar', { method: 'POST', body: { monto_final_real: Number(monto || 0), observacion: '' } });
    alert('Caja cerrada correctamente.');
    await refrescarCaja();
  } catch (e) { alert(e.message); }
}

async function cargarCategorias() {
  categorias = await api('/api/categorias');
  const cont = document.getElementById('categoryChips');
  cont.innerHTML = `<button onclick="filtrarCategoria(null)" data-cat="" class="chip-cat px-3 py-1.5 rounded-full text-xs font-bold bg-brand text-white">Todas</button>`;
  categorias.forEach(c => {
    cont.innerHTML += `<button onclick="filtrarCategoria(${c.id})" data-cat="${c.id}" class="chip-cat px-3 py-1.5 rounded-full text-xs font-bold bg-white border border-gray-200 text-gray-500">${c.nombre_categoria}</button>`;
  });
}

let categoriaSeleccionada = null;
function filtrarCategoria(id) {
  categoriaSeleccionada = id;
  document.querySelectorAll('.chip-cat').forEach(btn => {
    const active = String(btn.dataset.cat) === String(id ?? '');
    btn.className = active
      ? 'chip-cat px-3 py-1.5 rounded-full text-xs font-bold bg-brand text-white'
      : 'chip-cat px-3 py-1.5 rounded-full text-xs font-bold bg-white border border-gray-200 text-gray-500';
  });
  renderCatalogo();
}

async function cargarProductos() {
  productos = await api('/api/productos');
  renderCatalogo();
}

function filtrarProductos() { renderCatalogo(); }

function getProductosFiltrados() {
  const q = document.getElementById('searchInput').value.trim().toLowerCase();
  return productos.filter(p => {
    if (categoriaSeleccionada && p.id_categoria !== categoriaSeleccionada) return false;
    if (!q) return true;
    return (p.nombre_producto || '').toLowerCase().includes(q) || (p.sku_codigo_barras || '').toLowerCase().includes(q);
  });
}

function renderCatalogo() {
  const cont = document.getElementById('catalogo');
  const items = getProductosFiltrados();
  document.getElementById('productosCount').textContent = `${items.length} productos`;
  cont.innerHTML = items.map(p => {
    const badge = p.alerta === 'SIN_STOCK' ? 'bg-red-100 text-red-600' : (p.alerta === 'BAJO_STOCK' ? 'bg-yellow-100 text-yellow-700' : 'bg-green-100 text-green-700');
    const precioVigente = Number(p.precio_vigente ?? p.precio_venta);
    const precioLabel = p.tipo_venta === 'PESO' ? `${money(precioVigente)}/kg` : `${money(precioVigente)}/und`;
    const precioBase = precioVigente < Number(p.precio_venta)
      ? `<div class="text-[10px] text-gray-400 line-through">${money(p.precio_venta)}${p.tipo_venta === 'PESO' ? '/kg' : '/und'}</div>`
      : '';
    const promoBadge = p.promocion
      ? `<span class="inline-block mt-1 px-2 py-0.5 rounded-full bg-yellow-100 text-yellow-700 text-[9px] font-black uppercase tracking-wider">${p.promocion}</span>`
      : '';
    const stockLabel = p.tipo_venta === 'PESO' ? `${Number(p.stock_actual)} g` : `${Number(p.stock_actual)} und`;
    return `
      <button onclick='seleccionarProducto(${JSON.stringify(p.id)})' class="w-full text-left p-3 rounded-xl border border-gray-100 hover:border-brand-border hover:bg-brand-muted/40 transition">
        <div class="flex justify-between gap-2">
          <div>
            <div class="font-bold text-gray-800 text-sm">${p.nombre_producto}</div>
            <div class="text-[10px] text-gray-400">${p.sku_codigo_barras || 'Sin SKU'} · ${p.tipo_venta === 'PESO' ? 'Por peso' : 'Por unidad'}</div>
            ${promoBadge}
          </div>
          <div class="text-right">
            ${precioBase}
            <div class="font-black text-brand text-sm">${precioLabel}</div>
            <span class="inline-block mt-1 px-2 py-0.5 rounded-full text-[10px] font-bold ${badge}">${stockLabel}</span>
          </div>
        </div>
      </button>`;
  }).join('') || '<div class="text-sm text-gray-400 p-4 text-center">No hay productos.</div>';
}

function seleccionarProducto(id) {
  const p = productos.find(x => x.id === id);
  if (!p) return;
  if (p.tipo_venta === 'PESO') abrirModalPeso(p);
  else agregarUnidad(p, 1);
}

async function agregarPorBarcode(code) {
  if (!code) return;
  try {
    const p = await api(`/api/productos/barcode/${encodeURIComponent(code)}`);
    // refresca en memoria
    const idx = productos.findIndex(x => x.id === p.id);
    if (idx >= 0) productos[idx] = p; else productos.push(p);
    if (p.tipo_venta === 'PESO') abrirModalPeso(p);
    else agregarUnidad(p, 1);
    renderCatalogo();
  } catch (e) {
    alert(e.message);
  }
}

function agregarUnidad(p, cantidad) {
  idempotencyKey = null;
  const precio = Number(p.precio_vigente ?? p.precio_venta);
  const existente = carrito.find(l => l.id_producto === p.id && l.tipo_venta === 'UNIDAD');
  if (existente) {
    existente.cantidad = Number(existente.cantidad) + Number(cantidad);
    existente.subtotal = existente.cantidad * Number(existente.precio_unitario);
  } else {
    carrito.push({
      id_producto: p.id,
      nombre_producto: p.nombre_producto,
      tipo_venta: 'UNIDAD',
      unidad_medida: 'UND',
      cantidad: Number(cantidad),
      precio_unitario: precio,
      precio_base: Number(p.precio_venta),
      promocion: p.promocion || null,
      subtotal: precio * Number(cantidad),
    });
  }
  renderCarrito();
}

function abrirModalPeso(p) {
  productoPesoActual = p;
  const precio = Number(p.precio_vigente ?? p.precio_venta);
  const promo = p.promocion
    ? ` Promo: ${p.promocion} (antes ${money(p.precio_venta)}/kg).`
    : '';
  document.getElementById('pesoModalTitle').textContent = `Pesar: ${p.nombre_producto}`;
  document.getElementById('pesoModalInfo').textContent = `Precio: ${money(precio)} por kg.${promo} Stock: ${Number(p.stock_actual)} g.`;
  document.getElementById('pesoInput').value = '';
  document.getElementById('pesoUnidad').value = 'G';
  document.getElementById('pesoPreview').textContent = '';
  const modal = document.getElementById('pesoModal');
  modal.classList.remove('hidden'); modal.classList.add('flex');
  setTimeout(() => document.getElementById('pesoInput').focus(), 50);
}

function cerrarModalPeso() {
  productoPesoActual = null;
  const modal = document.getElementById('pesoModal');
  modal.classList.add('hidden'); modal.classList.remove('flex');
}

function actualizarPreviewPeso() {
  if (!productoPesoActual) return;
  const val = Number(document.getElementById('pesoInput').value || 0);
  const unidad = document.getElementById('pesoUnidad').value;
  const gramos = unidad === 'KG' ? val * 1000 : val;
  const precio = Number(productoPesoActual.precio_vigente ?? productoPesoActual.precio_venta);
  const subtotal = (precio * (gramos / 1000));
  document.getElementById('pesoPreview').textContent = gramos > 0 ? `${gramos} g = ${(gramos/1000).toFixed(3)} kg · Subtotal: ${money(subtotal)}` : '';
}

function confirmarPeso() {
  if (!productoPesoActual) return;
  idempotencyKey = null;
  const val = Number(document.getElementById('pesoInput').value || 0);
  const unidad = document.getElementById('pesoUnidad').value;
  const gramos = unidad === 'KG' ? val * 1000 : val;
  if (gramos <= 0) return alert('Ingresa un peso válido.');
  const precio = Number(productoPesoActual.precio_vigente ?? productoPesoActual.precio_venta);
  const subtotal = Number((precio * (gramos / 1000)).toFixed(2));
  carrito.push({
    id_producto: productoPesoActual.id,
    nombre_producto: productoPesoActual.nombre_producto,
    tipo_venta: 'PESO',
    unidad_medida: 'G',
    cantidad: gramos,
    precio_unitario: precio,
    precio_base: Number(productoPesoActual.precio_venta),
    promocion: productoPesoActual.promocion || null,
    subtotal,
  });
  cerrarModalPeso();
  renderCarrito();
}

function renderCarrito() {
  const tbody = document.getElementById('tablaBody');
  if (carrito.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="py-8 text-center text-gray-300 text-sm">Carrito vacío. Escanea o selecciona un producto.</td></tr>';
  } else {
    tbody.innerHTML = carrito.map((l, i) => {
      const qtyLabel = l.tipo_venta === 'PESO' ? `${Number(l.cantidad)} g (${(Number(l.cantidad)/1000).toFixed(3)} kg)` : `${Number(l.cantidad)} und`;
      const sufijo = l.tipo_venta === 'PESO' ? '/kg' : '/und';
      const precioLabel = `${money(l.precio_unitario)}${sufijo}`;
      const precioBaseLabel = Number(l.precio_base) > Number(l.precio_unitario)
        ? `<div class="text-[10px] text-gray-400 line-through">${money(l.precio_base)}${sufijo}</div>`
        : '';
      const promoLabel = l.promocion
        ? `<div class="text-[9px] font-black uppercase tracking-wide text-yellow-600">${l.promocion}</div>`
        : '';
      return `
        <tr class="border-b border-gray-50">
          <td class="py-3 font-semibold">${l.nombre_producto}${promoLabel}</td>
          <td class="py-3 text-xs text-gray-400">${l.tipo_venta}</td>
          <td class="py-3 text-center">
            <input type="number" min="1" step="${l.tipo_venta === 'PESO' ? '1' : '1'}" value="${l.cantidad}"
              onchange="editarLinea(${i}, this.value)" class="w-24 border border-gray-200 rounded-lg px-2 py-1 text-center font-bold text-brand">
            <div class="text-[10px] text-gray-400">${qtyLabel}</div>
          </td>
          <td class="py-3 text-right">${precioBaseLabel}${precioLabel}</td>
          <td class="py-3 text-right font-black">${money(l.subtotal)}</td>
          <td class="py-3 text-right"><button onclick="eliminarLinea(${i})" class="text-red-400 font-bold px-2">✕</button></td>
        </tr>`;
    }).join('');
  }
  const total = carrito.reduce((s, l) => s + Number(l.subtotal), 0);
  document.getElementById('displayTotal').textContent = money(total);
  document.getElementById('opID').textContent = `Items: ${carrito.length}`;
  actualizarCambio();
}

function editarLinea(index, valor) {
  const l = carrito[index];
  const v = Number(valor);
  if (!v || v <= 0) return;
  idempotencyKey = null;
  l.cantidad = v;
  if (l.tipo_venta === 'PESO') {
    l.subtotal = Number((Number(l.precio_unitario) * (v / 1000)).toFixed(2));
  } else {
    l.subtotal = Number((Number(l.precio_unitario) * v).toFixed(2));
  }
  renderCarrito();
}

function eliminarLinea(index) {
  idempotencyKey = null;
  carrito.splice(index, 1);
  renderCarrito();
}

function limpiarVenta() {
  idempotencyKey = null;
  carrito = [];
  document.getElementById('inputEfectivo').value = '';
  renderCarrito();
}

function totalActual() { return carrito.reduce((s, l) => s + Number(l.subtotal), 0); }

function actualizarCambio() {
  const efectivo = Number(document.getElementById('inputEfectivo').value || 0);
  const cambio = efectivo - totalActual();
  document.getElementById('displayCambio').textContent = money(cambio > 0 ? cambio : 0);
}
function setEfectivoExacto() { document.getElementById('inputEfectivo').value = Math.ceil(totalActual()); actualizarCambio(); }
function sumarEfectivo(n) { const el = document.getElementById('inputEfectivo'); el.value = Number(el.value || 0) + n; actualizarCambio(); }

async function cobrar() {
  const total = totalActual();
  const efectivo = Number(document.getElementById('inputEfectivo').value || 0);
  if (carrito.length === 0) return alert('No hay productos en la venta.');
  if (!cajaActual) return alert('Debes abrir caja antes de cobrar.');
  if (efectivo < total) return alert('Efectivo insuficiente.');

  if (!idempotencyKey) nuevaClaveIdempotencia();
  const payload = {
    metodo_pago: document.getElementById('metodoPago').value,
    monto_recibido: efectivo,
    descuento: 0,
    idempotency_key: idempotencyKey,
    items: carrito.map(l => ({ id_producto: l.id_producto, cantidad: l.cantidad, unidad_medida: l.unidad_medida })),
  };

  try {
    const venta = await api('/api/ventas', { method: 'POST', body: payload });
    mostrarTicket(venta);
    carrito = [];
    idempotencyKey = null;
    document.getElementById('inputEfectivo').value = '';
    await cargarProductos();
    renderCarrito();
  } catch (e) {
    alert(e.message);
  }
}

function mostrarTicket(v) {
  const ahorroPromo = (v.items || []).reduce((s, i) => s + Number(i.descuento_promocion || 0), 0);
  const items = (v.items || []).map(i => `
    <tr>
      <td class="py-1">${i.nombre_producto}${i.promocion ? `<div class="text-[9px] text-yellow-600 font-bold">${i.promocion}</div>` : ''}</td>
      <td class="py-1 text-center">${i.unidad_medida === 'G' ? `${Number(i.cantidad)} g` : `${Number(i.cantidad)} und`}</td>
      <td class="py-1 text-right">${money(i.subtotal_linea)}</td>
    </tr>`).join('');
  document.getElementById('ticketContent').innerHTML = `
    <div class="text-center mb-4">
      <div class="text-2xl font-black text-brand">PALMA</div>
      <div class="text-xs text-gray-500">Comprobante de venta</div>
      <div class="text-sm font-bold mt-2">${v.numero_factura}</div>
      <div class="text-xs text-gray-400">${new Date(v.fecha_factura).toLocaleString('es-CO')}</div>
      <div class="text-xs text-gray-400">Cajero: ${v.empleado}</div>
    </div>
    <table class="w-full text-xs border-t border-b border-gray-200">
      <thead><tr class="text-left"><th class="py-1">Producto</th><th class="py-1 text-center">Cant.</th><th class="py-1 text-right">Subtotal</th></tr></thead>
      <tbody>${items}</tbody>
    </table>
    <div class="mt-4 space-y-1 text-sm">
      ${ahorroPromo > 0 ? `<div class="flex justify-between text-yellow-600 font-bold"><span>Ahorro por promociones</span><span>-${money(ahorroPromo)}</span></div>` : ''}
      <div class="flex justify-between"><span>Total</span><span class="font-black">${money(v.total)}</span></div>
      <div class="flex justify-between"><span>Efectivo</span><span>${money(v.monto_recibido)}</span></div>
      <div class="flex justify-between text-brand font-bold"><span>Cambio</span><span>${money(v.cambio)}</span></div>
    </div>`;
  const modal = document.getElementById('ticketModal');
  modal.classList.remove('hidden'); modal.classList.add('flex');
}
function cerrarTicket() {
  const modal = document.getElementById('ticketModal');
  modal.classList.add('hidden'); modal.classList.remove('flex');
}
