# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

import os
import tempfile

# Keyed by path, holding the fd mkstemp() opened it with. write_secret()
# writes through that same fd rather than reopening the path by name, so
# there's no window for a symlink/TOCTOU swap between the two calls.
_open_secret_files = {}


def make_secret_path():
    """Reserve a private (0600) temp file path to later hold a secret.
    Kept separate from write_secret() so the path itself is never derived
    from the secret value, only from the filesystem."""
    fd, path = tempfile.mkstemp(prefix="taiga-import-", suffix=".secret")
    os.chmod(path, 0o600)
    _open_secret_files[path] = fd
    return path


def write_secret(path, value):
    """Write a sensitive string (an OAuth URL or token) to a path returned
    by make_secret_path(), instead of stdout, so it never ends up in shell
    scrollback or captured logs. The admin reads it from there and then
    deletes it. Writes through the original mkstemp() descriptor, never by
    reopening the path, so there's no race to swap it for another file."""
    fd = _open_secret_files.pop(path)
    with os.fdopen(fd, "w") as f:
        f.write(value)
