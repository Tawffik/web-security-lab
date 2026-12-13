      // Fixed: never inline, never sniffed. The browser downloads it instead of
      // rendering it, so an HTML file cannot run on this origin.
      return send(ctx.res, 200, data, {
        'Content-Type': 'application/octet-stream',
        'Content-Disposition': `attachment; filename="${path.basename(name)}"`,
        'X-Content-Type-Options': 'nosniff'
      });
