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
