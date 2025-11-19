# @file gen_api.py
#
##
# Copyright (c) Microsoft Corporation
#
# SPDX-License-Identifier: BSD-2-Clause-Patent
##
"""Python script used to automatically generate API Reference documentation.

Used in conjunction with mkdocs to generate static markdown files for each
file inside the edk2toollib package for ReadTheDocs hosting.
"""

import glob
import os

import mkdocs_gen_files


def main():
    """Entry into script that is executed."""
    files = glob.glob("**/*.py", recursive=True, root_dir="edk2toollib")

    excluded_files = ["__init__.py"]

    with mkdocs_gen_files.open("api/.pages", "w") as f:
        print("title: API Reference", file=f)


main()
