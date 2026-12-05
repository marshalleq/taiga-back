# -*- coding: utf-8 -*-

import os
import stat

from taiga.importers.management.commands._secret_output import (
    make_secret_path,
    write_secret,
)


def test_make_secret_path_is_private_and_empty():
    path = make_secret_path()
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
        assert mode == 0o600
        with open(path) as f:
            assert f.read() == ""
    finally:
        os.remove(path)


def test_write_secret_writes_value_to_given_path():
    path = make_secret_path()
    try:
        write_secret(path, "super-secret-token")
        with open(path) as f:
            assert f.read() == "super-secret-token"
    finally:
        os.remove(path)
