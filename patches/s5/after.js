      // Fixed: the row is only found if it is mine AND in my tenant. Both
      // conditions are in the WHERE clause, so a row that is not mine does not
      // exist as far as this request is concerned.
      return db.prepare('SELECT * FROM orders WHERE id = ? AND user_id = ? AND tenant_id = ?')
        .get(id, ctx.user.id, ctx.user.tenant_id);
