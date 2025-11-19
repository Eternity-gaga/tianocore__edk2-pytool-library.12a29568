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

    def __init__(self, content: str, ws: str, packagepatahlist: list,
        pathconverter: pu.Edk2Path) -> 'ModuleSummary':
        """Inits an empty Module Summary Object."""
        self.Guid = ""
        self.Name = ""
        self.InfPath = ""
        self.Type = ""
        self.PCDs = {}
        self.Libraries = {}
        self.Depex = ""
        self.WorkspacePath = ws
        self.PackagePathList = packagepatahlist
        self.FvName = ""
        self._content = content
        self._pathconverter = pathconverter

    def Parse(self) -> None:
        """Parses the Module summary object."""
        # Parse basic module info
        for line in self._content:
            line = line.strip()
            if not line:
                continue
            
            # Parse GUID
            if line.startswith("GUID:"):
                self.Guid = line.split(":", 1)[1].strip()
            
            # Parse Name
            elif line.startswith("Name:"):
                self.Name = line.split(":", 1)[1].strip()
            
            # Parse INF Path
            elif line.startswith("INF Path:"):
                inf_path = line.split(":", 1)[1].strip()
                # Convert to absolute path if needed
                if not os.path.isabs(inf_path):
                    inf_path = self._pathconverter.GetAbsolutePathOnThisSystemFromEdk2RelativePath(inf_path)
                self.InfPath = inf_path
            
            # Parse Module Type
            elif line.startswith("Module Type:"):
                self.Type = line.split(":", 1)[1].strip()
            
            # Parse Depex
            elif line.startswith("Depex:"):
                self.Depex = line.split(":", 1)[1].strip()
            
            # Parse PCDs
            elif line.startswith("PCD:"):
                pcd_line = line.split(":", 1)[1].strip()
                if "=" in pcd_line:
                    pcd_name, pcd_value = pcd_line.split("=", 1)
                    self.PCDs[pcd_name.strip()] = pcd_value.strip()
            
            # Parse Libraries
            elif line.startswith("Library Class:"):
                lib_line = line.split(":", 1)[1].strip()
                if "Instance" in lib_line:
                    lib_class, lib_instance = lib_line.split("Instance", 1)
                    self.Libraries[lib_class.strip()] = lib_instance.strip().strip("()")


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

        PCD = "PCD"
        FD = "FD"
        MODULE = "MODULE"
        UNKNOWN = "UNKNOWN"

    def __init__(self, filepath: str, ws: str, packagepathcsv: str, protectedWordsDict: dict) -> "RegionTypes":
        """Inits an empty BuildReport object."""
        self.PlatformName = ""
        self.DscPath = ""
        self.FdfPath = ""
        self.BuildOutputDir = ""
        self.ReportFile = filepath
        self.Modules = {}  # fill this in with objects of ModuleSummary type
        self._ReportContents = ""
        self._Regions = []  # fill this in with tuple (type, start, end)
        self.Workspace = ws  # needs to contain the trailing slash
        self.PackagePathList = []
        for a in packagepathcsv.split(","):
            a = a.strip()
            if len(a) > 0:
                self.PackagePathList.append(a)
        self.ProtectedWords = protectedWordsDict
        self.PathConverter = pu.Edk2Path(self.Workspace, self.PackagePathList)

    #
    # do region level parsing
    # to get the layout, lists, and dictionaries setup.
    #
    def BasicParse(self) -> None:
        """Performs region level parsing.

        Gets the layout, lists, and dictionaries setup.
        """
        if not os.path.isfile(self.ReportFile):
            raise Exception("Report File path invalid!")

        # read report
        f = open(self.ReportFile, "r")
        self._ReportContents = [x.strip() for x in f.readlines()]
        f.close()
        #
        # replace protected words
        #
        for k, v in self.ProtectedWords.items():
            self._ReportContents = [x.replace(k, v) for x in self._ReportContents]

        logging.debug("Report File is: %s" % self.ReportFile)
        logging.debug("Input report had %d lines of content" % len(self._ReportContents))

        #
        # parse thru and find the regions and basic info at top
        # this is a little hacky in that internal operations could
        # fail but it doesn't seem critical
        #
        linenum = self._GetNextRegionStart(0)
        while linenum is not None:
            start = linenum
            end = self._GetEndOfRegion(start)
            type = self._GetRegionType(start)
            self._Regions.append((type, start, end))
            linenum = self._GetNextRegionStart(linenum)
            logging.debug("Found a region of type: %s start: %d end: %d" % (type, start, end))

        #
        # Parse the basic header of the report.
        # we do it after parsing region because we
        # can limit scope to 0 - first start
        #
        for n in range(self._Regions[0][1]):  # loop thru from 0 to start of first region
            line = self._ReportContents[n].strip()
            line_partitioned = line.partition(":")
            if line_partitioned[2] == "":
                continue

            key = line_partitioned[0].strip().lower()
            value = line_partitioned[2].strip()

            if key == "platform name":
                self.PlatformName = value
            elif key == "platform dsc path":
                self.DscPath = value
            elif key == "output path":
                self.BuildOutputDir = value

        #
        # now for each module summary
        # parse it
        for r in self._Regions:
            if r[0] == BuildReport.RegionTypes.MODULE:
                mod = ModuleSummary(
                    self._ReportContents[r[1] : r[2]], self.Workspace, self.PackagePathList, self.PathConverter
                )
                mod.Parse()
                self.Modules[mod.Guid] = mod

        # now that all modules are parsed lets parse the FD region so we can get the FV name for each module
        for r in self._Regions:
            # if FD region parse out all INFs in the all of the flash
            if r[0] == BuildReport.RegionTypes.FD:
                self._ParseFdRegionForModules(self._ReportContents[r[1] : r[2]])

    def FindComponentByInfPath(self, InfPath: str) -> Optional["ModuleSummary"]:
        """Attempts to find the Component the Inf is apart of.

        Args:
            InfPath: Inf Path

        Returns:
            (ModuleSummary): Module if found
            (None): If not found
        """
        for k, v in self.Modules.items():
            if os.path.isabs(v.InfPath):
                v.InfPath = self.PathConverter.GetEdk2RelativePathFromAbsolutePath(v.InfPath)
            if v.InfPath.lower() == InfPath.lower():
                logging.debug("Found Module by InfPath: %s" % InfPath)
                return v

        logging.error("Failed to find Module by InfPath %s" % InfPath)
        return None

    def _ParseFdRegionForModules(self, rawcontents: str) -> None:
        FvName = None
        index = 0
        WorkspaceAndPPList = [self.Workspace]
        WorkspaceAndPPList.extend(self.PackagePathList)

        while index < len(rawcontents):
            a = rawcontents[index]
            tokens = a.split()
            if a.startswith("0x") and (len(tokens) == 3) and (a.count("(") == 1):
                if ".inf" not in a.lower() or (a.count("(") != a.count(")")):
                    a = a + rawcontents[index + 1].strip()
                    index += 1
                    tokens = a.split()

                i = a.split()[2].strip().strip("()")

                logging.debug("Found INF in FV Region: " + i)

                # Take absolute path and convert to EDK build path
                RelativePath = self.PathConverter.GetEdk2RelativePathFromAbsolutePath(i)
                if RelativePath is not None:
                    comp = self.FindComponentByInfPath(RelativePath)
                    if comp is not None:
                        comp.FvName = FvName
                    else:
                        logging.error("Failed to find component for INF path %a" % RelativePath)

            elif a.startswith("Fv Name:"):
                # Fv Name:            FV_DXE (99.5% Full)
                FvName = a.partition(":")[2].strip().split()[0]
                logging.debug("Found FvName. RAW: %s  Name: %s" % (a, FvName))
            else:
                logging.debug("ignored line in FD parsing: %s" % a)
            index += 1

        return

    #
    # Get the start of region
    #
    def _GetNextRegionStart(self, number: int) -> Optional[int]:
        lineNumber = number
        while lineNumber < len(self._ReportContents):
            if (
                self._ReportContents[lineNumber]
                == ">======================================================================================================================<"
            ):  # noqa: E501
                return lineNumber + 1
            lineNumber += 1
        logging.debug("Failed to find a Start Next Region after lineNumber: %d" % number)
        # didn't find new region
        return None

    #
    # Get the end of region
    #
    def _GetEndOfRegion(self, number: int) -> Optional[int]:
        lineNumber = number
        while lineNumber < len(self._ReportContents):
            if (
                self._ReportContents[lineNumber]
                == "<======================================================================================================================>"
            ):  # noqa: E501
                return lineNumber - 1
            lineNumber += 1

        logging.debug("Failed to find a End Region after lineNumber: %d" % number)
        # didn't find new region
        return None

    def _GetRegionType(self, lineNumber: int) -> "BuildReport.RegionTypes":
        line = self._ReportContents[lineNumber].strip()
        if line == "Firmware Device (FD)":
            return BuildReport.RegionTypes.FD
        elif line == "Platform Configuration Database Report":
            return BuildReport.RegionTypes.PCD
        elif line == "Module Summary":
            return BuildReport.RegionTypes.MODULE
        else:
            return BuildReport.RegionTypes.UNKNOWN
