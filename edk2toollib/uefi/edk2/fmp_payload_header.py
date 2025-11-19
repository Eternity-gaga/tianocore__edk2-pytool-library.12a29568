## @file
# Module that encodes and decodes a FMP_PAYLOAD_HEADER with a payload.
# The FMP_PAYLOAD_HEADER is processed by the FmpPayloadHeaderLib in the
# FmpDevicePkg.
#
# Copyright (c) 2018, Intel Corporation. All rights reserved.<BR>
# SPDX-License-Identifier: BSD-2-Clause-Patent
#

"""Module that encodes and decodes a FMP_PAYLOAD_HEADER with a payload.

The FMP_PAYLOAD_HEADER is processed by the FmpPayloadHeaderLib in the
FmpDevicePkg.
"""

import struct


def _SIGNATURE_32(A: str, B: str, C: str, D: str) -> bytes:
    return struct.unpack("=I", bytearray(A + B + C + D, "ascii"))[0]


def _SIGNATURE_32_TO_STRING(Signature: int) -> bytes:
    return struct.pack("<I", Signature).decode()


class FmpPayloadHeaderClass(object):
    """An object representing a FMP_PAYLOAD_HEADER.

    typedef struct {
        UINT32  Signature;
        UINT32  HeaderSize;
        UINT32  FwVersion;
        UINT32  LowestSupportedVersion;
    } FMP_PAYLOAD_HEADER;

    #define FMP_PAYLOAD_HEADER_SIGNATURE SIGNATURE_32 ('M', 'S', 'S', '1')
    """
    _StructFormat = '<IIII'
    _StructSize = struct.calcsize(_StructFormat)
    _FMP_PAYLOAD_HEADER_SIGNATURE = _SIGNATURE_32('M', 'S', 'S', '1')

    def __init__(self) -> 'FmpPayloadHeaderClass':
        """Inits an empty object."""
        self.Signature = self._FMP_PAYLOAD_HEADER_SIGNATURE
        self.HeaderSize = self._StructSize
        self.FwVersion = 0
        self.LowestSupportedVersion = 0
        self.Payload = b''

    def Encode(self) -> bytes:
        """Serializes the Header + payload.

        Returns:
            (bytes): string representing packed data as bytes (i.e. b'\\x01\\x00\\x03')
        """
        header = struct.pack(
            self._StructFormat,
            self.Signature,
            self.HeaderSize,
            self.FwVersion,
            self.LowestSupportedVersion
        )
        return header + self.Payload

    def Decode(self, Buffer: bytes) -> bytes:
        """Loads data into the Object by parsing a buffer.

        Args:
            Buffer (obj): Buffer containing the data

        Returns:
            (str): string of binary representing the payload

        Raises:
            (ValueError): Invalid Buffer
            (ValueError): Invalid Signature
            (ValueError): Invalid Header size
        """
        if len(Buffer) < self._StructSize:
            raise ValueError("Invalid Buffer")

        (self.Signature,
         self.HeaderSize,
         self.FwVersion,
         self.LowestSupportedVersion) = struct.unpack(self._StructFormat, Buffer[:self._StructSize])

        if self.Signature != self._FMP_PAYLOAD_HEADER_SIGNATURE:
            raise ValueError("Invalid Signature")

        if self.HeaderSize != self._StructSize:
            raise ValueError("Invalid Header size")

        self.Payload = Buffer[self._StructSize:]
        return self.Payload

    def DumpInfo(self) -> None:
        """Prints payload header information."""
        print("FMP_PAYLOAD_HEADER:")
        print("  Signature            : 0x{:08X} ('{}')".format(
            self.Signature,
            _SIGNATURE_32_TO_STRING(self.Signature)
        ))
        print("  HeaderSize           : 0x{:08X}".format(self.HeaderSize))
        print("  FwVersion            : 0x{:08X}".format(self.FwVersion))
        print("  LowestSupportedVersion: 0x{:08X}".format(self.LowestSupportedVersion))
        print("  Payload Size         : 0x{:08X} ({} bytes)".format(
            len(self.Payload),
            len(self.Payload)
        ))
