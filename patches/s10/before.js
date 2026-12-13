    // VULNERABLE: the client's name, joined to the folder, with the client's
    // type remembered so the download can echo it back.
    const target = path.join(UPLOAD_DIR, file.filename);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, file.data);
    claimedTypes.set(path.basename(file.filename), file.type);
