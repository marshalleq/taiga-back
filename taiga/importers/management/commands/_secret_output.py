# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

import os
import tempfile


def make_secret_path():
    """Reserve a private (0600) temp file path to later hold a secret.
    Kept separate from write_secret() so the path itself is never derived
    from the secret value, only from the filesystem."""
    fd, path = tempfile.mkstemp(prefix="taiga-import-", suffix=".secret")
    os.chmod(path, 0o600)
    os.close(fd)
    return path


def write_secret(path, value):
    """Write a sensitive string (an OAuth URL or token) to the given path
    instead of stdout, so it never ends up in shell scrollback or captured
    logs. The admin reads it from there and then deletes it."""
    with open(path, "w") as f:
        f.write(value)
