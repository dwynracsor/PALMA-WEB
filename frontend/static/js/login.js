document.addEventListener('DOMContentLoaded', () => {
  const form = document.getElementById('loginForm');
  if (!form) return;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = document.getElementById('username').value.trim();
    const password = document.getElementById('password').value;
    try {
      const data = await api('/api/auth/login', { method: 'POST', body: { username, password } });
      const user = data.user;
      sessionStorage.setItem('usuarioNombre', user.nombre_completo);
      sessionStorage.setItem('usuarioRol', user.rol);
      window.location.href = user.rol === 'ADMIN' ? '/dashboard/admin/' : '/dashboard/cajero/';
    } catch (err) {
      alert(err.message || 'Error al iniciar sesión');
    }
  });
});
