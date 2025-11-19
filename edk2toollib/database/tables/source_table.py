# @file source_table.py
# A module to Parse all Source files and add them to the database.
##
# Copyright (c) Microsoft Corporation
#
# SPDX-License-Identifier: BSD-2-Clause-Patent
##
"""A module to Parse all Source files and add them to the database."""

import logging
import re
import time
from pathlib import Path
from typing import Any

from joblib import Parallel, delayed
from pygount import SourceAnalysis

from edk2toollib.database import Session, Source
from edk2toollib.database.tables import TableGenerator
from edk2toollib.uefi.edk2.path_utilities import Edk2Path

SOURCE_EXT_LIST = ["*.c", "*.h", "*.cpp", "*.asm", "*.s", "*.nasm", "*.masm", "*.rs"]


class SourceTable(TableGenerator):
    """A Table Generator that parses all c and h files in the workspace."""

    def __init__(self, *args: Any, **kwargs: Any) -> 'SourceTable':
        """Initializes the Source Table Parser.

        Args:
            args (any): non-keyword arguments
            kwargs (any): keyword arguments described below

        Keyword Arguments:
            source_stats (bool): Whether to parse source statistics
            n_jobs (int): Number of files to run in parallel
            source_extensions (list[str]): List of file extensions to parse
        """
        self.source_stats = kwargs.get("source_stats", False)
        self.n_jobs = kwargs.get("n_jobs", -1)
        self.source_extensions = kwargs.get("source_extensions", SOURCE_EXT_LIST)
        super().__init__(*args, **kwargs)

    def parse(self, session: Session, pathobj: Edk2Path, id: str, env: dict) -> None:
        """Parse the workspace and update the database."""
        start_time = time.time()
        logging.info("Parsing source files...")

        # Get all files in the workspace that match our extensions
        files = []
        for ext in self.source_extensions:
            files.extend(pathobj.WorkspacePath.glob(ext))

        # Process files in parallel
        results = Parallel(n_jobs=self.n_jobs)(
            delayed(self._parse_file)(file) for file in files
        )

        # Add results to database
        for result in results:
            source = Source(
                path=str(result["path"]),
                relative_path=str(result["relative_path"]),
                package=result["package"],
                loc=result.get("loc", 0),
                sloc=result.get("sloc", 0),
                comments=result.get("comments", 0),
                blank=result.get("blank", 0),
            )
            session.add(source)

        logging.info(f"Parsed {len(results)} source files in {time.time() - start_time:.2f} seconds")

    def _parse_file(self, filename: Path) -> dict:
        """Parse a C file and return the results."""
        result = {
            "path": filename,
            "relative_path": filename.relative_to(filename.parent.parent),
            "package": filename.parent.name,
        }

        if self.source_stats:
            try:
                analysis = SourceAnalysis.from_file(filename, "pygount")
                result.update({
                    "loc": analysis.code + analysis.documentation + analysis.empty,
                    "sloc": analysis.code,
                    "comments": analysis.documentation,
                    "blank": analysis.empty,
                })
            except Exception as e:
                logging.warning(f"Failed to analyze {filename}: {str(e)}")

        return result
