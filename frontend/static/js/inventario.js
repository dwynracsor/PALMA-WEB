let productos = [];
let categorias = [];
let proveedores = [];
let selectedId = null;
let usuario = null;

document.addEventListener('DOMContentLoaded', async () => {
  try { usuario = await api('/api/auth/me'); } catch { window.location.href = '/'; return; }
  await Promise.all([cargarCategorias(), cargarProveedores(), cargarProductos()]);
  document.getElementById('btnMerma').style.display = usuario.es_admin ? '' : 'none';
  document.getElementById('btnNuevoProducto').style.display = usuario.es_admin ? '' : 'none';
});

async function cargarCategorias(){ categorias = await api('/api/categorias'); fillSelect('categoriaSelect', categorias, 'id', 'nombre_categoria'); fillSelect('fCategoria', categorias, 'id', 'nombre_categoria', true); }
async function cargarProveedores(){ proveedores = await api('/api/proveedores'); fillSelect('proveedorSelect', proveedores, 'id', 'nombre_empresa', true); fillSelect('fProveedor', proveedores, 'id', 'nombre_empresa', true); }
async function cargarProductos(){
  const q = document.getElementById('q')?.value || '';
  const categoria = document.getElementById('fCategoria')?.value || '';
  const proveedor = document.getElementById('fProveedor')?.value || '';
  const alerta = document.getElementById('fAlerta')?.value || '';
  const params = new URLSearchParams();
  if(q) params.set('q', q); if(categoria) params.set('categoria', categoria); if(proveedor) params.set('proveedor', proveedor); if(alerta) params.set('alerta', alerta);
  productos = await api('/api/inventario?' + params.toString());
  render();
}
function fillSelect(id, items, valueKey, labelKey, optional=false){
  const el = document.getElementById(id); if(!el) return;
  el.innerHTML = optional ? '<option value="">Todos</option>' : '';
  items.forEach(i => { const o=document.createElement('option'); o.value=i[valueKey]; o.textContent=i[labelKey]; el.appendChild(o); });
}
function render(){
  const tbody = document.getElementById('tbody');
  tbody.innerHTML = productos.map(p => {
    const badge = p.alerta==='SIN_STOCK'?'bg-red-100 text-red-600':(p.alerta==='BAJO_STOCK'?'bg-yellow-100 text-yellow-700':'bg-green-100 text-green-700');
    const stock = p.unidad_medida==='G' ? `${Number(p.stock_actual)} g` : `${Number(p.stock_actual)} und`;
    const min = p.unidad_medida==='G' ? `${Number(p.stock_minimo)} g` : `${Number(p.stock_minimo)} und`;
    return `<tr class="border-b border-gray-50 hover:bg-gray-50 cursor-pointer ${selectedId===p.id_producto?'bg-brand-muted/40':''}" onclick="selectRow(${p.id_producto})">
      <td class="py-3 px-3 text-xs text-gray-400">${p.sku_codigo_barras||''}</td>
      <td class="py-3 px-3 font-semibold text-gray-700">${p.nombre_producto}</td>
      <td class="py-3 px-3 text-gray-500">${p.categoria||''}</td>
      <td class="py-3 px-3 text-gray-500">${p.proveedor_principal||'Sin proveedor'}</td>
      <td class="py-3 px-3 font-semibold">${stock}</td>
      <td class="py-3 px-3 text-gray-500">${min}</td>
      <td class="py-3 px-3"><span class="px-2.5 py-0.5 rounded-full text-xs font-semibold ${badge}">${p.alerta}</span></td>
    </tr>`;
  }).join('') || '<tr><td colspan="7" class="py-10 text-center text-gray-400">Sin resultados.</td></tr>';
  document.getElementById('count').textContent = `${productos.length} productos`;
}
function selectRow(id){ selectedId = (selectedId===id?null:id); render(); }
function abrirModalProducto(prod=null){
  if(!usuario?.es_admin) return alert('Solo administrador.');
  document.getElementById('modalTitle').textContent = prod ? 'Editar producto' : 'Nuevo producto';
  document.getElementById('productoId').value = prod?.id_producto || '';
  document.getElementById('sku').value = prod?.sku_codigo_barras || '';
  document.getElementById('nombre').value = prod?.nombre_producto || '';
  document.getElementById('categoriaSelect').value = prod?.id_categoria || categorias[0]?.id || '';
  document.getElementById('proveedorSelect').value = prod?.id_proveedor_principal || '';
  document.getElementById('tipoVenta').value = prod?.tipo_venta || 'PESO';
  document.getElementById('unidadMedida').value = prod?.unidad_medida || 'KG';
  document.getElementById('precioVenta').value = prod?.precio_venta || '';
  document.getElementById('stockMinimo').value = prod?.stock_minimo || 0;
  document.getElementById('imagenUrl').value = prod?.imagen_url || '';
  showModal('productoModal');
}
function editarSeleccionado(){
  const p = productos.find(x=>x.id_producto===selectedId);
  if(!p) return alert('Selecciona un producto.');
  // need full product details for ids
  api('/api/productos/'+p.id_producto).then(full=>abrirModalProducto(full)).catch(e=>alert(e.message));
}
async function guardarProducto(e){
  e.preventDefault();
  const id = document.getElementById('productoId').value;
  const body = {
    sku_codigo_barras: document.getElementById('sku').value || null,
    nombre_producto: document.getElementById('nombre').value,
    id_categoria: Number(document.getElementById('categoriaSelect').value),
    id_proveedor_principal: document.getElementById('proveedorSelect').value ? Number(document.getElementById('proveedorSelect').value) : null,
    tipo_venta: document.getElementById('tipoVenta').value,
    unidad_medida: document.getElementById('unidadMedida').value,
    precio_venta: Number(document.getElementById('precioVenta').value),
    imagen_url: document.getElementById('imagenUrl').value.trim() || null,
    contenido_neto_g: null,
    stock_minimo: Number(document.getElementById('stockMinimo').value || 0),
    activo: true,
  };
  try{
    if(id) await api('/api/productos/'+id,{method:'PUT',body});
    else await api('/api/productos',{method:'POST',body});
    hideModal('productoModal');
    await cargarProductos();
  }catch(err){ alert(err.message); }
}
function abrirMerma(){
  if(!usuario?.es_admin) return alert('Solo administrador puede registrar merma.');
  const p = productos.find(x=>x.id_producto===selectedId);
  if(!p) return alert('Selecciona un producto.');
  document.getElementById('mermaProductoId').value = p.id_producto;
  document.getElementById('mermaProductoNombre').textContent = p.nombre_producto;
  document.getElementById('mermaCantidad').value = '';
  document.getElementById('mermaUnidad').value = p.unidad_medida === 'G' ? 'G' : (p.unidad_medida || 'UND');
  document.getElementById('mermaMotivo').value = 'DANO';
  document.getElementById('mermaObs').value = '';
  showModal('mermaModal');
}
async function guardarMerma(e){
  e.preventDefault();
  try{
    await api('/api/inventario/merma',{method:'POST', body:{
      producto_id: Number(document.getElementById('mermaProductoId').value),
      cantidad: Number(document.getElementById('mermaCantidad').value),
      unidad_medida: document.getElementById('mermaUnidad').value,
      motivo: document.getElementById('mermaMotivo').value,
      observacion: document.getElementById('mermaObs').value,
    }});
    hideModal('mermaModal');
    await cargarProductos();
  }catch(err){ alert(err.message); }
}
function showModal(id){ const m=document.getElementById(id); m.classList.remove('hidden'); m.classList.add('flex'); }
function hideModal(id){ const m=document.getElementById(id); m.classList.add('hidden'); m.classList.remove('flex'); }
