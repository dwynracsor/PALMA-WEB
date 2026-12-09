let productos = [];
let categoriaActiva = null;
let textoBusqueda = '';
let productoDetalle = null;

const EMOJIS = {
  Frutas: '🍎',
  Verduras: '🥬',
  Hortalizas: '🥕',
  'Tubérculos': '🥔',
  Otros: '🛒',
};

document.addEventListener('DOMContentLoaded', async () => {
  await cargarCatalogo();
  await abrirDesdeRuta();
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') cerrarDetalle();
  });
});

window.addEventListener('popstate', () => {
  abrirDesdeRuta();
});

function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function urlSegura(url) {
  if (!url) return null;
  return /^https?:\/\//i.test(url) ? url : null;
}

function emojiProducto(p) {
  return EMOJIS[p?.categoria] || '🌿';
}

function etiquetaPrecio(p) {
  return p.tipo_venta === 'PESO' ? 'por kg' : 'por unidad';
}

function etiquetaTipo(p) {
  return p.tipo_venta === 'PESO' ? 'Por peso (kg)' : 'Por unidad';
}

function estadoProducto(p) {
  if (!p.disponible) return { texto: 'Agotado', clase: 'bg-red-100 text-red-600' };
  if (p.alerta === 'BAJO_STOCK') return { texto: 'Últimas unidades', clase: 'bg-yellow-100 text-yellow-700' };
  return { texto: 'Disponible', clase: 'bg-green-100 text-green-700' };
}

function disponibilidadDetalle(p) {
  if (!p.disponible) return 'Agotado temporalmente';
  if (p.alerta === 'BAJO_STOCK') return 'Últimas unidades';
  return 'Hay existencia';
}

async function cargarCatalogo() {
  try {
    productos = await api('/api/public/catalogo');
    document.getElementById('estadoCarga')?.classList.add('hidden');
    renderChips();
    renderCatalogo();
  } catch (e) {
    document.getElementById('estadoCarga')?.classList.add('hidden');
    document.getElementById('vacio')?.classList.remove('hidden');
    const resumen = document.getElementById('resumen');
    if (resumen) resumen.textContent = 'No fue posible cargar el catálogo.';
    console.error(e);
  }
}

function renderChips() {
  const contenedor = document.getElementById('chips');
  if (!contenedor) return;
  const categorias = [...new Map(productos.map((p) => [p.id_categoria, p.categoria])).entries()];
  contenedor.innerHTML = `
    <button onclick="setCategoria(null)" class="px-4 py-2 rounded-full text-[10px] font-black uppercase tracking-wider transition-colors ${categoriaActiva === null ? 'bg-brand text-white shadow-lg shadow-brand/20' : 'bg-white text-gray-500 border border-brand-border hover:bg-brand-muted'}">Todos</button>
    ${categorias
      .map(([id, nombre]) => `
        <button onclick="setCategoria(${id})" class="px-4 py-2 rounded-full text-[10px] font-black uppercase tracking-wider transition-colors ${categoriaActiva === id ? 'bg-brand text-white shadow-lg shadow-brand/20' : 'bg-white text-gray-500 border border-brand-border hover:bg-brand-muted'}">${esc(nombre)}</button>`)
      .join('')}
  `;
}

function setCategoria(id) {
  categoriaActiva = categoriaActiva === id ? null : id;
  renderChips();
  renderCatalogo();
}

function filtrarCatalogo() {
  textoBusqueda = (document.getElementById('buscar')?.value || '').trim();
  renderCatalogo();
}

function limpiarFiltros() {
  categoriaActiva = null;
  textoBusqueda = '';
  const input = document.getElementById('buscar');
  if (input) input.value = '';
  renderChips();
  renderCatalogo();
}

function productosFiltrados() {
  const q = textoBusqueda.toLowerCase();
  return productos.filter((p) => {
    const coincideCategoria = categoriaActiva === null || p.id_categoria === categoriaActiva;
    const coincideTexto =
      !q ||
      (p.nombre_producto || '').toLowerCase().includes(q) ||
      (p.sku_codigo_barras || '').toLowerCase().includes(q) ||
      (p.categoria || '').toLowerCase().includes(q);
    return coincideCategoria && coincideTexto;
  });
}

function renderCatalogo() {
  const grid = document.getElementById('grid');
  const vacio = document.getElementById('vacio');
  const resumen = document.getElementById('resumen');
  if (!grid || !vacio || !resumen) return;

  const lista = productosFiltrados();
  resumen.textContent = `${lista.length} producto${lista.length === 1 ? '' : 's'} encontrado${lista.length === 1 ? '' : 's'}`;

  if (!lista.length) {
    grid.classList.add('hidden');
    grid.innerHTML = '';
    vacio.classList.remove('hidden');
    return;
  }

  vacio.classList.add('hidden');
  grid.classList.remove('hidden');
  grid.className = 'mt-8 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5';

  grid.innerHTML = lista
    .map((p, index) => {
      const img = urlSegura(p.imagen_url);
      const estado = estadoProducto(p);
      const promo = p.promocion;
      const precioBase = Number(p.precio_venta) > Number(p.precio_vigente)
        ? `<p class="text-[11px] font-bold text-gray-400 line-through">${money(p.precio_venta)}</p>`
        : '';
      const promoBadge = promo
        ? `<span class="inline-flex mt-1 px-2 py-0.5 rounded-full bg-yellow-100 text-yellow-700 text-[9px] font-black uppercase tracking-wider">${esc(promo)}</span>`
        : '';
      return `
        <article onclick="abrirDetalle(${p.id})" class="card-enter group bg-white rounded-[26px] border border-brand-border overflow-hidden shadow-sm hover:shadow-2xl hover:-translate-y-1 transition-all cursor-pointer" style="animation-delay:${Math.min(index * 35, 350)}ms">
          <div class="relative h-44 bg-brand-muted/60 flex items-center justify-center overflow-hidden">
            ${img
              ? `<img src="${esc(img)}" alt="${esc(p.nombre_producto)}" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" onerror="this.style.display='none';this.nextElementSibling.classList.remove('hidden')"><div class="hidden text-6xl">${emojiProducto(p)}</div>`
              : `<div class="text-6xl group-hover:scale-110 transition-transform duration-500">${emojiProducto(p)}</div>`}
            <span class="absolute top-3 left-3 px-3 py-1 rounded-full bg-white/90 text-brand text-[9px] font-black uppercase tracking-wider shadow-sm">${esc(p.categoria)}</span>
            <span class="absolute top-3 right-3 px-3 py-1 rounded-full text-[9px] font-black uppercase tracking-wider ${estado.clase}">${estado.texto}</span>
          </div>
          <div class="p-5">
            <h3 class="font-black text-gray-800 text-base leading-tight group-hover:text-brand transition-colors">${esc(p.nombre_producto)}</h3>
            <p class="text-[10px] font-bold text-gray-400 mt-1">${esc(p.sku_codigo_barras || 'Sin SKU')}</p>
            <div class="mt-4 flex items-end justify-between gap-2">
              <div>
                ${precioBase}
                <p class="text-2xl font-black text-brand tracking-tighter leading-none">${money(p.precio_vigente)}</p>
                <p class="text-[10px] font-bold text-gray-400 mt-1">${etiquetaPrecio(p)}</p>
                ${promoBadge}
              </div>
              <span class="w-9 h-9 rounded-full bg-brand-muted text-brand flex items-center justify-center text-sm font-black group-hover:bg-brand group-hover:text-white transition-colors">→</span>
            </div>
          </div>
        </article>`;
    })
    .join('');
}

function actualizarUrlDetalle(p, reemplazar = false) {
  if (!p?.sku_codigo_barras) return;
  const url = `/producto/${encodeURIComponent(p.sku_codigo_barras)}/`;
  if (reemplazar) history.replaceState({}, '', url);
  else history.pushState({}, '', url);
}

function abrirDetalle(id) {
  const p = productos.find((x) => x.id === id);
  if (!p) return;
  productoDetalle = p;
  renderDetalle(p);
  actualizarUrlDetalle(p);
}

async function abrirDesdeRuta() {
  const match = window.location.pathname.match(/^\/producto\/([^/]+)\/?$/);
  if (!match) {
    if (productoDetalle) cerrarDetalle(false);
    return;
  }
  const sku = decodeURIComponent(match[1]);
  try {
    const p = await api(`/api/public/productos/${encodeURIComponent(sku)}`);
    productoDetalle = p;
    renderDetalle(p);
    document.title = `${p.nombre_producto} · PALMA`;
  } catch {
    history.replaceState({}, '', '/catalogo/');
    productoDetalle = null;
    alert('El producto no existe o ya no está disponible en el catálogo.');
  }
}

function renderDetalle(p) {
  const modal = document.getElementById('detalle');
  if (!modal) return;

  const img = urlSegura(p.imagen_url);
  const imagen = document.getElementById('detalleImagen');
  const placeholder = document.getElementById('detallePlaceholder');
  if (img && imagen && placeholder) {
    imagen.src = img;
    imagen.alt = p.nombre_producto;
    imagen.classList.remove('hidden');
    placeholder.classList.add('hidden');
    imagen.onerror = () => {
      imagen.classList.add('hidden');
      placeholder.classList.remove('hidden');
    };
  } else if (imagen && placeholder) {
    imagen.classList.add('hidden');
    imagen.removeAttribute('src');
    placeholder.classList.remove('hidden');
    placeholder.textContent = emojiProducto(p);
  }

  document.getElementById('detalleCategoria').textContent = p.categoria;
  document.getElementById('detalleNombre').textContent = p.nombre_producto;
  document.getElementById('detalleSku').textContent = `SKU: ${p.sku_codigo_barras || 'no asignado'}`;
  document.getElementById('detallePrecio').textContent = money(p.precio_vigente);
  document.getElementById('detalleUnidadPrecio').textContent = etiquetaPrecio(p);
  const precioBase = document.getElementById('detallePrecioBase');
  if (precioBase) {
    const hayPromo = Number(p.precio_venta) > Number(p.precio_vigente);
    precioBase.textContent = hayPromo ? `Antes ${money(p.precio_venta)} · ahorras ${money(p.ahorro)}` : '';
    precioBase.classList.toggle('hidden', !hayPromo);
  }
  document.getElementById('detalleTipo').textContent = etiquetaTipo(p);
  document.getElementById('detalleDisponible').textContent = disponibilidadDetalle(p);

  const estado = document.getElementById('detalleEstado');
  const infoEstado = estadoProducto(p);
  estado.textContent = infoEstado.texto;
  estado.className = `px-3 py-1 rounded-full text-[10px] font-black uppercase tracking-wider ${infoEstado.clase}`;

  const promo = document.getElementById('detallePromo');
  if (p.promocion) {
    promo.textContent = p.promocion;
    promo.classList.remove('hidden');
  } else {
    promo.classList.add('hidden');
  }

  renderQr(p);

  modal.classList.remove('hidden');
  modal.classList.add('flex');
  document.title = `${p.nombre_producto} · PALMA`;
}

function renderQr(p) {
  const caja = document.getElementById('qrBox');
  const urlTexto = document.getElementById('detalleUrl');
  const abrir = document.getElementById('detalleAbrir');
  if (!caja || !urlTexto || !abrir) return;

  caja.innerHTML = '';
  if (!p.sku_codigo_barras) {
    caja.classList.add('hidden');
    urlTexto.textContent = 'Este producto aún no tiene un SKU para ficha permanente.';
    abrir.classList.add('hidden');
    return;
  }

  caja.classList.remove('hidden');
  abrir.classList.remove('hidden');
  const url = `${window.location.origin}/producto/${encodeURIComponent(p.sku_codigo_barras)}/`;
  urlTexto.textContent = url;
  abrir.href = url;
  abrir.textContent = 'Abrir ficha';

  if (window.QRCode) {
    new QRCode(caja, {
      text: url,
      width: 124,
      height: 124,
      colorDark: '#125b2d',
      colorLight: '#ffffff',
      correctLevel: QRCode.CorrectLevel.M,
    });
  } else {
    caja.innerHTML = `<span class="text-[9px] font-bold text-gray-400 text-center px-2">QR no disponible sin conexión</span>`;
  }
}

function cerrarDetalle(actualizarUrl = true) {
  const modal = document.getElementById('detalle');
  if (modal) {
    modal.classList.add('hidden');
    modal.classList.remove('flex');
  }
  productoDetalle = null;
  document.title = 'PALMA - Catálogo';
  if (actualizarUrl && /^\/producto\//.test(window.location.pathname)) {
    history.replaceState({}, '', '/catalogo/');
  }
}

async function copiarEnlace() {
  const url = document.getElementById('detalleUrl')?.textContent || '';
  if (!url || !url.startsWith('http')) return;
  try {
    await navigator.clipboard.writeText(url);
    alert('Enlace copiado.');
  } catch {
    window.prompt('Copia el enlace de la ficha:', url);
  }
}
