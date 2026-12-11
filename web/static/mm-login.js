/* Metromaderas: portada de entrada con usuario y contraseña, para Administración y Diseño CNC.

   Dos roles: "admin" (administración: ve todo) y "taller" (pedidos, placas y Diseño CNC; sin presupuestos, clientes
   ni precios). La primera vez pide crear el usuario de administración.

   - En la PC del taller (la app abierta con el arrancador) los usuarios los guarda la PC, en
     working-files/metromaderas/usuarios.json, y valen para todas las computadoras que entran a ella.
   - En la versión web no hay servidor: los usuarios se guardan cifrados en este navegador y valen sólo acá.
     Frena al que no tiene usuario, pero alguien que sepa usar las herramientas del navegador podría pasarla.

   window.MM: {usuario, rol, server, listo (promesa), entrar({motivo}), salir(), usuarios(), guardarUsuario(u),
   borrarUsuario(nombre)}. Se carga justo después de la barra .mmbar, sin defer: tapa la página antes de que se vea. */
(() => {
  const API = new URL('../api/mm/', document.currentScript.src).href;
  const LS_U = 'mm_usuarios', LS_S = 'mm_sesion', HORAS = 12;
  const pruebas = navigator.webdriver;          // las pruebas automáticas de la app no pasan por la portada
  let fin; const listo = new Promise(r => fin = r);
  const MM = window.MM = {usuario: null, rol: null, server: false, listo, entrar: mostrar, salir, usuarios, guardarUsuario, borrarUsuario};

  /* ---------- guardado: el servidor del taller o este navegador ---------- */
  const lsGet = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d } catch (e) { return d } };
  const b64 = u => btoa(String.fromCharCode(...new Uint8Array(u)));
  async function hash(clave, sal) {
    const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(clave), 'PBKDF2', false, ['deriveBits']);
    return b64(await crypto.subtle.deriveBits({name: 'PBKDF2', salt: Uint8Array.from(atob(sal), c => c.charCodeAt(0)), iterations: 200000, hash: 'SHA-256'}, k, 256));
  }
  function locales() {
    let u = lsGet(LS_U, null);
    const vieja = lsGet('mm_clave_local', null);  // la contraseña de la versión anterior pasa a ser el usuario "admin"
    if (!u && vieja) { u = {admin: {nombre: 'admin', sal: vieja.sal, hash: vieja.hash, rol: 'admin'}}; localStorage.setItem(LS_U, JSON.stringify(u)) }
    return u || {};
  }
  async function pide(ruta, cuerpo, metodo) {
    const r = await fetch(API + ruta, cuerpo === undefined && !metodo ? {cache: 'no-store'} :
      {method: metodo || 'POST', headers: {'content-type': 'application/json'}, body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo)});
    let j = null; try { j = await r.json() } catch (e) {}
    if (!r.ok) throw new Error(j?.detail || 'Error ' + r.status);
    return j;
  }
  const espera = ms => new Promise(r => setTimeout(r, ms));

  async function estado() {                       // → {hay: hay usuarios, usuario, rol}
    try { const r = await fetch(API + 'ping', {cache: 'no-store'}); MM.server = r.ok && (await r.json()).ok === true } catch (e) { MM.server = false }
    if (MM.server) { const a = await pide('acceso'); return {hay: a.usuarios, usuario: a.usuario, rol: a.rol} }
    const u = locales(), s = lsGet(LS_S, null), hay = Object.keys(u).length > 0;
    const yo = s && s.hasta > Date.now() && u[s.k];
    return {hay, usuario: hay ? (yo ? yo.nombre : null) : '', rol: hay ? (yo ? yo.rol : null) : 'admin'};
  }
  async function login(usuario, clave) {
    if (MM.server) return pide('entrar', {usuario, clave});
    const k = usuario.trim().toLowerCase(), u = locales()[k];
    if (!u || await hash(clave, u.sal) !== u.hash) { await espera(1500); throw new Error('Usuario o contraseña incorrectos') }
    localStorage.setItem(LS_S, JSON.stringify({k, hasta: Date.now() + HORAS * 3600e3}));
  }
  async function salir() {
    if (MM.server) { try { await pide('salir', {}) } catch (e) {} for (const k of ['mm_clientes', 'mm_presus']) localStorage.removeItem(k) }
    localStorage.removeItem(LS_S); location.reload();
  }
  async function usuarios() {
    if (MM.server) return pide('usuarios');
    return Object.values(locales()).map(u => ({usuario: u.nombre, rol: u.rol}));
  }
  async function guardarUsuario({usuario, clave, rol}) {   // crea, o cambia contraseña (vacía = la deja) y rol
    usuario = String(usuario || '').trim();
    if (MM.server) return pide('usuarios', {usuario, clave, rol});
    const todos = locales(), k = usuario.toLowerCase(), primero = !Object.keys(todos).length;
    if (!usuario) throw new Error('Falta el nombre de usuario');
    if ((!todos[k] || clave) && String(clave || '').length < 4) throw new Error('La contraseña tiene que tener al menos 4 caracteres');
    const u = todos[k] || {nombre: usuario};
    if (clave) { u.sal = b64(crypto.getRandomValues(new Uint8Array(16))); u.hash = await hash(clave, u.sal) }
    u.rol = primero ? 'admin' : (rol === 'admin' ? 'admin' : 'taller');
    todos[k] = u;
    if (!Object.values(todos).some(x => x.rol === 'admin')) throw new Error('Tiene que quedar al menos un usuario de administración');
    localStorage.setItem(LS_U, JSON.stringify(todos));
    if (primero) localStorage.setItem(LS_S, JSON.stringify({k, hasta: Date.now() + HORAS * 3600e3}));
  }
  async function borrarUsuario(nombre) {
    if (MM.server) return pide('usuarios/' + encodeURIComponent(nombre), undefined, 'DELETE');
    const todos = locales(); delete todos[String(nombre).toLowerCase()];
    if (!Object.values(todos).some(x => x.rol === 'admin')) throw new Error('Tiene que quedar al menos un usuario de administración');
    localStorage.setItem(LS_U, JSON.stringify(todos));
  }

  /* ---------- la portada ---------- */
  const css = document.createElement('style');
  css.textContent = `
#mmP{position:fixed;inset:0;z-index:2147483000;display:grid;place-items:center;padding:20px;overflow:auto;
 background:radial-gradient(1200px 600px at 50% -10%,#4a4a4a,#2b2b2b 60%,#232323);font-family:Jost,Inter,system-ui,sans-serif;color:#f0f0f0}
#mmP[hidden]{display:none}
#mmP .card{width:min(400px,100%);background:#333;border:1px solid #4b4b4b;border-top:4px solid #ff931e;border-radius:16px;padding:34px 30px 26px;
 box-shadow:0 24px 60px rgb(0 0 0/.45)}
#mmP .logo{display:flex;justify-content:center;color:#fff;margin-bottom:6px}#mmP .logo svg{height:54px;width:auto}#mmP .iso{fill:#ff931e}
#mmP .lema{text-align:center;color:#bdbdbd;font-size:15px;letter-spacing:.04em;margin:0 0 24px}
#mmP h1{font:600 20px Jost,Inter,system-ui,sans-serif;margin:0 0 6px}#mmP p.sub{margin:0 0 16px;color:#bdbdbd;font-size:14px;line-height:1.45}
#mmP label{display:block;font-size:13px;color:#cfcfcf;margin:12px 0 5px}
#mmP input{width:100%;box-sizing:border-box;font:16px Jost,Inter,system-ui,sans-serif;padding:11px 12px;border-radius:9px;border:1px solid #555;background:#2b2b2b;color:#fff}
#mmP input:focus{outline:2px solid #ff931e;outline-offset:1px;border-color:#ff931e}
#mmP .err{color:#ffb4a0;min-height:1.3em;font-size:14px;margin:10px 0 0}
#mmP .bts{display:flex;gap:10px;margin-top:14px}#mmP button{flex:1;font:600 16px Jost,Inter,system-ui,sans-serif;padding:11px;border-radius:9px;border:0;cursor:pointer}
#mmP button.go{background:#ff931e;color:#231a10}#mmP button.go:disabled{opacity:.6;cursor:wait}#mmP button.no{background:#4b4b4b;color:#f0f0f0}
#mmP .nota{font-size:12px;color:#9a9a9a;margin:18px 0 0;line-height:1.45;text-align:center}`;
  document.head.appendChild(css);
  const P = document.createElement('div');
  P.id = 'mmP'; P.hidden = pruebas;
  document.body.appendChild(P);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const logo = () => { const s = document.querySelector('.mmbar .mmlogo svg'); return s ? s.outerHTML : '<b style="font-size:28px">metromaderas</b>' };

  function mostrar(op = {}) {
    const nuevo = op.nuevo;
    P.innerHTML = `<form class="card" autocomplete="on" novalidate>
      <div class="logo">${logo()}</div><p class="lema">Carpintería a medida</p>
      <h1>${nuevo ? 'Primera vez: creá el usuario de administración' : 'Entrar'}</h1>
      ${op.motivo ? `<p class="sub">${esc(op.motivo)}</p>` : nuevo ? '<p class="sub">Con este usuario se ve todo: presupuestos, clientes y precios. Después, en Ajustes → Usuarios, se crean los usuarios del taller.</p>' : ''}
      <label for="mmU">Usuario</label><input id="mmU" name="username" autocomplete="username" autocapitalize="none" spellcheck="false" required>
      <label for="mmC">Contraseña</label><input id="mmC" name="password" type="password" autocomplete="${nuevo ? 'new-password' : 'current-password'}" required>
      ${nuevo ? '<label for="mmR">Repetir la contraseña</label><input id="mmR" type="password" autocomplete="new-password" required>' : ''}
      <p class="err" role="alert"></p>
      <div class="bts"><button class="go" type="submit">${nuevo ? 'Crear y entrar' : 'Entrar'}</button>${op.cancelable ? '<button class="no" type="button">Cancelar</button>' : ''}</div>
      ${!MM.server ? `<p class="nota">${nuevo ? 'Versión web: los usuarios quedan guardados en este navegador y valen sólo en esta computadora.' : 'Versión web: usuarios de esta computadora.'}</p>` : ''}
    </form>`;
    P.hidden = false;
    const f = P.querySelector('form'), err = P.querySelector('.err'), go = P.querySelector('.go');
    P.querySelector('.no')?.addEventListener('click', () => { P.hidden = true; op.alCancelar?.() });
    f.onsubmit = async e => {
      e.preventDefault(); err.textContent = '';
      const u = f.mmU.value.trim(), c = f.mmC.value;
      if (!u) return err.textContent = 'Escribí el usuario', f.mmU.focus();
      if (nuevo && c.length < 4) return err.textContent = 'La contraseña tiene que tener al menos 4 caracteres', f.mmC.focus();
      if (nuevo && c !== f.mmR.value) return err.textContent = 'Las dos contraseñas no coinciden', f.mmR.focus();
      go.disabled = true;
      try {
        if (nuevo) await guardarUsuario({usuario: u, clave: c, rol: 'admin'}); else await login(u, c);
        if (op.ir) history.replaceState(null, '', '#' + op.ir);   // sin hashchange: la página no la vuelve a pedir
        location.reload();
      } catch (x) { err.textContent = x.message; go.disabled = false; f.mmC.select() }
    };
    setTimeout(() => f.mmU.focus(), 30);
  }

  function chip() {
    const bar = document.querySelector('.mmbar'); if (!bar || !MM.usuario) return;
    const s = document.createElement('span'); s.className = 'mmuser';
    const rol = MM.rol === 'admin' ? 'Administración' : 'Taller';
    s.innerHTML = `<a href="#" role="button" aria-label="Usuario ${esc(MM.usuario)}" aria-expanded="false" title="${esc(MM.usuario)} · ${rol}">${esc(MM.usuario.trim().charAt(0).toUpperCase() || '·')}</a>
      <span class="mmdrop"><span class="quien"><b>${esc(MM.usuario)}</b><small>${rol}</small></span><a href="#" data-salir="1" title="Cerrar la sesión en esta computadora">Salir</a></span>`;
    // enlaces y no botones: Diseño CNC les pisa el clic a todos los botones de las barras <nav>
    s.querySelector('[data-salir]').addEventListener('click', e => { e.preventDefault(); salir() });
    bar.insertBefore(s, bar.querySelector('.mmcta'));
  }

  // los menús del header: el «+» de Administración y el del usuario se abren y cierran al tocarlos
  document.addEventListener('click', e => {
    const t = e.target.closest?.('.mmbar .mmplus, .mmbar .mmuser > a');
    document.querySelectorAll('.mmbar .open').forEach(g => { if (!t || !g.contains(t)) { g.classList.remove('open'); g.querySelector('[aria-expanded]')?.setAttribute('aria-expanded', 'false') } });
    if (t) { e.preventDefault(); const g = t.parentElement, on = g.classList.toggle('open'); t.setAttribute('aria-expanded', String(on)) }
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') document.querySelectorAll('.mmbar .open').forEach(g => g.classList.remove('open')) });

  (async () => {
    let e;
    try { e = await estado() } catch (x) { e = {hay: true, usuario: null, rol: null} }
    MM.usuario = e.usuario; MM.rol = e.rol;
    if (pruebas || (e.hay && e.rol)) { P.hidden = true; chip(); fin(MM); return }
    mostrar({nuevo: !e.hay});                     // no se resuelve: la página sigue tapada hasta entrar (recarga)
  })();
})();
