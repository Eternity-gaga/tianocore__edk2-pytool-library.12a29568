# @file inf_table.py
# A module to run a table generator that parses all INF files in the workspace and generates a table of information
# about each INF.
##
# Copyright (c) Microsoft Corporation
#
# SPDX-License-Identifier: BSD-2-Clause-Patent
##
"""A module to run generate a table containing information about each INF in the workspace."""

import logging
import time
from pathlib import Path
from typing import Any

from joblib import Parallel, delayed

from edk2toollib.database import Inf, Library, Session, Source
from edk2toollib.database.tables import TableGenerator
from edk2toollib.uefi.edk2.parsers.inf_parser import InfParser as InfP
from edk2toollib.uefi.edk2.path_utilities import Edk2Path


class InfTable(TableGenerator):
    """A Table Generator that parses all INF files in the workspace and generates a table."""

    # TODO: Add phase, protocol, guid, ppi, pcd tables and associations once necessary
    def __init__(self, *args: Any, **kwargs: Any) -> "InfTable":
        """Initializes the INF Table Parser.

        Args:
            args (any): non-keyword arguments
            kwargs (any): keyword arguments described below

        Keyword Arguments:
            n_jobs (int): Number of files to run in parallel
        """
        self.n_jobs = kwargs.get("n_jobs", -1)

    def _parse_file(self, filename: str, pathobj: Edk2Path) -> dict:
        inf_parser = InfP().SetEdk2Path(pathobj)
        inf_parser.ParseFile(filename)

        pkg = pathobj.GetContainingPackage(str(inf_parser.Path))
        path = Path(pathobj.GetEdk2RelativePathFromAbsolutePath(str(inf_parser.Path))).as_posix()

        # Make source files package path relative and resolve ".." in paths
        source_list = []
        for source in inf_parser.Sources:
            source = (Path(filename).parent / source).resolve()
            source = Path(pathobj.GetEdk2RelativePathFromAbsolutePath(str(source))).as_posix()
            source_list.append(source)

        return (
            Inf(
                path=Path(path).as_posix(),
                guid=inf_parser.Dict.get("FILE_GUID", ""),
                library_class=inf_parser.LibraryClass or None,
                package_name=pkg,
                module_type=inf_parser.Dict.get("MODULE_TYPE", None),
            ),
            source_list,
            inf_parser.LibrariesUsed,
        )
