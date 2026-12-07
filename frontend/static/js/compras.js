let productos=[]; let proveedores=[]; let carrito=[];

document.addEventListener('DOMContentLoaded', async ()=>{
  try { await api('/api/auth/me'); } catch { window.location.href='/'; return; }
  proveedores = await api('/api/proveedores');
  const ps = await api('/api/productos');
  productos = ps;
  const sel = document.getElementById('proveedor');
  sel.innerHTML = '<option value="">Selecciona proveedor</option>' + proveedores.map(p=>`<option value="${p.id}">${p.nombre_empresa}</option>`).join('');
  const prodSel = document.getElementById('producto');
  prodSel.innerHTML = '<option value="">Selecciona producto</option>' + productos.map(p=>`<option value="${p.id}">${p.nombre_producto} (${p.tipo_venta==='PESO'?'kg':'und'})</option>`).join('');
  await cargarCompras();
});

function agregarLinea(){
  const pid = Number(document.getElementById('producto').value);
  const p = productos.find(x=>x.id===pid);
  if(!p) return alert('Selecciona un producto.');
  const cantidad = Number(document.getElementById('cantidad').value);
  const unidad = document.getElementById('unidad').value;
  const costo = Number(document.getElementById('costo').value);
  if(cantidad<=0 || costo<0) return alert('Cantidad/costo inválido.');
  let subtotal = 0;
  if(p.tipo_venta==='PESO'){
    const gramos = unidad==='KG' ? cantidad*1000 : cantidad;
    subtotal = costo * (gramos/1000);
  } else {
    subtotal = costo * cantidad;
  }
  carrito.push({id_producto:p.id, nombre:p.nombre_producto, cantidad, unidad_medida:unidad, costo_unitario:costo, subtotal});
  renderCarrito();
}
function renderCarrito(){
  const tbody = document.getElementById('tbody');
  tbody.innerHTML = carrito.map((l,i)=>`<tr class="border-b"><td class="py-2">${l.nombre}</td><td class="py-2">${l.cantidad} ${l.unidad_medida}</td><td class="py-2">${money(l.costo_unitario)}</td><td class="py-2 font-bold">${money(l.subtotal)}</td><td class="py-2"><button onclick="carrito.splice(${i},1);renderCarrito()" class="text-red-500">x</button></td></tr>`).join('') || '<tr><td colspan="5" class="py-4 text-gray-400 text-center">Sin líneas</td></tr>';
  document.getElementById('total').textContent = money(carrito.reduce((s,l)=>s+l.subtotal,0));
}
async function guardarCompra(){
  const id_proveedor = Number(document.getElementById('proveedor').value);
  if(!id_proveedor) return alert('Selecciona proveedor.');
  if(carrito.length===0) return alert('Agrega productos.');
  const body = {
    id_proveedor,
    numero_factura_proveedor: document.getElementById('numFactura').value,
    fecha_compra: document.getElementById('fecha').value || null,
    observacion: document.getElementById('obs').value,
    items: carrito.map(l=>({id_producto:l.id_producto,cantidad:l.cantidad,unidad_medida:l.unidad_medida,costo_unitario:l.costo_unitario}))
  };
  try{
    await api('/api/compras',{method:'POST',body});
    alert('Compra registrada y stock actualizado.');
    carrito=[]; renderCarrito(); await cargarCompras();
  }catch(e){ alert(e.message); }
}
async function cargarCompras(){
  const compras = await api('/api/compras');
  document.getElementById('comprasList').innerHTML = compras.map(c=>`<tr class="border-b"><td class="py-2">${new Date(c.fecha_compra).toLocaleString('es-CO')}</td><td class="py-2">${c.numero_factura_proveedor}</td><td class="py-2">${c.proveedor}</td><td class="py-2 font-bold">${money(c.total_compra)}</td></tr>`).join('') || '<tr><td colspan="4" class="py-4 text-gray-400">Sin compras</td></tr>';
}
async function crearProveedor(){
  const nombre = prompt('Nombre empresa proveedor:'); if(!nombre) return;
  const nit = prompt('NIT (opcional):') || '';
  try{ await api('/api/proveedores',{method:'POST',body:{nombre_empresa:nombre,nit: nit||null,telefono:'',email:'',direccion:'',ciudad:'',activo:true}}); location.reload(); }catch(e){ alert(e.message); }
}
