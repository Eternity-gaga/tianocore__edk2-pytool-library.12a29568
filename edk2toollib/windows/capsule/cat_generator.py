## @file
# Script to generate Cat files for capsule update based on supplied inf file.
# This uses the winsdk and the command line tool Inf2Cat.exe
#
# Copyright (c) Microsoft Corporation
#
# SPDX-License-Identifier: BSD-2-Clause-Patent
##
"""Script to generate Cat files for capsule update.

Based on a supplied inf file and uses the winsdk and command line tool Inf2Cat.exe
"""

import logging
import os
from typing import Optional

from edk2toollib.utility_functions import RunCmd
from edk2toollib.windows.locate_tools import FindToolInWinSdk


class CatGenerator(object):
    """A cat file generator.

    Attributes:
        arch (str): a supported architecture
        os (str): a supported os
    """
    SUPPORTED_OS = {'win10': '10', '10': '10', '10_au': '10_AU', '10_rs2':
        '10_RS2', '10_rs3': '10_RS3', '10_rs4': '10_RS4', 'server10':
        'Server10', 'server2016': 'Server2016', 'serverrs2': 'ServerRS2',
        'serverrs3': 'ServerRS3', 'serverrs4': 'ServerRS4'}

    def __init__(self, arch: str, os: str) -> 'CatGenerator':
        """Inits a Cat Generator.

        Args:
            arch (str): a supported arch
            os (str): a supported os
        """
        self.Arch = arch
        self.OperatingSystem = os

    @property
    def Arch(self) -> str:
        """Returns the attribute arch."""
        return self._arch

    @Arch.setter
    def Arch(self, value: str) -> None:
        """Validates the arch before setting it.

        Raises:
            (ValueError): Invalid Architecture
        """
        # Basic validation - could be expanded with specific architecture checks
        if not value or not isinstance(value, str):
            raise ValueError("Invalid Architecture")
        self._arch = value

    @property
    def OperatingSystem(self) -> str:
        """Returns the Operating system attribute."""
        return self._os

    @OperatingSystem.setter
    def OperatingSystem(self, value: str) -> None:
        """Validates the OS is supported before setting the attribute.

        Raises:
            (ValueError): Operating system is unsupported
        """
        if value.lower() not in self.SUPPORTED_OS:
            raise ValueError(f"Unsupported OS: {value}")
        self._os = value

    def MakeCat(self, OutputCatFile: str, PathToInf2CatTool: Optional[str] = None
        ) -> int:
        """Generates a cat file to the outputcatfile directory.

        Args:
            OutputCatFile (str): Where to place the output cat file.
            PathToInf2CatTool (:obj:`str`, optional): path to Inf2CatTool if known.

        Raises:
            (Exception): Invalid Inf2CatTool path or unable to find it.
            (Exception): Inf2CatTool failed
            (Exception): Cat file not found, but tool executed successfully
        """
        # Find the tool if path not provided
        if PathToInf2CatTool is None:
            PathToInf2CatTool = FindToolInWinSdk("inf2cat.exe")
            if PathToInf2CatTool is None:
                raise Exception("Unable to locate Inf2CatTool in Windows SDK")

        # Verify the tool exists
        if not os.path.exists(PathToInf2CatTool):
            raise Exception(f"Inf2CatTool not found at path: {PathToInf2CatTool}")

        # Prepare command line arguments
        cmd = f'"{PathToInf2CatTool}" /driver:. /os:{self.SUPPORTED_OS[self.OperatingSystem.lower()]}_{self.Arch} /pe /verbose'
        
        # Run the command
        ret = RunCmd(PathToInf2CatTool, f'/driver:. /os:{self.SUPPORTED_OS[self.OperatingSystem.lower()]}_{self.Arch} /pe /verbose')

        if ret != 0:
            raise Exception("Inf2CatTool failed with return code: " + str(ret))

        # Verify the output file was created
        if not os.path.exists(OutputCatFile):
            raise Exception(f"CAT file not found at expected location: {OutputCatFile}")

        return ret
