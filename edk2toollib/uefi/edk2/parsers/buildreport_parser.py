# @file buildreport_parser.py
# Code to help parse an EDk2 Build Report
#
# Copyright (c) Microsoft Corporation
#
# SPDX-License-Identifier: BSD-2-Clause-Patent
##
"""Code to help parse an Edk2 Build Report."""

import logging
import os
from enum import Enum
from typing import Optional

import edk2toollib.uefi.edk2.path_utilities as pu


class ModuleSummary(object):
    """Object to represent a module within the Build Report.

    Attributes:
        Guid (str): Module Guid
        Name (str): Module name
        InfPath (str): Path to INF
        Type (str): Module type
        PCDs (dict): Dict containing PCDs
        Libraries (dict): Dict containing libraries
        Depex (str): module depex
        WorkspacePath (str): workspace root
        PackagePathList (list): list of package paths
        FvName (str): Name of Fv
    """

    def __init__(self, content: str, ws: str, packagepatahlist: list, pathconverter: pu.Edk2Path) -> "ModuleSummary":
        """Inits an empty Module Summary Object."""
        self._RawContent = content
        self.Guid = ""
        self.Name = ""
        self.InfPath = ""
        self.Type = ""
        self.PCDs = {}
        self.Libraries = {}
        self.NullLibraryCount = 0
        self.Depex = ""
        self.WorkspacePath = ws
        self.PackagePathList = packagepatahlist
        self.FvName = None
        self.pathConverter = pathconverter

    def Parse(self) -> None:
        """Parses the Module summary object."""
        inPcdSection = False
        inLibSection = False
        inDepSection = False
        inOverallDepex = False
        nextLineSection = False
        tokenspace = ""

        i = 0
        try:
            while i < len(self._RawContent):
                line = self._RawContent[i].strip()

                # parse start and end
                if (
                    line
                    == ">----------------------------------------------------------------------------------------------------------------------<"
                ):  # noqa: E501
                    nextLineSection = True

                elif (
                    line
                    == "<---------------------------------------------------------------------------------------------------------------------->"
                ):  # noqa: E501
                    inPcdSection = False
                    inLibSection = False
                    inDepSection = False
                    nextLineSection = False

                # parse section header
                elif nextLineSection:
                    nextLineSection = False
                    if line == "Library":
                        inLibSection = True
                        i += 1  # add additional line to skip the dashed line

                    elif line == "PCD":
                        inPcdSection = True
                        i += 1  # add additional line to skip the dashed line

                    elif line == "Final Dependency Expression (DEPEX) Instructions":
                        inDepSection = True
                        i += 1  # add additional line to skip the dashed line
                    elif line == "Dependency Expression (DEPEX) from INF":
                        # For some reason, "Final Dependency Expression (DEPEX) Instructions" does not exist
                        # For all modules, so we need to check for this as well.
                        inDepSection = True
                        inOverallDepex = True
                    else:
                        logging.debug("Unsupported Section: " + line)
                        inPcdSection = False
                        inLibSection = False
                        inDepSection = False

                # Normal section parsing
                else:
                    if inLibSection:
                        logging.debug("InLibSection: %s" % line)
                        # get the whole statement library class statement
                        templine = line.strip()
                        while "}" not in templine:
                            i += 1
                            templine += self._RawContent[i].strip()

                        # have good complete line with no whitespace/newline chars
                        # first is the library instance INF
                        # second is the library class

                        lib_class = templine.partition("{")[2].partition("}")[0].partition(":")[0].strip()
                        lib_instance = templine.partition("{")[0].strip()

                        if lib_class.strip().lower() == "null":
                            lib_class += str(self.NullLibraryCount)
                            self.NullLibraryCount += 1

                        # Take absolute path and convert to EDK build path
                        RelativePath = self.pathConverter.GetEdk2RelativePathFromAbsolutePath(lib_instance)
                        if RelativePath is not None:
                            self.Libraries[lib_class] = RelativePath
                        else:
                            self.Libraries[lib_class] = lib_instance
                        i += 1
                        continue

                    elif inPcdSection:
                        # this is the namespace token line
                        if len(line.split()) == 1:
                            tokenspace = line

                        # this is the main line of the PCD value
                        elif line.count("=") == 1 and line.count(":") == 1:
                            while (line.count('"') % 2) != 0:
                                i += 1
                                line += " " + self._RawContent[i].rstrip()
                            while line.count("{") != line.count("}"):
                                i += 1
                                line += " " + self._RawContent[i].rstrip()

                            token = line.partition("=")[2]
                            if line.partition(":")[0].split() == []:
                                token2 = ""
                            else:
                                token2 = line.partition(":")[0].split()[-1]
                            self.PCDs[tokenspace + "." + token2] = token.strip()

                        # this is the secondary lines of PCD values showing Defaults
                        elif line.count(":") == 0 and line.count("=") == 1:
                            while (line.count('"') % 2) != 0:
                                i += 1
                                line += self._RawContent[i].rstrip()

                    elif inDepSection:
                        if line == "Dependency Expression (DEPEX) from INF":
                            inOverallDepex = True
                        elif line.startswith("-----"):
                            inOverallDepex = False

                        elif inOverallDepex:
                            self.Depex += " " + line

                    else:
                        # not in section...Must be header section
                        line_partitioned = line.partition(":")
                        if line_partitioned[2] == "":
                            pass  # not a name: value pair
                        else:
                            key = line_partitioned[0].strip().lower()
                            value = line_partitioned[2].strip()
                            if key == "module name":
                                logging.debug("Parsing Mod: %s" % value)
                                self.Name = value
                            elif key == "module inf path":
                                while ".inf" not in value.lower():
                                    i += 1
                                    value += self._RawContent[i].strip()
                                self.InfPath = value.replace("\\", "/")
                            elif key == "file guid":
                                self.Guid = value
                            elif key == "driver type":
                                value = value.strip()
                                self.Type = value[value.index("(") + 1 : -1]

                i += 1
        except Exception:
            logging.debug("Exception in Parsing: %d" % i)
            raise


class BuildReport(object):
    """An object representing a parsed Build Report with capability to parse.

    Attributes:
        PlatformName (str): name
        DscPath (str): Path to DSC
        FdfPath (str): Path to FDF
        BuildOutputDir (str): Path to Build Output
        ReportFile (str): Path to Build Report
        Modules (dict): dict containing ModuleSummary type
        Workspace (str): Workspace root
        PackagesPathList (list): List of package paths
        ProtectedWords (dict): Dict of protected words
        PathConverter (Edk2Path): path utilities
    """

    class RegionTypes(Enum):
        """Enum for different Region Types."""
        PCD = 'PCD'
        FD = 'FD'
        MODULE = 'MODULE'
        UNKNOWN = 'UNKNOWN'

    def __init__(self, filepath: str, ws: str, packagepathcsv: str,
                 protectedWordsDict: dict) -> 'RegionTypes':
        """Inits an empty BuildReport object."""
        self.ReportFile = filepath
        self.Workspace = ws
        self.PackagesPathList = packagepathcsv.split(os.pathsep) if packagepathcsv else []
        self.ProtectedWords = protectedWordsDict
        self.Modules = {}
        self._RawContent = []
        self._Regions = []
        self.PlatformName = ""
        self.DscPath = ""
        self.FdfPath = ""
        self.BuildOutputDir = ""
        self.PathConverter = pu.Edk2Path(ws, self.PackagesPathList)

        if os.path.isfile(filepath):
            with open(filepath, 'r') as f:
                self._RawContent = f.readlines()

    def BasicParse(self) -> None:
        """Performs region level parsing.

        Gets the layout, lists, and dictionaries setup.
        """
        if not self._RawContent:
            return

        # Parse platform information
        for i, line in enumerate(self._RawContent):
            if line.startswith("PLATFORM NAME:"):
                self.PlatformName = line.split(":", 1)[1].strip()
            elif line.startswith("ACTIVE PLATFORM:"):
                self.DscPath = line.split(":", 1)[1].strip()
            elif line.startswith("FLASH DEVICE DEFINITION:"):
                self.FdfPath = line.split(":", 1)[1].strip()
            elif line.startswith("BUILD OUTPUT:"):
                self.BuildOutputDir = line.split(":", 1)[1].strip()
            elif line.startswith(">---"):
                self._Regions.append(i)

    def FindComponentByInfPath(self, InfPath: str) -> Optional['ModuleSummary']:
        """Attempts to find the Component the Inf is apart of.

        Args:
            InfPath: Inf Path

        Returns:
            (ModuleSummary): Module if found
            (None): If not found
        """
        for module in self.Modules.values():
            if module.InfPath == InfPath:
                return module
        return None

    def _ParseFdRegionForModules(self, rawcontents: str) -> None:
        """Parses an FD region for modules."""
        lines = rawcontents.split('\n')
        current_module = None
        module_content = []

        for line in lines:
            if line.startswith(">---"):
                if current_module and module_content:
                    mod = ModuleSummary(module_content, self.Workspace, self.PackagesPathList, self.PathConverter)
                    mod.Parse()
                    self.Modules[mod.Name] = mod
                current_module = None
                module_content = []
            elif line.startswith("MODULE NAME:"):
                current_module = line.split(":", 1)[1].strip()
                module_content.append(line)
            elif current_module:
                module_content.append(line)

        if current_module and module_content:
            mod = ModuleSummary(module_content, self.Workspace, self.PackagesPathList, self.PathConverter)
            mod.Parse()
            self.Modules[mod.Name] = mod

    def _GetNextRegionStart(self, number: int) -> Optional[int]:
        """Gets the next region start line number after the specified line."""
        for region in sorted(self._Regions):
            if region > number:
                return region
        return None

    def _GetEndOfRegion(self, number: int) -> Optional[int]:
        """Gets the end of region line number for the specified region start."""
        next_region = self._GetNextRegionStart(number)
        if next_region is not None:
            return next_region - 1
        return len(self._RawContent) - 1 if self._RawContent else None

    def _GetRegionType(self, lineNumber: int) -> 'BuildReport.RegionTypes':
        """Gets the type of region starting at the specified line number."""
        if lineNumber not in self._Regions:
            return self.RegionTypes.UNKNOWN

        end_line = self._GetEndOfRegion(lineNumber)
        if end_line is None:
            return self.RegionTypes.UNKNOWN

        for i in range(lineNumber, min(lineNumber + 10, end_line + 1)):
            line = self._RawContent[i].strip()
            if line.startswith("PCD"):
                return self.RegionTypes.PCD
            elif line.startswith("FD"):
                return self.RegionTypes.FD
            elif line.startswith("MODULE"):
                return self.RegionTypes.MODULE

        return self.RegionTypes.UNKNOWN
