/* Metromaderas: la entrada a la app. Tres cuentas fijas:

   - "Administración" (rol admin): entra sólo a Administración (pedido, placas, presupuesto, cartera, resumen, ajustes).
   - "CNC" (rol taller): entra sólo a Diseño CNC.
   - "Franco" (rol todo): entra a las dos; para los datos cuenta como administración. Es oculta: no figura en el cartel;
     se entra eligiendo cualquiera de las otras dos y escribiendo su contraseña.

   Inicio es la portada: siempre se ve sin sesión (la madera, la fresa y «Iniciar sesión» arriba a la derecha). Al
   entrar, cada cuenta va a su parte. La sesión es de esta pestaña: una pestaña nueva, o abrir la app de nuevo, pide
   entrar otra vez. Administración o Diseño CNC sin sesión mandan a la portada, y después de entrar se vuelve ahí.

   - En la PC del taller (la app abierta con el arrancador) la contraseña la controla la PC (web/app.py).
   - En la versión web no hay servidor: la controla este archivo con la misma huella (PBKDF2). Frena al que no sabe la
     contraseña, pero alguien que sepa usar las herramientas del navegador podría pasarla.

   window.MM: {usuario, rol, server, listo (promesa), entrar({ir}), salir(), usuarios()}. Se carga justo después de la
   barra .mmbar, sin defer: tapa la página antes de que se vea. */
(() => {
  const SRC = document.currentScript.src, API = new URL('../api/mm/', SRC).href;
  const LS_S = 'mm_sesion', TAB = 'mm_tab', HORAS = 12;
  const pruebas = navigator.webdriver;          // las pruebas automáticas de la app no pasan por la portada
  const CUENTAS = {
    administracion: {nombre: 'Administración', rol: 'admin', sal: 'bW0tYWRtLXRhbGxlcg==', hash: 'd92O8nzQZCibqeUWH830C+7UXqOYJ9VK7rlhVDHIjqM='},
    cnc: {nombre: 'CNC', rol: 'taller', sal: 'bW0tY25jLXRhbGxlcg==', hash: 'KHiyfgI/rICnmwMSSBLJnvoIj/GN9Im1fz8KIkNuFmU='},
    franco: {nombre: 'Franco', rol: 'todo', oculta: true, sal: 'bW0tZnJhbmNvLXRhbGxlcg==', hash: 'lNz4KXgWliDgSzjH86/MmTpLJleEZrEeTe6kFO9U+7o='},
  };
  const PORTADA = new URL('../inicio/', SRC), ADMIN = new URL('../admin/', SRC), CNC = new URL('../', SRC);
  const casa = rol => (rol === 'taller' ? CNC : ADMIN).href;
  const puede = (rol, parte) => rol === 'todo' || parte === (rol === 'admin' ? 'adm' : 'cnc');
  const parteDe = u => { const p = new URL(u, location.href).pathname; return p.startsWith(PORTADA.pathname) ? 'inicio' : p.startsWith(ADMIN.pathname.replace(/\/$/, '')) ? 'adm' : 'cnc' };
  const bienv = !!document.getElementById('cintas');   // Inicio: la portada, sobre la madera animada
  const aqui = bienv ? 'inicio' : parteDe(location.href);

  let fin; const listo = new Promise(r => fin = r);
  const MM = window.MM = {usuario: null, rol: null, server: false, listo, entrar, salir, usuarios,
    guardarUsuario: async () => { throw new Error('Las cuentas son fijas: Administración y CNC') }, borrarUsuario: async () => { throw new Error('Las cuentas son fijas') }};

  const lsGet = (st, k, d) => { try { return JSON.parse(st.getItem(k)) ?? d } catch (e) { return d } };
  const b64 = u => btoa(String.fromCharCode(...new Uint8Array(u)));
  const clave = s => s.trim().toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  async function hash(c, sal) {
    const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(c), 'PBKDF2', false, ['deriveBits']);
    return b64(await crypto.subtle.deriveBits({name: 'PBKDF2', salt: Uint8Array.from(atob(sal), x => x.charCodeAt(0)), iterations: 200000, hash: 'SHA-256'}, k, 256));
  }
  async function pide(ruta, cuerpo) {
    const r = await fetch(API + ruta, cuerpo === undefined ? {cache: 'no-store'} :
      {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(cuerpo)});
    let j = null; try { j = await r.json() } catch (e) {}
    if (!r.ok) throw new Error(j?.detail || 'Error ' + r.status);
    return j;
  }
  const espera = ms => new Promise(r => setTimeout(r, ms));

  async function estado() {                       // → {usuario, rol} de esta pestaña, o nulls
    try { const r = await fetch(API + 'ping', {cache: 'no-store'}); MM.server = r.ok && (await r.json()).ok === true } catch (e) { MM.server = false }
    if (!sessionStorage.getItem(TAB)) return {usuario: null, rol: null};
    if (MM.server) { const a = await pide('acceso'); return {usuario: a.usuario, rol: a.rol} }
    const s = lsGet(sessionStorage, LS_S, null), yo = s && s.hasta > Date.now() && CUENTAS[s.k];
    return {usuario: yo ? yo.nombre : null, rol: yo ? yo.rol : null};
  }
  async function login(usuario, c) {
    let r;
    if (MM.server) r = await pide('entrar', {usuario, clave: c});
    else {
      let k = clave(usuario), u = CUENTAS[k];
      if (!u || await hash(c, u.sal) !== u.hash) {                // la cuenta oculta entra con cualquiera de las otras dos
        const h = Object.entries(CUENTAS).filter(([, x]) => x.oculta); k = null;
        for (const [kk, x] of h) if (await hash(c, x.sal) === x.hash) { k = kk; break }
        if (!k) { await espera(1200); throw new Error('Contraseña incorrecta') }
        u = CUENTAS[k];
      }
      sessionStorage.setItem(LS_S, JSON.stringify({k, hasta: Date.now() + HORAS * 3600e3}));
      r = {usuario: u.nombre, rol: u.rol};
    }
    sessionStorage.setItem(TAB, '1');
    return r;
  }
  async function salir() {
    if (MM.server) { try { await pide('salir', {}) } catch (e) {} for (const k of ['mm_clientes', 'mm_presus', 'mm_gastos']) localStorage.removeItem(k) }
    sessionStorage.removeItem(LS_S); sessionStorage.removeItem(TAB);
    location.replace(PORTADA.href);
  }
  async function usuarios() { return Object.values(CUENTAS).filter(u => !u.oculta).map(u => ({usuario: u.nombre, rol: u.rol})) }
  // desde Administración o Diseño CNC: se entra por la portada y después se vuelve a esta página
  function entrar(op = {}) {
    const u = new URL(PORTADA.href); const v = new URL(location.href);
    if (op.ir) v.hash = '#' + op.ir;
    u.searchParams.set('volver', v.href); location.replace(u.href);
  }
  // a dónde ir después de entrar (sólo páginas de esta misma app)
  const volver = () => { try { const q = new URLSearchParams(location.search).get('volver'); if (!q) return null; const v = new URL(q, location.href); return v.origin === location.origin ? v.href : null } catch (x) { return null } };

  /* ---------- estilos: la portada, el botón «Iniciar sesión» y qué ve cada cuenta ---------- */
  const css = document.createElement('style');
  css.textContent = `
.mmbar .mmnav a.tab[href$="inicio/"]{display:none}
html.mm-rol-admin .mmbar [data-sec=cnc],html.mm-rol-cnc .mmbar [data-sec=adm]{display:none}
html.mm-fuera .mmbar .mmnav,html.mm-fuera .mmbar .mmcta:not(.mmentrar),html.mm-fuera .mmbar .mmuser{display:none}
.mmbar .mmentrar{margin-left:auto;animation:mmSube .9s cubic-bezier(.2,.75,.2,1) 2s both}
.mmbar .mmentrar::before{display:none}
#mmTapa{position:fixed;inset:0;z-index:2147483000;background:#141312}
#mmP{position:fixed;inset:0;z-index:2147483000;display:grid;place-items:center;padding:20px;overflow:auto;font-family:Jost,Inter,system-ui,sans-serif;color:#f0f0f0;
 background:radial-gradient(42% 48% at 50% 52%,rgb(255 147 30/.13),transparent 72%),rgb(8 7 6/.5);animation:mmIn .5s ease both}
#mmP[hidden]{display:none}
#mmP .card{position:relative;width:min(430px,100%);padding:38px 34px 28px;border-radius:24px;border:1px solid rgb(255 255 255/.1);border-top-color:rgb(255 200 140/.28);
 background:linear-gradient(160deg,rgb(40 34 29/.66),rgb(16 14 12/.78));-webkit-backdrop-filter:blur(22px) saturate(1.25);backdrop-filter:blur(22px) saturate(1.25);
 box-shadow:0 30px 80px rgb(0 0 0/.55),0 0 0 1px rgb(0 0 0/.25),0 0 90px -20px rgb(255 147 30/.35),inset 0 1px 0 rgb(255 255 255/.06);
 animation:mmCard .9s cubic-bezier(.2,.75,.2,1) both}
#mmP .card>*{animation:mmSube .7s cubic-bezier(.2,.75,.2,1) both;animation-delay:calc(.15s + var(--i,0) * 70ms)}
#mmP .cerrar{position:absolute;right:14px;top:12px;width:34px;height:34px;border:0;border-radius:10px;background:transparent;color:#a69f97;font:400 20px/1 system-ui;cursor:pointer}
#mmP .cerrar:hover{background:rgb(255 255 255/.08);color:#fff}
#mmP .hola{text-align:center;font:500 12px "JetBrains Mono",ui-monospace,monospace;letter-spacing:.16em;text-transform:uppercase;color:#ffb35c;margin:2px 0 8px}
#mmP .logo{display:flex;justify-content:center;color:#fff;margin-bottom:6px}#mmP .logo svg{height:50px;width:auto}#mmP .iso{fill:#fff}
#mmP .lema{text-align:center;color:#cbbfb2;font-size:15px;letter-spacing:.04em;margin:0 0 24px}
#mmP h1{font:700 26px/1.2 "Nunito Sans",Jost,system-ui,sans-serif;letter-spacing:-.015em;text-align:center;margin:0 0 6px;max-width:none}
#mmP p.sub{margin:0 0 18px;color:#bdb3a8;font-size:14px;line-height:1.45;text-align:center}
#mmP .cuentas{display:grid;grid-template-columns:1fr 1fr;gap:4px;margin:0 0 6px;border:0;padding:4px;border-radius:14px;background:rgb(0 0 0/.3);border:1px solid rgb(255 255 255/.08)}
#mmP .cuentas legend{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
#mmP .cuenta{position:relative;display:block;margin:0;padding:11px 8px;border-radius:10px;text-align:center;font:600 15px Jost,system-ui,sans-serif;color:#cfc7bd;cursor:pointer;transition:background .2s,color .2s}
#mmP .cuenta:hover{color:#fff}
#mmP .cuenta input{position:absolute;opacity:0;pointer-events:none}
#mmP .cuenta:has(input:checked){background:#ff931e;color:#231a10;box-shadow:0 6px 18px -8px rgb(255 140 0/.8)}
#mmP .cuenta:has(input:focus-visible){outline:2px solid #ff931e;outline-offset:2px}
#mmP label.lc{display:block;font-size:13px;color:#cfcfcf;margin:14px 0 5px}
#mmP input[type=password]{width:100%;box-sizing:border-box;font:16px Jost,Inter,system-ui,sans-serif;padding:12px 13px;border-radius:12px;border:1px solid rgb(255 255 255/.12);background:rgb(0 0 0/.28);color:#fff;transition:border-color .2s,background .2s}
#mmP input[type=password]:focus{outline:2px solid #ff931e;outline-offset:1px;border-color:#ff931e;background:rgb(0 0 0/.4)}
#mmP .oculto{position:absolute;width:1px;height:1px;opacity:0;pointer-events:none}
#mmP .err{color:#ffb4a0;min-height:1.3em;font-size:14px;margin:10px 0 0}
#mmP button.go{width:100%;margin-top:12px;font:600 16px Jost,Inter,system-ui,sans-serif;padding:12px;border-radius:12px;border:0;cursor:pointer;color:#231a10;
 background:linear-gradient(180deg,#ffa53d,#ff8a00);box-shadow:0 10px 26px -8px rgb(255 140 0/.7);transition:transform .15s,filter .2s}
#mmP button.go:hover{filter:brightness(1.06);transform:translateY(-1px)}#mmP button.go:disabled{opacity:.6;cursor:wait}
#mmP .nota{font-size:12px;color:#8b8580;margin:16px 0 0;line-height:1.45;text-align:center}
#mmP.chau{animation:mmOut .4s ease both}
@keyframes mmIn{from{opacity:0}}
@keyframes mmCard{from{opacity:0;transform:translateY(18px) scale(.97);filter:blur(8px)}}
@keyframes mmSube{from{opacity:0;transform:translateY(8px)}}
@keyframes mmOut{to{opacity:0}}
@media (prefers-reduced-motion:reduce){#mmP,#mmP .card,#mmP .card>*,.mmbar .mmentrar{animation-duration:.01s;animation-delay:0s}}`;
  document.head.appendChild(css);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const logo = () => { const t = document.querySelector('#mmLogoFull'), s = document.querySelector('.mmbar .mmlogo svg'); return t ? t.innerHTML : s ? s.outerHTML : '<b style="font-size:28px">metromaderas</b>' };
  const saludo = () => { const h = new Date().getHours(); return h >= 5 && h < 13 ? 'Buen día' : h >= 13 && h < 20 ? 'Buenas tardes' : 'Buenas noches' };

  // fuera de la portada, la página queda tapada hasta saber quién entró
  const tapa = document.createElement('div'); tapa.id = 'mmTapa';
  if (!pruebas && !bienv) document.body.appendChild(tapa);
  const P = document.createElement('div'); P.id = 'mmP'; P.hidden = true;
  document.body.appendChild(P);

  /* ---------- el cartel para entrar (sólo en la portada) ---------- */
  function cartel(destino) {
    const dest = destino || volver();
    const pre = dest && parteDe(dest) === 'cnc' ? 'cnc' : dest && parteDe(dest) === 'adm' ? 'administracion' : (CUENTAS[localStorage.getItem('mm_ultima')] && !CUENTAS[localStorage.getItem('mm_ultima')].oculta ? localStorage.getItem('mm_ultima') : 'administracion');
    P.innerHTML = `<form class="card" autocomplete="on" novalidate>
      <button class="cerrar" type="button" aria-label="Cerrar">✕</button>
      <p class="hola">${saludo()}</p>
      <div class="logo">${logo()}</div><p class="lema">Carpintería a medida</p>
      <h1>Bienvenido al taller</h1><p class="sub">Elegí la cuenta y escribí la contraseña.</p>
      <fieldset class="cuentas"><legend>Cuenta</legend>${Object.entries(CUENTAS).filter(([, u]) => !u.oculta).map(([k, u]) =>
        `<label class="cuenta"><input type="radio" name="cuenta" value="${k}"${k === pre ? ' checked' : ''}>${esc(u.nombre)}</label>`).join('')}</fieldset>
      <input class="oculto" id="mmU" name="username" autocomplete="username" tabindex="-1" aria-hidden="true">
      <label class="lc" for="mmC">Contraseña</label><input id="mmC" name="password" type="password" autocomplete="current-password" required>
      <p class="err" role="alert"></p>
      <button class="go" type="submit">Entrar</button>
      ${!MM.server ? '<p class="nota">Versión web: los datos quedan en este navegador.</p>' : ''}
    </form>`;
    [...P.querySelector('form').children].forEach((c, i) => c.style.setProperty('--i', i));
    P.classList.remove('chau'); P.hidden = false;
    const f = P.querySelector('form'), err = P.querySelector('.err'), go = P.querySelector('.go');
    const cuenta = () => f.querySelector('input[name=cuenta]:checked')?.value || 'administracion';
    const sync = () => { f.mmU.value = CUENTAS[cuenta()].nombre };
    sync(); f.querySelectorAll('input[name=cuenta]').forEach(r => r.addEventListener('change', () => { sync(); err.textContent = ''; f.mmC.focus() }));
    const cerrar = () => { P.hidden = true; document.removeEventListener('keydown', tecla) };
    const tecla = e => { if (e.key === 'Escape') cerrar() };
    document.addEventListener('keydown', tecla);
    P.querySelector('.cerrar').addEventListener('click', cerrar);
    P.onclick = e => { if (e.target === P) cerrar() };
    f.onsubmit = async e => {
      e.preventDefault(); err.textContent = '';
      if (!f.mmC.value) return err.textContent = 'Escribí la contraseña', f.mmC.focus();
      go.disabled = true;
      try {
        const r = await login(CUENTAS[cuenta()].nombre, f.mmC.value);
        localStorage.setItem('mm_ultima', cuenta());   // el botón elegido (la oculta nunca se recuerda)
        P.classList.add('chau'); await espera(380);
        // a la página pedida si es de su parte; si no, a la de su cuenta
        location.replace(dest && puede(r.rol, parteDe(dest)) ? dest : casa(r.rol));
      } catch (x) { err.textContent = x.message === 'Usuario o contraseña incorrectos' ? 'Contraseña incorrecta' : x.message; go.disabled = false; f.mmC.select() }
    };
    setTimeout(() => f.mmC.focus({preventScroll: true}), 60);
  }

  function chip() {
    const bar = document.querySelector('.mmbar'); if (!bar || !MM.usuario) return;
    const s = document.createElement('span'); s.className = 'mmuser';
    const rol = MM.rol === 'admin' ? 'Administración' : MM.rol === 'todo' ? 'Administración y Diseño CNC' : 'Diseño CNC';
    s.innerHTML = `<a href="#" role="button" aria-label="Cuenta ${esc(MM.usuario)}" aria-expanded="false" title="${esc(MM.usuario)}">${esc(MM.usuario.trim().charAt(0).toUpperCase() || '·')}</a>
      <span class="mmdrop"><span class="quien"><b>${esc(MM.usuario)}</b><small>${rol}</small></span><a href="#" data-salir="1" title="Cerrar la sesión">Salir</a></span>`;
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

  /* ---------- la portada: siempre sin sesión ---------- */
  function portada() {
    sessionStorage.removeItem(TAB); sessionStorage.removeItem(LS_S);
    document.documentElement.classList.add('mm-fuera');
    const bar = document.querySelector('.mmbar');
    if (bar && !bar.querySelector('.mmentrar')) {
      const b = document.createElement('a'); b.className = 'mmcta mmentrar'; b.href = '#'; b.textContent = 'Iniciar sesión';
      b.addEventListener('click', e => { e.preventDefault(); cartel() });
      bar.appendChild(b);
    }
    // los accesos de la portada piden entrar y después llevan a donde iban
    document.addEventListener('click', e => {
      const a = e.target.closest?.('main a[href]'); if (!a || e.ctrlKey || e.metaKey) return;
      e.preventDefault(); cartel(a.href);
    });
    if (volver()) setTimeout(() => { if (P.hidden) cartel() }, 2000);   // venía de otra página: a los 2 s, el cartel solo
  }

  (async () => {
    if (pruebas) { MM.usuario = ''; MM.rol = 'admin'; fin(MM); if (bienv) portada(); return }
    let e;
    try { e = await estado() } catch (x) { e = {usuario: null, rol: null} }
    if (bienv) { portada(); return }              // la portada no se resuelve: no hay sesión acá
    if (!e.rol) return entrar();
    if (!puede(e.rol, aqui)) return location.replace(casa(e.rol));   // cada cuenta, en su parte
    MM.usuario = e.usuario; MM.rol = e.rol;
    if (e.rol !== 'todo') document.documentElement.classList.add(e.rol === 'admin' ? 'mm-rol-admin' : 'mm-rol-cnc');
    document.querySelectorAll('.mmbar .mmlogo').forEach(a => { a.href = casa(e.rol) });
    chip(); tapa.remove(); fin(MM);
  })();
})();

/* Versión nueva: cuando la app del taller se actualiza sola, cada página lo nota (pregunta cada 30 s) y se recarga
   sola en cuanto no hay nadie escribiendo ni nada sin guardar. Diseño CNC sólo avisa, porque puede tener un modelo
   abierto: ahí se recarga con el botón. En la versión web (sin la app del taller) no hace nada. */
(() => {
  const API = new URL('../api/mm/', document.currentScript.src).href;
  const cnc = !document.getElementById('cintas') && !/\/(admin|inicio)\/?$/.test(location.pathname);
  let v0 = null, nueva = false, ultTecla = 0, aviso = null;
  addEventListener('keydown', () => { ultTecla = Date.now() }, true);
  addEventListener('input', () => { ultTecla = Date.now() }, true);
  const quieto = () => {
    const a = document.activeElement, escribe = a && /^(INPUT|TEXTAREA)$/.test(a.tagName) && a.type !== 'checkbox' && a.value;
    const pagina = typeof window.mmPuedeRecargar === 'function' ? window.mmPuedeRecargar() : true;
    return !escribe && Date.now() - ultTecla > 8000 && pagina && !document.querySelector('.ov.on, dialog[open]');
  };
  function avisar() {
    if (aviso) return;
    aviso = document.createElement('div');
    aviso.setAttribute('role', 'status');
    aviso.style.cssText = 'position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:99999;background:#ff931e;color:#1d1d1d;font:500 15px Jost,system-ui,sans-serif;padding:10px 12px 10px 16px;border-radius:10px;box-shadow:0 6px 24px rgb(0 0 0/.35);display:flex;gap:12px;align-items:center';
    aviso.innerHTML = `<span>Hay una versión nueva del programa.${cnc ? '' : ' Se recarga sola cuando dejes de escribir.'}</span>`;
    const b = document.createElement('button');
    b.textContent = 'Recargar ahora';
    b.style.cssText = 'font:600 14px Jost,system-ui,sans-serif;border:0;border-radius:7px;padding:6px 12px;background:#1d1d1d;color:#fff;cursor:pointer';
    b.onclick = () => recargar(true);
    aviso.appendChild(b); document.body.appendChild(aviso);
  }
  async function recargar(ya) {
    if (!ya && (cnc || !quieto())) return;
    try { if (typeof window.mmAntesDeRecargar === 'function') await window.mmAntesDeRecargar() } catch (e) {}
    location.reload();
  }
  async function ver() {
    try {
      const r = await fetch(API + 'version', {cache: 'no-store'});
      if (!r.ok) return;
      const j = await r.json();
      if (!j || !j.version) return;
      if (v0 === null) { v0 = j.version; return }
      if (j.version !== v0) nueva = true;
    } catch (e) { return }                       // el servidor se está reiniciando: se prueba en un rato
    if (nueva) { avisar(); recargar(false) }
  }
  ver(); setInterval(ver, 30000);
  setInterval(() => { if (nueva) recargar(false) }, 3000);
})();
