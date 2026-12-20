"""Reconocedor de transferencias recibidas (Nequi).

El iPhone que tiene Nequi reenvía el texto de cada notificación a
POST /api/transferencias/notificacion. Aquí se extraen el monto y el remitente,
y la caja muestra, anuncia y cruza la transferencia con la venta.
Ver GUIA-TRANSFERENCIAS.md.
"""
import hmac
import os
import re
import secrets

from flask import Blueprint, jsonify, request

# Ventana en la que una transferencia sin usar se ofrece para cobrar una venta.
HORAS_VIGENCIA = 3
# Un mismo texto repetido en este lapso es la misma notificación enviada dos veces.
SEGUNDOS_DUPLICADO = 8

_CIFRA = r'(\d{1,3}(?:[.,]\d{3})+|\d+)(?:[.,]\d{1,2})?(?!\d)'
_MONTO = re.compile(r'\$\s*' + _CIFRA + r'|(?<![\d.,])' + _CIFRA + r'\s*(?:pesos|COP)\b', re.IGNORECASE)
_RECIBIDA = re.compile(
    r'\b(?:recibiste|te\s+(?:envi[oó]|enviaron|pag[oó]|pagaron|mand[oó]|mandaron|'
    r'pas[oó]|pasaron|transfiri[oó]|transfirieron|lleg[oó]|llegaron|consign[oó]|consignaron))(?!\w)',
    re.IGNORECASE)
_SALIENTE = re.compile(
    r'\b(?:enviaste|pagaste|retiraste|transferiste|mandaste|compraste|recargaste)\b',
    re.IGNORECASE)
_NOMBRE = r"([^\W\d_][^\d$.,;:!¡?¿\n]{1,60}?)"
_REMITENTE = (
    re.compile(r'(?:^|[.!:\n]\s*)' + _NOMBRE + r'\s+te\s+(?:envi|pag|mand|pas|transfiri|consign)', re.IGNORECASE),
    re.compile(r'\bde(?:\s+parte\s+de)?\s+' + _NOMBRE + r'(?=\s+(?:por|en|a|el|con|desde)\b|[.,;:!\n]|$)', re.IGNORECASE),
)


def interpretar(titulo, mensaje):
    """Devuelve ('recibida', monto, remitente), ('saliente', ...) o ('desconocida', ...)."""
    texto = f'{titulo}\n{mensaje}'.strip()
    if _SALIENTE.search(texto):
        return 'saliente', None, ''
    monto = _MONTO.search(texto)
    if not monto or not _RECIBIDA.search(texto):
        return 'desconocida', None, ''
    valor = int(re.sub(r'\D', '', monto.group(1) or monto.group(2)))
    if valor <= 0:
        return 'desconocida', None, ''
    # El título suele ser "Nequi": el nombre se busca solo en el mensaje.
    for patron in _REMITENTE:
        m = patron.search(mensaje)
        if m:
            return 'recibida', valor, m.group(1).strip()
    return 'recibida', valor, ''


def crear_tablas(conn):
    conn.execute("""
    CREATE TABLE IF NOT EXISTS transferencias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        monto INTEGER,
        remitente TEXT NOT NULL DEFAULT '',
        texto TEXT NOT NULL,
        reconocida INTEGER NOT NULL DEFAULT 1,
        sale_id INTEGER,
        created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    )""")


def leer_o_crear_token(ruta):
    try:
        with open(ruta) as f:
            return f.read().strip()
    except FileNotFoundError:
        token = secrets.token_urlsafe(32)
        with os.fdopen(os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as f:
            f.write(token + '\n')
        return token


def crear_blueprint(get_db, ruta_token):
    bp = Blueprint('transferencias', __name__)
    token = leer_o_crear_token(ruta_token)

    def autorizado():
        return hmac.compare_digest(request.headers.get('X-Token', '').encode(), token.encode())

    @bp.route('/api/transferencias/notificacion', methods=['POST'])
    def recibir():
        if not autorizado():
            return jsonify({'error': 'Token inválido'}), 401
        d = request.get_json(silent=True)
        if not isinstance(d, dict):
            return jsonify({'error': 'Se esperaba JSON con "titulo" y "mensaje"'}), 400
        titulo = str(d.get('titulo') or '').strip()[:200]
        mensaje = str(d.get('mensaje') or '').strip()[:1000]
        if not titulo and not mensaje:
            return jsonify({'error': 'La notificación llegó vacía'}), 400

        tipo, monto, remitente = interpretar(titulo, mensaje)
        if tipo == 'saliente':
            return jsonify({'ok': True, 'resultado': 'ignorada (dinero que salió)'})

        texto = f'{titulo}\n{mensaje}'.strip()
        with get_db() as conn:
            conn.execute('BEGIN IMMEDIATE')
            repetida = conn.execute(
                "SELECT id FROM transferencias WHERE texto=? AND created_at >= datetime('now','localtime',?)",
                (texto, f'-{SEGUNDOS_DUPLICADO} seconds')).fetchone()
            if repetida:
                return jsonify({'ok': True, 'resultado': 'duplicada', 'id': repetida['id']})
            cur = conn.execute(
                'INSERT INTO transferencias (monto,remitente,texto,reconocida) VALUES (?,?,?,?)',
                (monto, remitente, texto, int(tipo == 'recibida')))
        return jsonify({'ok': True, 'resultado': tipo, 'id': cur.lastrowid,
                        'monto': monto, 'remitente': remitente})

    @bp.route('/api/transferencias/pendientes', methods=['GET'])
    def pendientes():
        with get_db() as conn:
            filas = conn.execute(
                """SELECT id, monto, remitente, created_at FROM transferencias
                   WHERE reconocida=1 AND sale_id IS NULL
                     AND created_at >= datetime('now','localtime',?) ORDER BY id DESC""",
                (f'-{HORAS_VIGENCIA} hours',)).fetchall()
            activo = conn.execute('SELECT 1 FROM transferencias WHERE reconocida=1 LIMIT 1').fetchone()
        return jsonify({'activo': bool(activo), 'pendientes': [dict(f) for f in filas]})

    @bp.route('/api/transferencias/sin-reconocer', methods=['GET'])
    def sin_reconocer():
        """Avisos que no se pudieron interpretar, para ajustar las reglas."""
        if not autorizado():
            return jsonify({'error': 'Token inválido'}), 401
        with get_db() as conn:
            filas = conn.execute('SELECT id, texto, created_at FROM transferencias '
                                 'WHERE reconocida=0 ORDER BY id DESC LIMIT 50').fetchall()
        return jsonify([dict(f) for f in filas])

    return bp
