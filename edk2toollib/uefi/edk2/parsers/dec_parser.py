# @file dec_parser.py
# Code to help parse DEC file
#
# Copyright (c) Microsoft Corporation
#
# SPDX-License-Identifier: BSD-2-Clause-Patent
##
"""Code to help parse DEC files."""

import os
import re
from typing import IO

from edk2toollib.uefi.edk2.parsers.base_parser import HashFileParser
from edk2toollib.uefi.edk2.parsers.guid_parser import GuidParser


class LibraryClassDeclarationEntry:
    """Object representing a Library Class Declaration Entry."""

    def __init__(self, packagename: str, rawtext: str = None) -> "LibraryClassDeclarationEntry":
        """Init a library Class Declaration Entry."""
        self.path = ""
        self.name = ""
        self.package_name = packagename
        if rawtext is not None:
            self._parse(rawtext)

    def _parse(self, rawtext: str) -> None:
        """Parses the rawtext line to collect the Library Class declaration information.

        information includes (name and package root relative path).

        Args:
          rawtext (str): raw text

        NOTE: expected format of rawtext is <library class name> | <package relative path to header file>
        """
        t = rawtext.partition("|")
        self.name = t[0].strip()
        self.path = t[2].strip()


class GuidedDeclarationEntry:
    """A baseclass for declaration types that have a name and guid.

    Attributes:
        name (str): name
        guidstring (str): guid
        guid (uuid.UUID): guid
        package_name (str): packagename
    """

    PROTOCOL = 1
    PPI = 2
    GUID = 3

    def __init__(self, packagename: str, rawtext: str = None) -> "GuidedDeclarationEntry":
        """Init a protocol/Ppi/or Guid declaration entry."""
        self.name = ""
        self.guidstring = ""
        self.guid = None
        self.package_name = packagename
        if rawtext is not None:
            self._parse(rawtext)

    def _parse(self, rawtext: str) -> None:
        """Parses the name and guid of a declaration.

        Args:
          rawtext (str): raw text
        """
        t = rawtext.partition("=")
        self.name = t[0].strip()
        self.guidstring = t[2].strip()
        self.guid = GuidParser.uuid_from_guidstring(self.guidstring)
        if self.guid is None:
            raise ValueError("Could not parse guid")


class ProtocolDeclarationEntry(GuidedDeclarationEntry):
    """Object representing a Protocol Declaration Entry."""

    def __init__(self, packagename: str, rawtext: str = None) -> "ProtocolDeclarationEntry":
        """Init a protocol declaration entry."""
        super().__init__(packagename, rawtext)
        self.type = GuidedDeclarationEntry.PROTOCOL


class PpiDeclarationEntry(GuidedDeclarationEntry):
    """Object representing a Ppi Declaration Entry."""

    def __init__(self, packagename: str, rawtext: str = None) -> "GuidedDeclarationEntry":
        """Init a Ppi declaration entry."""
        super().__init__(packagename, rawtext)
        self.type = GuidedDeclarationEntry.PPI


class GuidDeclarationEntry(GuidedDeclarationEntry):
    """Object representing a Guid Declaration Entry."""

    def __init__(self, packagename: str, rawtext: str = None) -> "GuidDeclarationEntry":
        """Init a Ppi declaration entry."""
        super().__init__(packagename, rawtext)
        self.type = GuidedDeclarationEntry.GUID


class PcdDeclarationEntry:
    """Object representing a Pcd Delcaration Entry.

    Attributes:
        token_space_name (str): token space name
        name (str): name
        default_value (str): value
        type (str): type
        id (str): id
        package_name: package name
    """

    def __init__(self, packagename: str, rawtext: str = None) -> "PcdDeclarationEntry":
        """Creates a PCD Declaration Entry for one PCD."""
        self.token_space_name = ""
        self.name = ""
        self.default_value = ""
        self.type = ""
        self.id = ""
        self.package_name = packagename
        if rawtext is not None:
            self._parse(rawtext)

    def _parse(self, rawtext: str) -> None:
        """Parses the PcdDeclaration Entry for one PCD."""
        sp = rawtext.partition(".")
        self.token_space_name = sp[0].strip()

        # Regular expression pattern to match the symbol '|' that is not inside quotes
        pattern = r'\|(?=(?:(?:[^\'"]*(?:\'[^\']*\'|"[^"]*"))*[^\'"]*)$)'
        op = re.split(pattern, sp[2])

        # if it's 2 long, we need to check that it's a structured PCD
        if len(op) == 2 and op[0].count(".") > 0:
            pass
        # otherwise it needs at least 4 parts
        elif len(op) < 4:
            raise Exception(f"Too few parts: {op}")
        # but also less than 5
        elif len(op) > 5:
            raise Exception(f"Too many parts: {rawtext}")
        elif len(op) == 5 and op[4].strip() != "{":
            raise Exception(f"Too many parts: {rawtext}")

        self.name = op[0].strip()
        self.default_value = op[1].strip()
        # if we don't know what the type and id, it's because it's structured
        self.type = op[2].strip() if len(op) > 2 else "STRUCTURED_PCD"
        self.id = op[3].strip() if len(op) > 2 else "STRUCTURED_PCD"


class DecParser(HashFileParser):
    """Parses an EDK2 DEC file.

    Attributes:
        Parsed (bool): If a DEC file has been parsed or not
        Lines (list): order list of lines in the Dec file
        Dict (dict): Dict of variables set in the DEC file
        LibraryClasses (list): list of Library classes
        PPIs (list): list of PPIs
        Protocols (list): list of Protocols
        Guids (list): list of Guids
        Pcds (list): list of Pcds
        IncludePaths (list): list of IncludePaths
        PackageName (str): Package Name variable also found in Dict
        Path (str): path to the DEC file
    """

    def __init__(self) -> "DecParser":
        """Init an empty Dec Parser."""
        HashFileParser.__init__(self, "DecParser")
        self.Lines = []
        self.Parsed = False
        self.Dict = {}
        self.LibraryClasses = []
        self.PPIs = []
        self.Protocols = []
        self.Guids = []
        self.Pcds = []
        self.IncludePaths = []
        self.Path = ""
        self.PackageName = None

    def _Parse(self) ->None:
        """Parses the EDK2 DEC file."""
        current_section = None
        self.Parsed = True
    
        for line in self.Lines:
            line = line.strip()
        
            # Skip empty lines and comments
            if not line or line.startswith("#"):
                continue
            
            # Check for section headers
            if line.startswith("[") and line.endswith("]"):
                current_section = line[1:-1].strip().upper()
                continue
            
            # Process lines based on current section
            if current_section == "DEFINES":
                # Handle defines section (key=value pairs)
                if "=" in line:
                    key, value = line.split("=", 1)
                    self.Dict[key.strip()] = value.strip()
                    if key.strip().upper() == "PACKAGE_NAME":
                        self.PackageName = value.strip()
                    
            elif current_section == "LIBRARYCLASSES":
                # Handle library class entries
                entry = LibraryClassDeclarationEntry(self.PackageName, line)
                self.LibraryClasses.append(entry)
            
            elif current_section == "PROTOCOLS":
                # Handle protocol entries
                entry = ProtocolDeclarationEntry(self.PackageName, line)
                self.Protocols.append(entry)
            
            elif current_section == "PPIS":
                # Handle PPI entries
                entry = PpiDeclarationEntry(self.PackageName, line)
                self.PPIs.append(entry)
            
            elif current_section == "GUIDS":
                # Handle GUID entries
                entry = GuidDeclarationEntry(self.PackageName, line)
                self.Guids.append(entry)
            
            elif current_section == "PCDS":
                # Handle PCD entries
                entry = PcdDeclarationEntry(self.PackageName, line)
                self.Pcds.append(entry)
            
            elif current_section == "INCLUDE":
                # Handle include paths
                self.IncludePaths.append(line.strip())

    def ParseStream(self, stream: IO) -> None:
        """Parse the supplied IO as a DEC file.

        Args:
            stream (IOBase): a file-like/stream object in which DEC file contents can be read
        """
        self.Path = "None:stream_given"
        self.Lines = stream.readlines()
        self._Parse()

    def ParseFile(self, filepath: str) -> None:
        """Parse the supplied file.

        Args:
          filepath (str): path to dec file to parse.  Can be either an absolute path or
            relative to your CWD
        """
        self.Logger.debug("Parsing file: %s" % filepath)
        if not os.path.isabs(filepath):
            fp = self.FindPath(filepath)
        else:
            fp = filepath
        self.Path = fp

        f = open(fp, "r")
        self.Lines = f.readlines()
        f.close()
        self._Parse()
