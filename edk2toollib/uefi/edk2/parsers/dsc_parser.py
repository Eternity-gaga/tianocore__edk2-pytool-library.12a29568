# @file dsc_parser.py
# Code to help parse DSC files
#
# Copyright (c) Microsoft Corporation
#
# SPDX-License-Identifier: BSD-2-Clause-Patent
##
"""Code to help parse DSC files."""

import logging
import os
import re
from typing import List, Optional

from edk2toollib.uefi.edk2.parsers.base_parser import HashFileParser


class DscParser(HashFileParser):
    """Object representing a parsed DSC file with a capability to parse.

    Attributes:
        SixMods (list): list of X64 Modules (the line in the file)
        SixModsEnhanced (list): Better parsed (in a dict) list of X64 Modules
        ThreeMods (list): list of IA32 Modules (the line in the file)
        ThreeModsEnhanced (list): Better parsed (in a dict) list of IA32 Modules
        OtherMods (list): list of other Mods that are not IA32, X64 specific
        Libs (list): list of Libs (the line in the file)
        LibsEnhanced (list): Better parsed (in a dict) list of Libs
        ScopedLibraryDict (dict): key (library class) value (list of instances)
        LibraryClassToInstanceDict (dict): Key (Library class) Value (Instance)
        Pcds (list): List of Pcds

    !!! note
        ScopedLibraryDict can have multiple library instances for the same scope because the INF
        can also filter the module types it supports. For example, two library instances could be
        in the scope of "common", but one filters to only PEI (MyLib| PEI_CORE) and the other
        filters to PEIM (MyLib| PEIM).
    """
    SECTION_LIBRARY = 'libraryclasses'
    SECTION_COMPONENT = 'components'
    SECTION_REGEX = re.compile('\\[(.*)\\]')
    OVERRIDE_REGEX = re.compile('\\<(.*)\\>')

    def __init__(self) -> 'HashFileParser':
        """Init an empty Parser."""
        super().__init__()
        self.SixMods = []
        self.SixModsEnhanced = []
        self.ThreeMods = []
        self.ThreeModsEnhanced = []
        self.OtherMods = []
        self.Libs = []
        self.LibsEnhanced = []
        self.ScopedLibraryDict = {}
        self.LibraryClassToInstanceDict = {}
        self.Pcds = []
        self._no_fail = False
        self._target_stack = []
        self._dsc_paths = set()
        self._current_section = None
        self._current_scope = None
        self._defines = {}

    def ReplacePcds(self, line: str) -> str:
        """Attempts to replace a token if it is a PCD token."""
        # This is a placeholder implementation
        # Actual implementation would need to parse PCD tokens and replace them
        return line

    def __ParseLine(self, Line: str, file_name: Optional[str] = None, lineno: int = None) -> tuple:
        """Parse a single line from the DSC file."""
        line = Line.strip()
        if not line or line.startswith('#'):
            return (None, None)

        # Check for section header
        section_match = self.SECTION_REGEX.match(line)
        if section_match:
            section = section_match.group(1).lower()
            self._current_section = section
            return (section, None)

        # Check for defines
        if line.startswith('DEFINE ') or '=' in line:
            return self.__ParseDefineLine(line)

        return (self._current_section, line)

    def __ParseDefineLine(self, Line: str) -> tuple:
        """Parse a DEFINE line or variable assignment."""
        line = Line.strip()
        if line.startswith('DEFINE '):
            parts = line[7:].split('=', 1)
            if len(parts) == 2:
                key = parts[0].strip()
                value = parts[1].strip()
                self._defines[key] = value
        elif '=' in line:
            parts = line.split('=', 1)
            key = parts[0].strip()
            value = parts[1].strip()
            self._defines[key] = value
        return ('defines', line)

    def ParseInfPathLib(self, line: str) -> str:
        """Parses a line with an INF path Lib."""
        # Simple implementation - actual parsing would be more complex
        return line.split('|')[0].strip()

    def ParseInfPathMod(self, line: str) -> str:
        """Parses a line with an INF path."""
        # Simple implementation - actual parsing would be more complex
        return line.split('|')[0].strip()

    def __ProcessMore(self, lines: list, file_name: Optional[str] = None) -> None:
        """Runs after ProcessDefines and does a full parsing of the DSC."""
        for lineno, line in enumerate(lines, 1):
            try:
                section, content = self.__ParseLine(line, file_name, lineno)
                if section == self.SECTION_COMPONENT and content:
                    self._parse_components()
                elif section == self.SECTION_LIBRARY and content:
                    self._parse_libraries()
            except Exception as e:
                if not self._no_fail:
                    raise
                logging.warning(f"Failed to parse line {lineno}: {str(e)}")

    def __ProcessDefines(self, lines: list) -> None:
        """Goes through a file once to look for [Define] sections."""
        for line in lines:
            section, content = self.__ParseLine(line)
            if section == 'defines' and content:
                self.__ParseDefineLine(content)

    def _parse_libraries(self) -> None:
        """Builds a lookup table of all possible library instances depending on scope."""
        # Placeholder implementation
        # Actual implementation would parse library sections and build the dictionary
        pass

    def _parse_components(self) -> None:
        """Parse components section."""
        # Placeholder implementation
        # Actual implementation would parse components and populate module lists
        pass

    def _get_current_scope(self, scope_list: list[str], line: str,
                          section_type: str) -> list[str]:
        """Returns the list of scopes that this line is in."""
        # Simple implementation - actual parsing would be more complex
        if section_type == self.SECTION_COMPONENT:
            return [scope_list[0]] if scope_list else []
        return scope_list

    def _build_library_override_dictionary(self, lines: List[str]) -> None:
        """Build library override dictionary."""
        # Placeholder implementation
        pass

    def SetNoFailMode(self, enabled: bool = True) -> None:
        """The parser won't throw exceptions when this is turned on."""
        self._no_fail = enabled

    def ResetParserState(self) -> None:
        """Resets the parser."""
        self.__init__()

    def ParseFile(self, filepath: str) -> None:
        """Parses the DSC file at the provided path."""
        self._PushTargetFile(filepath)
        try:
            with open(filepath, 'r') as f:
                lines = f.readlines()
            self.__ProcessDefines(lines)
            self.__ProcessMore(lines, filepath)
        except Exception as e:
            if not self._no_fail:
                raise
            logging.warning(f"Failed to parse file {filepath}: {str(e)}")

    def _PushTargetFile(self, targetFile: str) -> None:
        """Push target file onto stack."""
        self._target_stack.append(targetFile)
        self._dsc_paths.add(os.path.abspath(targetFile))

    def GetMods(self) -> list:
        """Returns a list with all Mods."""
        return self.ThreeMods + self.SixMods + self.OtherMods

    def GetModsEnhanced(self) -> list:
        """Returns a list with all ModsEnhanced."""
        return self.ThreeModsEnhanced + self.SixModsEnhanced

    def GetLibs(self) -> list:
        """Returns a list with all Libs."""
        return self.Libs

    def GetLibsEnhanced(self) -> list:
        """Returns a list with all LibsEnhanced."""
        return self.LibsEnhanced

    def GetAllDscPaths(self) -> set:
        """Returns a list with all the paths that this DSC uses."""
        return self._dsc_paths

    def RegisterPcds(self, line: str) -> None:
        """Reads the line and registers any PCDs found."""
        # Placeholder implementation
        # Actual implementation would parse PCD declarations
        pass
