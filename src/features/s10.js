// Station 10 — File upload.
//
// The feature: a seller uploads a product photo. The browser sends it as
// multipart/form-data, which is just a boundary string with parts between it.
//
// THE MISSING CHECKS (vulnerable build):
//   1. The file name comes from the client and is joined to the upload folder.
//      "../secret.txt" writes outside it; "../../public/x.html" writes into the
//      web root.
//   2. The stored type is whatever the client claimed, and the file is served
//      inline, so an uploaded .html or .svg runs as a page on this origin.
//   3. Nothing limits the size or the extension.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { json, html, page, send } = require('../http');
const { escapeHtml } = require('../util');

const DATA_DIR = process.env.DATA_DIR || path.join(__dirname, '..', '..', 'data', 'default');
const UPLOAD_DIR = path.join(DATA_DIR, 'uploads');
const ALLOWED_EXT = ['.png', '.jpg', '.jpeg', '.pdf'];

// The client's claimed type, kept so /uploads can hand it back. A real app
// would store this in a table; a Map is enough here and it is visible.
const claimedTypes = new Map();

// multipart/form-data: parts separated by "--<boundary>", each part a few
// headers, a blank line, then bytes. Thirty lines, no library.
function parseMultipart(raw, contentType) {
  const match = /boundary=(?:"([^"]+)"|([^;]+))/i.exec(String(contentType || ''));
  if (!raw || !match) return [];
  const boundary = Buffer.from('--' + (match[1] || match[2]).trim());
  const parts = [];
  let at = raw.indexOf(boundary);
  while (at !== -1) {
    const next = raw.indexOf(boundary, at + boundary.length);
    if (next === -1) break;
    // Skip the boundary and its trailing CRLF, and drop the CRLF before the next one.
    const chunk = raw.subarray(at + boundary.length + 2, next - 2);
    const split = chunk.indexOf('\r\n\r\n');
    if (split !== -1) {
      const head = chunk.subarray(0, split).toString('utf8');
      parts.push({
        name: (/name="([^"]*)"/i.exec(head) || [])[1] || '',
        filename: (/filename="([^"]*)"/i.exec(head) || [])[1],
        type: ((/content-type:\s*([^\r\n]+)/i.exec(head) || [])[1] || 'application/octet-stream').trim(),
        data: chunk.subarray(split + 4)
      });
    }
    at = next;
  }
  return parts;
}

module.exports = function register(router, { lab }) {
  fs.mkdirSync(UPLOAD_DIR, { recursive: true });

  router.get('/upload', (ctx) => {
    html(ctx.res, 200, page('Upload', `
      <h1>Product photo</h1>
      <form method="post" action="/upload" enctype="multipart/form-data">
        <label>File <input type="file" name="file"></label>
        <button>Upload</button>
      </form>
      <p><small>Sent as multipart/form-data. Try a .png first, then read
      <code>src/features/s10.js</code>.</small></p>`, ctx.user));
  });

  router.post('/upload', (ctx) => {
    const parts = parseMultipart(ctx.raw, ctx.req.headers['content-type']);
    const file = parts.find((p) => p.name === 'file' && p.filename);
    if (!file) return json(ctx.res, 400, { error: 'no file in the form' });
    const mode = lab.mode('s10', ctx.req);

    if (mode === 'naive') {
      // THE FIX THAT FAILS: the extension allowlist was added, and the client's
      // file name is still the path. "../secret.png" is a png, so it passes.
      const ext = path.extname(file.filename).toLowerCase();
      if (!ALLOWED_EXT.includes(ext)) {
        return json(ctx.res, 400, { error: 'only ' + ALLOWED_EXT.join(', ') + ' are accepted' });
      }
      const target = path.join(UPLOAD_DIR, file.filename);
      fs.mkdirSync(path.dirname(target), { recursive: true });
      fs.writeFileSync(target, file.data);
      claimedTypes.set(path.basename(file.filename), file.type);
      return json(ctx.res, 201, { stored: target, url: '/uploads/' + file.filename, bytes: file.data.length, build: 'naive' });
    }

    if (mode === 'fixed') {
      // Fixed: the client's name is used for one thing only, the extension, and
      // only from the allowlist. The stored name is generated here, and the
      // path is resolved and checked against the folder.
      const ext = path.extname(file.filename).toLowerCase();
      if (!ALLOWED_EXT.includes(ext)) {
        return json(ctx.res, 400, { error: 'only ' + ALLOWED_EXT.join(', ') + ' are accepted' });
      }
      if (file.data.length > 2 * 1024 * 1024) return json(ctx.res, 400, { error: 'file too large' });
      const stored = crypto.randomBytes(6).toString('hex') + ext;
      const target = path.resolve(UPLOAD_DIR, stored);
      if (!target.startsWith(path.resolve(UPLOAD_DIR) + path.sep)) {
        return json(ctx.res, 400, { error: 'bad path' });
      }
      fs.writeFileSync(target, file.data);
      return json(ctx.res, 201, { stored, url: '/uploads/' + stored, bytes: file.data.length, build: 'fixed' });
    }

    // VULNERABLE: the client's name, joined to the folder, with the client's
    // type remembered so the download can echo it back.
    const target = path.join(UPLOAD_DIR, file.filename);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, file.data);
    claimedTypes.set(path.basename(file.filename), file.type);
    json(ctx.res, 201, {
      stored: target,
      url: '/uploads/' + file.filename,
      claimed_type: file.type,
      bytes: file.data.length,
      build: 'vuln'
    });
  });

  // Serving what was uploaded.
  router.get('/uploads/:name', (ctx) => {
    const name = ctx.params.name;
    const mode = lab.mode('s10', ctx.req);
    // The name on the way out is a path exactly like the name on the way in.
    // Fixed: only the last segment of the name is used, so "../x" becomes "x".
    // The resolve-and-prefix check below is what still holds if someone later
    // drops the basename, which is why it is here and not only in the upload.
    let target;
    if (mode === 'fixed') {
      target = path.resolve(UPLOAD_DIR, path.basename(name));
      if (!target.startsWith(path.resolve(UPLOAD_DIR) + path.sep)) {
        return json(ctx.res, 404, { error: 'not found' });
      }
    } else {
      target = path.join(UPLOAD_DIR, name);
    }
    if (!fs.existsSync(target) || !fs.statSync(target).isFile()) {
      return json(ctx.res, 404, { error: 'not found' });
    }
    const data = fs.readFileSync(target);

    if (mode === 'fixed') {
      // Fixed: never inline, never sniffed. The browser downloads it instead of
      // rendering it, so an HTML file cannot run on this origin.
      return send(ctx.res, 200, data, {
        'Content-Type': 'application/octet-stream',
        'Content-Disposition': `attachment; filename="${path.basename(name)}"`,
        'X-Content-Type-Options': 'nosniff'
      });
    }

    // VULNERABLE: the type the uploader claimed, served inline.
    const type = claimedTypes.get(name) || 'application/octet-stream';
    send(ctx.res, 200, data, { 'Content-Type': type, 'X-Content-Type-Options': 'nosniff-please' });
  });
};

module.exports.parseMultipart = parseMultipart;
