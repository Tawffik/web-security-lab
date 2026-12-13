// Station 11 — WebSocket.
//
// The feature: a live order channel. The page opens one socket and subscribes
// to `orders:<id>`; the server pushes updates on that channel.
//
// A WebSocket starts life as an HTTP request with `Upgrade: websocket`, and
// after the 101 the same socket carries frames. Both halves matter:
//
// THE MISSING CHECKS (vulnerable build):
//   1. The handshake never looks at `Origin`. Any page on any site can open a
//      socket to this server, and the browser attaches the session cookie for
//      you. That is cross-site WebSocket hijacking.
//   2. The subscription is not authorized. Whatever channel the client names,
//      the server joins and starts pushing. `orders:1001` is alice's order.
const crypto = require('node:crypto');
const { parseCookies, escapeHtml } = require('../util');
const { html, page } = require('../http');

const GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11';
const PORT = Number(process.env.PORT || 3000);

function acceptKey(key) {
  return crypto.createHash('sha1').update(key + GUID).digest('base64');
}

// One server frame. Text, unmasked, FIN set.
function encodeFrame(text) {
  const data = Buffer.from(text);
  let header;
  if (data.length < 126) {
    header = Buffer.from([0x81, data.length]);
  } else if (data.length < 65536) {
    header = Buffer.alloc(4);
    header[0] = 0x81;
    header[1] = 126;
    header.writeUInt16BE(data.length, 2);
  } else {
    header = Buffer.alloc(10);
    header[0] = 0x81;
    header[1] = 127;
    header.writeBigUInt64BE(BigInt(data.length), 2);
  }
  return Buffer.concat([header, data]);
}

// Client frames are always masked. This reader keeps whatever is left of a
// partial frame and calls back once per complete one.
function frameReader(onFrame) {
  let buffer = Buffer.alloc(0);
  return (chunk) => {
    buffer = Buffer.concat([buffer, chunk]);
    for (;;) {
      if (buffer.length < 2) return;
      const opcode = buffer[0] & 0x0f;
      const masked = (buffer[1] & 0x80) === 0x80;
      let length = buffer[1] & 0x7f;
      let offset = 2;
      if (length === 126) {
        if (buffer.length < 4) return;
        length = buffer.readUInt16BE(2);
        offset = 4;
      } else if (length === 127) {
        if (buffer.length < 10) return;
        length = Number(buffer.readBigUInt64BE(2));
        offset = 10;
      }
      const maskLength = masked ? 4 : 0;
      if (buffer.length < offset + maskLength + length) return;
      const mask = masked ? buffer.subarray(offset, offset + 4) : null;
      const payload = Buffer.from(buffer.subarray(offset + maskLength, offset + maskLength + length));
      if (mask) for (let i = 0; i < payload.length; i += 1) payload[i] ^= mask[i % 4];
      buffer = buffer.subarray(offset + maskLength + length);
      onFrame(opcode, payload);
    }
  };
}

// What the server pushes when someone subscribes.
function channelMessages(db, channel) {
  const id = Number(String(channel).split(':')[1]);
  const order = db.prepare('SELECT * FROM orders WHERE id = ?').get(id);
  if (!order) return null;
  return {
    channel,
    messages: [
      { from: 'shop', text: `Order ${order.id}: ${order.status}` },
      { from: 'shop', text: `Ship to: ${order.address}` }
    ],
    owner_user_id: order.user_id
  };
}

function handleUpgrade(req, socket, head, { db, lab, sessions }) {
  const url = new URL(req.url, 'http://localhost');
  const key = req.headers['sec-websocket-key'];
  if (url.pathname !== '/ws' || !key) {
    socket.write('HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n');
    socket.destroy();
    return;
  }

  const mode = lab.mode('s11', req);
  const origin = String(req.headers.origin || '');

  if (mode === 'naive') {
    const allowed = [`http://localhost:${PORT}`, `http://127.0.0.1:${PORT}`];
    if (!allowed.includes(origin)) {
      socket.write('HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\nOrigin not allowed\n');
      socket.destroy();
      return;
    }
  }

  if (mode === 'fixed') {
    // Fixed: the handshake is a cross-origin request, and it gets the same
    // Origin check any other cross-origin request would get.
    const allowed = [`http://localhost:${PORT}`, `http://127.0.0.1:${PORT}`];
    if (!allowed.includes(origin)) {
      socket.write('HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\nOrigin not allowed\n');
      socket.destroy();
      return;
    }
  }

  const sid = parseCookies(req.headers.cookie).sid;
  const session = sid ? sessions.get(sid) : null;
  const user = session ? db.prepare('SELECT id, tenant_id, email, role FROM users WHERE id = ?').get(session.userId) : null;

  socket.write(
    'HTTP/1.1 101 Switching Protocols\r\n' +
    'Upgrade: websocket\r\n' +
    'Connection: Upgrade\r\n' +
    `Sec-WebSocket-Accept: ${acceptKey(key)}\r\n\r\n`
  );

  const send = (value) => socket.write(encodeFrame(JSON.stringify(value)));

  socket.on('data', frameReader((opcode, payload) => {
    if (opcode === 0x8) { socket.end(); return; }            // close
    if (opcode === 0x9) { socket.write(Buffer.from([0x8a, 0x00])); return; }  // ping -> pong
    if (opcode !== 0x1) return;

    let message;
    try {
      message = JSON.parse(payload.toString('utf8'));
    } catch {
      send({ type: 'error', message: 'frames must be JSON' });
      return;
    }

    if (message.subscribe) {
      const channel = String(message.subscribe);
      const found = channelMessages(db, channel);
      if (!found) {
        send({ type: 'error', message: 'no such channel' });
        return;
      }
      if (mode === 'fixed') {
        // Fixed: the channel has an owner and the owner is the session.
        if (!user) { send({ type: 'error', message: 'login required' }); return; }
        if (found.owner_user_id !== user.id) {
          send({ type: 'error', message: 'not your channel' });
          return;
        }
      }
      // VULNERABLE: the channel name is the whole authorization decision.
      send({ type: 'subscribed', channel, messages: found.messages, build: mode });
      return;
    }

    send({ type: 'echo', got: message, build: mode });
  }));
}

module.exports = function register(router) {
  // The page the viewer uses to open the socket.
  router.get('/ws-demo', (ctx) => {
    html(ctx.res, 200, page('Live order channel', `
      <h1>Live order channel</h1>
      <p>Open a socket, subscribe to a channel, watch what comes back.</p>
      <p>Channel: <input id="channel" value="orders:1001" style="max-width:12rem">
         <button id="go">Subscribe</button></p>
      <pre id="log" class="doc"></pre>
      <script>
        document.getElementById('go').onclick = function () {
          var channel = document.getElementById('channel').value;
          var log = document.getElementById('log');
          var ws = new WebSocket('ws://' + location.host + '/ws');
          ws.onopen = function () { ws.send(JSON.stringify({ subscribe: channel })); };
          ws.onmessage = function (event) { log.textContent += event.data + '\\n'; };
          ws.onerror = function () { log.textContent += 'socket error\\n'; };
        };
      </script>
      <p><small>Signed in as ${escapeHtml(ctx.user ? ctx.user.email : 'nobody')}. Order 1001 is alice's,
      order 2001 is bob's.</small></p>`, ctx.user));
  });
};

module.exports.handleUpgrade = handleUpgrade;
module.exports.encodeFrame = encodeFrame;
module.exports.frameReader = frameReader;
