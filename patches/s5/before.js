    // VULNERABLE: id only. Any logged-in user can name any order.
    return db.prepare('SELECT * FROM orders WHERE id = ?').get(id);
