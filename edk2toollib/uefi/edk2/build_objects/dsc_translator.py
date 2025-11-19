# @file dsc_translator
# Translates a DSC object into a file
# Copyright (c) Microsoft Corporation
#
# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Translates a DSC object into a file."""

import logging
import os

from edk2toollib.uefi.edk2.build_objects.dsc import (
    build_option,
    component,
    definition,
    dsc,
    dsc_set,
    library_class,
    pcd,
    pcd_typed,
    pcd_variable,
    sku_id,
)


class DscTranslator:
    """A class used to translate DSCs."""

    @classmethod
    def dsc_to_file(cls: "DscTranslator", dsc_obj: dsc, filepath: str) -> None:
        """Transforms the DSC object to a file."""
        file_path = os.path.abspath(filepath)
        f = open(file_path, "w")
        lines = cls._GetDscLinesFromDscObj(dsc_obj)
        for line in lines:
            f.write(line + "\n")
        f.close()

    @classmethod
    def _GetDscLinesFromDscObj(cls: "DscTranslator", obj: dsc, depth: int = 0) -> list:
        """Gets the DSC strings for an data model objects."""
        lines = []
        depth_pad = "".ljust(depth)
        org_depth = depth
        depth += 2
        return lines

    @classmethod
    def _FormatComponent(cls: "DscTranslator", comp: dsc, depth: int = 0) -> list[str]:
        has_subsection = (
            len(comp.pcds) > 0 or len(comp.defines) > 0 or len(comp.build_options) > 0 or len(comp.library_classes) > 0
        )
        depth_pad = "".ljust(depth)
        if not has_subsection:
            return [
                f"{depth_pad}{comp.inf}",
            ]
        lines = []
        org_depth_pad = depth_pad
        depth_pad += "   "  # add two more onto our pad
        depth += 4
        lines.append(f"{org_depth_pad}{comp.inf} {{")
        if len(comp.pcds) > 0:
            for section, pcds in comp.pcds.items():
                lines.append(f"{depth_pad}<{section}>")
                lines += cls._GetDscLinesFromDscObj(pcds, depth)
        if len(comp.library_classes) > 0:
            lines.append(f"{depth_pad}<LibraryClasses>")
            lines += cls._GetDscLinesFromDscObj(comp.library_classes, depth)
        if len(comp.defines) > 0:
            lines.append(f"{depth_pad}<Defines>")
            lines += cls._GetDscLinesFromDscObj(comp.defines, depth)
        if len(comp.build_options) > 0:
            lines.append(f"{depth_pad}<BuildOptions>")
            lines += cls._GetDscLinesFromDscObj(comp.build_options, depth)
        lines.append(f"{org_depth_pad}}}")
        return lines
