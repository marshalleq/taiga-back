# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

import os
import tempfile


def write_secret(value):
    """Write a sensitive string (an OAuth URL or token) to a private (0600) temp
    file instead of stdout, so it never ends up in shell scrollback or captured
    logs. Returns the file's path for the admin to read and then delete."""
    fd, path = tempfile.mkstemp(prefix="taiga-import-", suffix=".secret")
    os.chmod(path, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(value)
    return path
