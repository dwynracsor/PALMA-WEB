let usuarios = [];
let permisos = [];
let seleccionadoId = null;
let filtroTexto = '';
let ordenAccesos = false;

document.addEventListener('DOMContentLoaded', async () => {
  try {
    const me = await api('/api/auth/me');
    const nombre = document.getElementById('adminNombre');
    const avatar = document.getElementById('adminAvatar');
    if (nombre) nombre.textContent = me.nombre_completo;
    if (avatar) avatar.textContent = (me.nombre_completo || 'A').trim().charAt(0).toUpperCase();
  } catch {
    window.location.href = '/';
    return;
  }
  await cargarUsuarios();
  try {
    permisos = await api('/api/auth/permisos');
  } catch {
    permisos = [];
  }
});

async function cargarUsuarios() {
  try {
    usuarios = await api('/api/usuarios');
    if (seleccionadoId && !usuarios.some(u => u.id === seleccionadoId)) seleccionadoId = null;
    renderUsuarios();
  } catch (e) {
    alert(e.message);
  }
}

function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function val(id) {
  const el = document.getElementById(id);
  return el ? el.value.trim() : '';
}

function fechaAcceso(iso) {
  if (!iso) return 'Nunca';
  return new Date(iso).toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' });
}

function renderUsuarios() {
  const adminOn = document.getElementById('fAdmin')?.checked ?? true;
  const cajeroOn = document.getElementById('fCajero')?.checked ?? true;
  let lista = usuarios.filter(u => (u.rol === 'ADMIN' ? adminOn : cajeroOn));
  if (filtroTexto) {
    const q = filtroTexto.toLowerCase();
    lista = lista.filter(u =>
      (u.nombre_completo || '').toLowerCase().includes(q) ||
      (u.username || '').toLowerCase().includes(q) ||
      (u.email || '').toLowerCase().includes(q)
    );
  }
  if (ordenAccesos) {
    lista = [...lista].sort((a, b) => new Date(b.last_login || 0) - new Date(a.last_login || 0));
  }

  const tbody = document.getElementById('tablaUsuarios');
  if (!tbody) return;
  if (!lista.length) {
    tbody.innerHTML = '<tr><td colspan="3" class="py-8 text-center text-xs font-bold text-gray-300 italic">No hay usuarios para mostrar.</td></tr>';
    return;
  }
  tbody.innerHTML = lista.map(u => {
    const rolLabel = u.rol === 'ADMIN' ? 'Administrador' : 'Cajero';
    const seleccionado = u.id === seleccionadoId;
    return `
      <tr onclick="seleccionarUsuario(${u.id})" class="border-b border-gray-50 cursor-pointer transition-colors ${seleccionado ? 'bg-brand-muted/70' : 'hover:bg-brand-muted/40'} ${u.is_active ? '' : 'opacity-50'}">
        <td class="py-5 font-bold text-gray-700">
          <div class="flex items-center gap-3">
            <div class="w-8 h-8 rounded-full ${u.rol === 'ADMIN' ? 'bg-brand-border text-brand' : 'bg-gray-100 text-gray-400'} flex items-center justify-center text-[10px] font-black">${esc((u.nombre_completo || u.username || '?').charAt(0).toUpperCase())}</div>
            <div>
              <div>${esc(u.nombre_completo || u.username)}</div>
              <div class="text-[10px] font-bold text-gray-400">@${esc(u.username)}${u.is_active ? '' : ' · Inactivo'}</div>
            </div>
          </div>
        </td>
        <td class="py-5 text-center">
          <span class="px-3 py-1 ${u.rol === 'ADMIN' ? 'bg-brand/10 text-brand' : 'bg-gray-100 text-gray-500'} rounded-full text-[9px] font-black uppercase">${rolLabel}</span>
        </td>
        <td class="py-5 text-right font-bold text-gray-400 italic text-xs">${esc(fechaAcceso(u.last_login))}</td>
      </tr>`;
  }).join('');
}

function seleccionarUsuario(id) {
  seleccionadoId = seleccionadoId === id ? null : id;
  renderUsuarios();
}

function obtenerSeleccionado() {
  const u = usuarios.find(x => x.id === seleccionadoId);
  if (!u) {
    alert('Selecciona un usuario de la tabla primero.');
    return null;
  }
  return u;
}

function abrirModal(titulo, contenido, botones) {
  document.getElementById('modalTitle').innerText = titulo;
  document.getElementById('modalBody').innerHTML = contenido;
  document.getElementById('modalFooter').innerHTML = botones;
  document.getElementById('modalFunciones').classList.add('active');
}

function cerrarModal() {
  document.getElementById('modalFunciones').classList.remove('active');
}

function checksPermisos(seleccionados = []) {
  if (!permisos.length) return '<p class="text-[10px] font-bold text-gray-400">No hay permisos disponibles.</p>';
  return `<div class="grid grid-cols-2 gap-2 max-h-48 overflow-y-auto pr-2">
    ${permisos.map(p => `
      <label class="flex items-center gap-2 text-[10px] font-bold text-gray-600 cursor-pointer">
        <input type="checkbox" name="permisos" value="${p.id}" class="w-4 h-4 accent-brand rounded" ${seleccionados.includes(p.id) ? 'checked' : ''}>
        <span>${esc(p.modulo)}:${esc(p.accion)}</span>
      </label>`).join('')}
  </div>`;
}

function leerPermisos() {
  return [...document.querySelectorAll('input[name="permisos"]:checked')].map(i => Number(i.value));
}

function modalNuevoUsuario() {
  const content = `
    <div class="flex flex-col gap-3">
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-2">
          <label class="text-[10px] font-black text-brand uppercase">Nombre Completo</label>
          <input type="text" id="newNombre" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" placeholder="Ej: Juan Perez">
        </div>
        <div class="flex flex-col gap-2">
          <label class="text-[10px] font-black text-brand uppercase">Usuario</label>
          <input type="text" id="newUsername" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" placeholder="juan.perez">
        </div>
      </div>
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-2">
          <label class="text-[10px] font-black text-brand uppercase">Rol del Usuario</label>
          <select id="newRol" class="p-3 rounded-xl border-2 border-brand-border bg-white text-xs font-bold outline-none">
            <option value="CAJERO">Cajero</option>
            <option value="ADMIN">Administrador</option>
          </select>
        </div>
        <div class="flex flex-col gap-2">
          <label class="text-[10px] font-black text-brand uppercase">Contraseña</label>
          <input type="password" id="newPass" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" placeholder="••••••••">
        </div>
      </div>
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-2">
          <label class="text-[10px] font-black text-brand uppercase">Teléfono</label>
          <input type="tel" id="newTel" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" placeholder="300...">
        </div>
        <div class="flex flex-col gap-2">
          <label class="text-[10px] font-black text-brand uppercase">Correo Electrónico</label>
          <input type="email" id="newMail" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" placeholder="usuario@palma.com">
        </div>
      </div>
      <div class="flex flex-col gap-2">
        <label class="text-[10px] font-black text-brand uppercase">Permisos</label>
        ${checksPermisos()}
      </div>
    </div>`;
  const buttons = `
    <button onclick="cerrarModal()" class="px-6 py-2 text-[10px] font-black text-gray-400 uppercase">Cancelar</button>
    <button onclick="confirmarNuevoUsuario()" class="px-8 py-3 bg-brand text-white text-[10px] font-black rounded-xl uppercase tracking-widest shadow-lg shadow-brand/20">Registrar Usuario</button>`;
  abrirModal('Registro de Nuevo Usuario', content, buttons);
}

async function confirmarNuevoUsuario() {
  const body = {
    username: val('newUsername'),
    nombre_completo: val('newNombre'),
    rol: val('newRol'),
    email: val('newMail'),
    telefono: val('newTel'),
    password: document.getElementById('newPass').value,
    is_active: true,
    permisos: leerPermisos(),
  };
  if (!body.username || !body.nombre_completo || !body.password) {
    return alert('Usuario, nombre y contraseña son obligatorios.');
  }
  try {
    await api('/api/usuarios', { method: 'POST', body });
    cerrarModal();
    await cargarUsuarios();
  } catch (e) {
    alert(e.message);
  }
}

function modalModificarUsuario() {
  const u = obtenerSeleccionado();
  if (!u) return;
  const content = `
    <div class="grid grid-cols-2 gap-4">
      <div class="flex flex-col gap-2">
        <label class="text-[10px] font-black text-brand uppercase">Nombre Completo</label>
        <input type="text" id="editNombre" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" value="${esc(u.nombre_completo)}">
      </div>
      <div class="flex flex-col gap-2">
        <label class="text-[10px] font-black text-brand uppercase">Usuario</label>
        <input type="text" id="editUsername" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" value="${esc(u.username)}">
      </div>
    </div>
    <div class="grid grid-cols-2 gap-4">
      <div class="flex flex-col gap-2">
        <label class="text-[10px] font-black text-brand uppercase">Rol</label>
        <select id="editRol" class="p-3 rounded-xl border-2 border-brand-border bg-white text-xs font-bold outline-none">
          <option value="CAJERO" ${u.rol === 'CAJERO' ? 'selected' : ''}>Cajero</option>
          <option value="ADMIN" ${u.rol === 'ADMIN' ? 'selected' : ''}>Administrador</option>
        </select>
      </div>
      <div class="flex flex-col gap-2">
        <label class="text-[10px] font-black text-brand uppercase">Estado</label>
        <label class="flex items-center gap-3 p-3 rounded-xl border-2 border-brand-border text-xs font-bold">
          <input type="checkbox" id="editActivo" class="w-4 h-4 accent-brand rounded" ${u.is_active ? 'checked' : ''}>
          <span>Usuario activo</span>
        </label>
      </div>
    </div>
    <div class="grid grid-cols-2 gap-4">
      <div class="flex flex-col gap-2">
        <label class="text-[10px] font-black text-brand uppercase">Teléfono</label>
        <input type="tel" id="editTel" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" value="${esc(u.telefono)}">
      </div>
      <div class="flex flex-col gap-2">
        <label class="text-[10px] font-black text-brand uppercase">Correo</label>
        <input type="email" id="editMail" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" value="${esc(u.email)}">
      </div>
    </div>
    <div class="flex flex-col gap-2">
      <label class="text-[10px] font-black text-brand uppercase">Permisos</label>
      ${checksPermisos(u.permisos_ids || [])}
    </div>`;
  const buttons = `
    <button onclick="cerrarModal()" class="px-6 py-2 text-[10px] font-black text-gray-400 uppercase">Cancelar</button>
    <button onclick="confirmarModificarUsuario(${u.id})" class="px-8 py-3 bg-brand text-white text-[10px] font-black rounded-xl uppercase">Guardar Cambios</button>`;
  abrirModal('Modificar Usuario', content, buttons);
}

async function confirmarModificarUsuario(id) {
  const body = {
    username: val('editUsername'),
    nombre_completo: val('editNombre'),
    rol: val('editRol'),
    email: val('editMail'),
    telefono: val('editTel'),
    is_active: document.getElementById('editActivo').checked,
    permisos: leerPermisos(),
  };
  try {
    await api(`/api/usuarios/${id}`, { method: 'PUT', body });
    cerrarModal();
    await cargarUsuarios();
  } catch (e) {
    alert(e.message);
  }
}

function modalCambiarPass() {
  const u = obtenerSeleccionado();
  if (!u) return;
  const content = `
    <p class="text-xs font-bold text-gray-500">Usuario: <span class="text-brand">${esc(u.nombre_completo)}</span></p>
    <div class="flex flex-col gap-2">
      <label class="text-[10px] font-black text-brand uppercase">Nueva Contraseña</label>
      <input type="password" id="newPassUpdate" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" placeholder="••••••••">
    </div>
    <div class="flex flex-col gap-2">
      <label class="text-[10px] font-black text-brand uppercase">Confirmar Contraseña</label>
      <input type="password" id="newPassConfirm" class="p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" placeholder="••••••••">
    </div>`;
  const buttons = `
    <button onclick="cerrarModal()" class="px-6 py-2 text-[10px] font-black text-gray-400 uppercase">Cancelar</button>
    <button onclick="confirmarCambiarPass(${u.id})" class="px-8 py-3 bg-brand text-white text-[10px] font-black rounded-xl uppercase">Actualizar</button>`;
  abrirModal('Cambiar Contraseña', content, buttons);
}

async function confirmarCambiarPass(id) {
  const pass = document.getElementById('newPassUpdate').value;
  const confirm = document.getElementById('newPassConfirm').value;
  if (!pass) return alert('Ingresa la nueva contraseña.');
  if (pass !== confirm) return alert('Las contraseñas no coinciden.');
  try {
    await api(`/api/usuarios/${id}`, { method: 'PUT', body: { password: pass } });
    cerrarModal();
    alert('Contraseña actualizada con éxito.');
  } catch (e) {
    alert(e.message);
  }
}

function modalEliminarUsuario() {
  const u = obtenerSeleccionado();
  if (!u) return;
  const content = `
    <p class="text-xs font-bold text-gray-500">
      ¿Desactivar al usuario <span class="text-danger">${esc(u.nombre_completo)}</span>?
      El usuario dejará de poder iniciar sesión, pero su historial se conserva.
    </p>`;
  const buttons = `
    <button onclick="cerrarModal()" class="px-6 py-2 text-[10px] font-black text-gray-400 uppercase">Cancelar</button>
    <button onclick="confirmarBorrado(${u.id})" class="px-8 py-3 bg-danger text-white text-[10px] font-black rounded-xl uppercase">Desactivar Usuario</button>`;
  abrirModal('Desactivar Usuario', content, buttons);
}

async function confirmarBorrado(id) {
  try {
    await api(`/api/usuarios/${id}`, { method: 'DELETE' });
    cerrarModal();
    await cargarUsuarios();
  } catch (e) {
    alert(e.message);
  }
}

function modalBuscarUsuario() {
  const content = `
    <input type="text" id="findInput" oninput="buscarUsuarios(this.value)" class="w-full p-3 rounded-xl border-2 border-brand-border text-xs font-bold outline-none" placeholder="Nombre, usuario o correo...">
    <p class="text-[10px] font-bold text-gray-400">La tabla se filtra en tiempo real.</p>`;
  abrirModal('Buscar Usuario', content, `<button onclick="cerrarModal()" class="px-8 py-3 bg-brand text-white text-[10px] font-black rounded-xl uppercase tracking-widest">Cerrar</button>`);
  setTimeout(() => document.getElementById('findInput')?.focus(), 50);
}

function buscarUsuarios(texto) {
  filtroTexto = (texto || '').trim();
  renderUsuarios();
}

function toggleDropdown() {
  const dd = document.getElementById('dropdownRol');
  const arrow = document.getElementById('arrowIcon');
  dd.classList.toggle('active');
  arrow.style.transform = dd.classList.contains('active') ? 'rotate(180deg)' : 'rotate(0deg)';
}

function aplicarFiltros() {
  renderUsuarios();
}

function mostrarTodos() {
  document.getElementById('fAdmin').checked = true;
  document.getElementById('fCajero').checked = true;
  filtroTexto = '';
  renderUsuarios();
}

function ordenarAccesos() {
  ordenAccesos = !ordenAccesos;
  const btn = document.getElementById('btnAccesos');
  if (btn) btn.classList.toggle('bg-white', ordenAccesos);
  renderUsuarios();
}

window.onclick = function (event) {
  if (!event.target.closest('#btnRol') && !event.target.closest('#dropdownRol')) {
    const dropdown = document.getElementById('dropdownRol');
    if (dropdown) dropdown.classList.remove('active');
    const arrow = document.getElementById('arrowIcon');
    if (arrow) arrow.style.transform = 'rotate(0deg)';
  }
};
