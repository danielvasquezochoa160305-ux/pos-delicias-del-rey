// ═══════════════════════════════════════════════════════
//  TRANSFERENCIAS RECIBIDAS (Nequi) — aviso, voz y cruce con la venta
//  Usa fmt, esc, toast y getCartTotal de app.js
// ═══════════════════════════════════════════════════════
let _transferencias = [];        // recibidas y aún sin usar en una venta
let _transferActivas = false;    // true cuando ya llegó al menos una
let _transferUltimoId = null;    // null = primera consulta (no anunciar lo viejo)
let _transferElegida = null;
let _transferManual = false;     // true si la eligió el cajero, no el sistema
let _transferAvisoTimer = null;

// La voz se activa por equipo, para que hable solo el computador de la caja.
const _vozActiva = () => localStorage.getItem('vozTransferencias') === '1';

function _pintarBotonVoz() {
  document.getElementById('btn-voz-transferencias').textContent =
    _vozActiva() ? '🔊 Anunciando transferencias' : '🔇 Anunciar transferencias';
}

function alternarVozTransferencias() {
  localStorage.setItem('vozTransferencias', _vozActiva() ? '0' : '1');
  _pintarBotonVoz();
  // El clic también le da permiso al navegador para reproducir voz.
  if (_vozActiva()) _hablar('Anuncio de transferencias activado');
  else speechSynthesis.cancel();
}

function _hablar(texto) {
  const u = new SpeechSynthesisUtterance(texto);
  const voces = speechSynthesis.getVoices();
  u.voice = voces.find(v => v.lang.replace('_', '-') === 'es-CO') ||
            voces.find(v => v.lang.startsWith('es')) || null;
  u.lang = u.voice?.lang || 'es-CO';
  speechSynthesis.speak(u);
}

function _anunciar(nuevas) {
  const aviso = document.getElementById('transfer-aviso');
  aviso.innerHTML = nuevas.map(t =>
    `<div><strong>${fmt(t.monto)}</strong> ${t.remitente ? 'de ' + esc(t.remitente) : 'recibidos'}</div>`).join('');
  aviso.classList.add('show');
  clearTimeout(_transferAvisoTimer);
  _transferAvisoTimer = setTimeout(() => aviso.classList.remove('show'), 8000);
  if (_vozActiva()) {
    nuevas.forEach(t => _hablar(
      `Transferencia recibida por ${t.monto} pesos${t.remitente ? ', de ' + t.remitente : ''}`));
  }
}

async function consultarTransferencias() {
  try {
    const r = await api('GET', '/api/transferencias/pendientes');
    const previo = _transferUltimoId;
    _transferActivas = r.activo;
    _transferencias = r.pendientes;
    _transferUltimoId = Math.max(previo || 0, ...r.pendientes.map(t => t.id));
    if (previo !== null) {
      const nuevas = r.pendientes.filter(t => t.id > previo).reverse();
      if (nuevas.length) _anunciar(nuevas);
    }
    if (document.getElementById('modal-cobro').classList.contains('open')) actualizarCobroTransferencia();
  } catch (e) { console.error('Transferencias:', e); }
  setTimeout(consultarTransferencias, 3000);
}

// ── Cobro ──
const transferenciasActivas = () => _transferActivas;
const transferenciaElegida = () => _transferElegida || undefined;

function _candidatas() {
  const total = Math.round(getCartTotal());
  return _transferencias.filter(t => t.monto === total);
}

function actualizarCobroTransferencia() {
  const metodo = document.querySelector('.pay-method-btn.active')?.dataset.method;
  const seccion = document.getElementById('cobro-transferencia-section');
  const visible = metodo === 'transferencia' && _transferActivas;
  seccion.style.display = visible ? 'block' : 'none';
  if (!visible) { _transferElegida = null; _transferManual = false; return; }

  const lista = _candidatas();
  // Con una sola coincidencia se elige sola; con varias decide el cajero.
  if (!_transferManual || !lista.some(t => t.id === _transferElegida)) {
    _transferManual = false;
    _transferElegida = lista.length === 1 ? lista[0].id : null;
  }
  document.getElementById('cobro-transferencias').innerHTML = lista.length
    ? lista.map(t => `
        <button type="button" class="transfer-opcion ${t.id === _transferElegida ? 'active' : ''}" onclick="elegirTransferencia(${t.id})">
          <span>${t.id === _transferElegida ? '✓ ' : ''}${esc(t.remitente || 'Sin nombre')}</span>
          <span>${fmt(t.monto)} · ${esc(t.created_at.slice(11, 16))}</span>
        </button>`).join('')
    : `<div class="transfer-espera">Esperando una transferencia por ${fmt(getCartTotal())}…</div>`;
}

function elegirTransferencia(id) {
  _transferElegida = id;
  _transferManual = true;
  actualizarCobroTransferencia();
}

document.addEventListener('DOMContentLoaded', () => {
  _pintarBotonVoz();
  consultarTransferencias();
});
