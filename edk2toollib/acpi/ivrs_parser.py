##
# Copyright (C) Microsoft Corporation. All rights reserved.
# SPDX-License-Identifier: BSD-2-Clause-Patent
#
# Python script that converts a raw IVRS table into a struct, the spec version is based on
# https://www.amd.com/system/files/TechDocs/48882_IOMMU.pdf
##
"""Module for converting a raw IVRS table into a struct."""

import struct
import sys
import xml.etree.ElementTree as ET
from enum import IntEnum
from typing import Optional

IVRSParserVersion = "1.00"
# spell-checker:ignore IVMD, IOMMUEFR


class IVRS_TABLE(object):
    """Object representing a IVRS Table."""

    def __init__(self, data: Optional[bytes]=None) -> 'IVRS_TABLE':
        """Inits an empty object."""
        self.header = self.ACPI_TABLE_HEADER()
        self.ivhd_entries = []
        self.ivmd_entries = []
        if data is not None:
            self.Decode(data)

    def Decode(self, data: bytes) -> None:
        """Loads data into the object from the header_byte_array."""
        if len(data) < self.ACPI_TABLE_HEADER.struct_format_size:
            raise ValueError("Data too small for IVRS table header")
        
        self.header.Decode(data[:self.ACPI_TABLE_HEADER.struct_format_size])
        offset = self.ACPI_TABLE_HEADER.struct_format_size
        
        while offset < len(data):
            entry_type = data[offset]
            
            if entry_type in [ivhd_type.value for ivhd_type in self.IVHD_STRUCT.IVHD_TYPE]:
                ivhd = self.IVHD_STRUCT()
                ivhd.Decode(data[offset:])
                self.ivhd_entries.append(ivhd)
                offset += ivhd.length
            elif entry_type in [ivmd_type.value for ivmd_type in self.IVMD_STRUCT.IVMD_TYPE]:
                ivmd = self.IVMD_STRUCT()
                ivmd.Decode(data[offset:])
                self.ivmd_entries.append(ivmd)
                offset += ivmd.length
            else:
                raise ValueError(f"Unknown IVRS entry type: 0x{entry_type:02X}")

    def Encode(self) -> bytes:
        """Serializes the object."""
        data = self.header.Encode()
        for ivhd in self.ivhd_entries:
            data += ivhd.Encode()
        for ivmd in self.ivmd_entries:
            data += ivmd.Encode()
        return data

    def ToXmlElementTree(self) -> ET.Element:
        """Transforms the object into an xml item and returns it."""
        ivrs = ET.Element('IVRS')
        ivrs.append(self.header.ToXmlElementTree())
        
        for ivhd in self.ivhd_entries:
            ivrs.append(ivhd.ToXmlElementTree())
            
        for ivmd in self.ivmd_entries:
            ivrs.append(ivmd.ToXmlElementTree())
            
        return ivrs

    def DumpInfo(self) -> None:
        """Prints internal information to the console."""
        print("IVRS Table:")
        self.header.DumpInfo()
        print(f"  IVHD Entries: {len(self.ivhd_entries)}")
        for ivhd in self.ivhd_entries:
            ivhd.DumpInfo()
        print(f"  IVMD Entries: {len(self.ivmd_entries)}")
        for ivmd in self.ivmd_entries:
            ivmd.DumpInfo()

    @staticmethod
    def validateChecksum8(data: bytes) -> bool:
        """Validate the Checksum."""
        if not data:
            return False
        checksum = sum(data) & 0xFF
        return checksum == 0

    def updateACPISum(self) -> None:
        """Update the ACPI Checksum."""
        data = self.Encode()
        checksum = sum(data) & 0xFF
        self.header.checksum = (0x100 - checksum) & 0xFF

    def addIVHDEntry(self, ivhd: 'IVRS_TABLE.IVHD_STRUCT') -> None:
        """Append entry to the list, update length and checksum."""
        self.ivhd_entries.append(ivhd)
        self.updateACPISum()

    def addIVMDEntry(self, ivmd: 'IVRS_TABLE.IVMD_STRUCT') -> None:
        """Append entry to the list, update length and checksum."""
        self.ivmd_entries.append(ivmd)
        self.updateACPISum()

    def IVRSBitEnabled(self) -> bool:
        """Returns the IVRSBit Value."""
        return any(ivhd.flags & 0x1 for ivhd in self.ivhd_entries)
