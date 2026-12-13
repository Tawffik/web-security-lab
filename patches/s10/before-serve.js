    // VULNERABLE: the type the uploader claimed, served inline.
    const type = claimedTypes.get(name) || 'application/octet-stream';
    send(ctx.res, 200, data, { 'Content-Type': type, 'X-Content-Type-Options': 'nosniff-please' });
