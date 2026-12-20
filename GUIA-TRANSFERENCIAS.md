# Reconocedor de transferencias — Delicias del Rey

Cliente paga a Nequi → el iPhone recibe la notificación → un Atajo la reenvía al
POS → la caja la muestra, la dice en voz alta y la cruza con la venta.

## 1. Servidor

Después de actualizar el POS, muestra la clave que generó el sistema:

```bash
cat /opt/pos-cafeteria/.transfer_token
```

Es una contraseña: quien la tenga puede simular transferencias. No la compartas.
Si se filtra, borra ese archivo y reinicia el POS: se crea una nueva.

## 2. iPhone (requiere iOS 27 y la app Nequi con notificaciones activas)

Los nombres exactos de los menús pueden variar un poco.

1. **Atajos** → nueva automatización → **Cuando recibo una notificación** → app **Nequi**.
2. Agrega la acción **Obtener contenido de URL**:
   - URL: `http://TU_IP/api/transferencias/notificacion` (con `https://` si ya tienes dominio)
   - Método: **POST**
   - Encabezado: `X-Token` = la clave del paso 1
   - Cuerpo **JSON** con dos campos de texto:
     - `titulo` = el **título** de la notificación
     - `mensaje` = el **mensaje** de la notificación
3. Desactiva **Confirmar antes de ejecutar** y, en los ajustes de privacidad del
   atajo, activa **Permitir ejecutar con el iPhone bloqueado**.

El iPhone debe quedar encendido, con internet y con la sesión de Nequi abierta.

## 3. Caja

En el menú lateral toca **🔇 Anunciar transferencias** solo en el equipo que debe
hablar (puede usar un parlante conectado). Al cobrar con **Transferencia** aparecen
las recibidas en las últimas 3 horas por ese monto exacto. Cada una sirve para una
sola venta.

## 4. Prueba

Pide una transferencia pequeña. Si no aparece, revisa los avisos que llegaron pero
no se entendieron (cambia `CLAVE` por la del paso 1):

```bash
curl -H "X-Token: CLAVE" http://127.0.0.1:8000/api/transferencias/sin-reconocer
```

Las reglas de lectura están al inicio de `transferencias.py`.

## Importante

- Si el iPhone omite un aviso, la caja pide confirmar antes de registrar la venta.
  **Verifica siempre en Nequi** ese pago: la ausencia de aviso no prueba que no pagaron.
- El POS usa HTTP sin cifrar. Para que nadie pueda interceptar la clave, conviene
  ponerle dominio y HTTPS.

## Sound box ET389 (pendiente)

El equipo fue entregado por una entidad y apunta a su servidor, así que el POS
todavía no puede enviarle avisos. Pregúntale a esa entidad:

1. ¿El ET389 puede anunciar los pagos que entran a mi cuenta o QR? ¿A cuáles?
2. Si no, ¿pueden liberarlo o permitir cambiar el servidor (MQTT/HTTP) al que se conecta?
3. ¿Entregan el SDK o el protocolo, con el formato del mensaje y las credenciales del equipo?
4. ¿O tienen una API para mandarle un anuncio a mi equipo desde mi sistema?
