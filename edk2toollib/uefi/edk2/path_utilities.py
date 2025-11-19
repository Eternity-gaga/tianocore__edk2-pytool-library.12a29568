# @file path_utilities.py
# Code to help convert Edk2, absolute, and relative file paths
#
# Copyright (c) Microsoft Corporation
#
# SPDX-License-Identifier: BSD-2-Clause-Patent
##
r"""A module for managing Edk2 file paths agnostic to OS path separators ("/" vs "\").

This module converts all windows style paths to Posix file paths internally, but will return
the OS specific path with the exception of of any function that returns an Edk2 style path,
which will always return Posix form.
"""

import errno
import logging
import os
from pathlib import Path
from typing import Iterable, Optional


class Edk2Path(object):
    """Represents edk2 file paths.

    Class that helps perform path operations within an EDK workspace.

    Attributes:
        WorkspacePath (str): Absolute path to the workspace root.
        PackagePathList (List[str]): List of absolute paths to a package.

    Attributes are initialized by the constructor and are read-only.

    !!! warning
        Edk2Path performs expensive packages path and package validation when
        instantiated. If using the same Workspace root and packages path, it is
        suggested that only a single Edk2Path instance is instantiated and
        passed to any consumers.
    """

    def __init__(self, ws: os.PathLike, package_path_list: Iterable[os.
        PathLike], error_on_invalid_pp: bool=True) ->'Edk2Path':
        """Constructor.

        Args:
            ws: absolute path or cwd relative path of the workspace.
            package_path_list: list of packages path. Entries can be Absolute path, workspace relative path, or CWD
                relative.
            error_on_invalid_pp: default value is True. If packages path value is invalid raise exception.

        Raises:
            (NotADirectoryError): Invalid workspace or package path directory.
        """
        # Convert workspace path to absolute path and normalize
        self._workspace_path = os.path.abspath(ws)
        if not os.path.isdir(self._workspace_path):
            if error_on_invalid_pp:
                raise NotADirectoryError(errno.ENOENT, os.strerror(errno.ENOENT), self._workspace_path)
            logging.warning(f"Workspace path is not a valid directory: {self._workspace_path}")

        # Process package paths
        self._package_path_list = []
        for pp in package_path_list:
            # Try to resolve as absolute path first
            abs_pp = os.path.abspath(pp)
            
            # If that fails, try relative to workspace
            if not os.path.isdir(abs_pp):
                abs_pp = os.path.abspath(os.path.join(self._workspace_path, pp))
            
            if not os.path.isdir(abs_pp):
                if error_on_invalid_pp:
                    raise NotADirectoryError(errno.ENOENT, os.strerror(errno.ENOENT), abs_pp)
                logging.warning(f"Package path is not a valid directory: {abs_pp}")
                continue
            
            self._package_path_list.append(abs_pp)

    @property
    def WorkspacePath(self: 'Edk2Path') ->str:
        """Workspace Path as a string."""
        return self._workspace_path

    @property
    def PackagePathList(self: 'Edk2Path') ->list[str]:
        """List of package paths as strings."""
        return self._package_path_list

    def GetEdk2RelativePathFromAbsolutePath(self, *abspath: str) ->str:
        """Transforms an absolute path to an edk2 path relative to the workspace or a packages path.

        Args:
            *abspath: absolute path to a file or directory. Can be the entire path or parts of the path provided
                separately. Supports both Windows and Posix style paths

        Returns:
            (str): POSIX-like path relative to the workspace or packages path
            (None): abspath is None
            (None): path is not valid
        """
        if not abspath:
            return None
            
        full_path = os.path.join(*abspath)
        full_path = os.path.normpath(full_path)
        
        # Check if path is within workspace
        try:
            rel_path = os.path.relpath(full_path, self._workspace_path)
            if not rel_path.startswith('..'):
                return rel_path.replace('\\', '/')
        except ValueError:
            pass
            
        # Check if path is within any package path
        for pp in self._package_path_list:
            try:
                rel_path = os.path.relpath(full_path, pp)
                if not rel_path.startswith('..'):
                    return rel_path.replace('\\', '/')
            except ValueError:
                continue
                
        return None

    def GetAbsolutePathOnThisSystemFromEdk2RelativePath(self, *relpath: str,
        log_errors: Optional[bool]=True) ->str:
        """Given a relative path return an absolute path to the file in this workspace.

        Args:
            *relpath: Relative path to convert. Can be the entire path or parts of the path provided separately
            log_errors: whether to log errors

        Returns:
            (str): absolute path in the OS specific form
            (None): invalid relpath
            (None): Unable to get the absolute path
        """
        if not relpath:
            return None
            
        rel_path = '/'.join(relpath)  # Combine parts with forward slashes
        rel_path = rel_path.replace('\\', '/')  # Normalize to forward slashes
        
        # Try workspace first
        abs_path = os.path.join(self._workspace_path, rel_path)
        if os.path.exists(abs_path):
            return os.path.normpath(abs_path)
            
        # Try package paths
        for pp in self._package_path_list:
            abs_path = os.path.join(pp, rel_path)
            if os.path.exists(abs_path):
                return os.path.normpath(abs_path)
                
        if log_errors:
            logging.warning(f"Unable to find absolute path for relative path: {rel_path}")
        return None

    def GetContainingPackage(self, InputPath: str) ->str:
        """Finds the package that contains the given path.

        This isn't perfect, but at least identifies the direcotry consistently.

        Args:
            InputPath: absolute path to a file, directory, or module. Supports both windows and posix paths.

        Returns:
            (str): name of the package that the path is in.
        """
        if not InputPath:
            return None
            
        norm_path = os.path.normpath(InputPath)
        
        # Check if path is directly in a package directory
        for pp in self._package_path_list:
            if norm_path.startswith(pp):
                # Get the first directory under the package path
                rel_path = os.path.relpath(norm_path, pp).split(os.sep)[0]
                return rel_path
                
        # Check if path is in workspace but not in a package
        if norm_path.startswith(self._workspace_path):
            rel_path = os.path.relpath(norm_path, self._workspace_path).split(os.sep)[0]
            return rel_path
            
        return None

    def GetContainingModules(self, input_path: str) ->list[str]:
        """Find the list of modules (inf files) for a file path.

        Note: This function only accepts absolute paths. An exception will
              be raised if a non-absolute path is given.

        Note: If input_path does not exist in the filesystem, this function
              will try to return the likely containing module(s) but if the
              entire module has been deleted, this isn't possible.

        - If a .inf file is given, that file is returned.
        - Otherwise, the nearest set of .inf files (in the closest parent)
          will be returned in a list of file path strings.

        Args:
            input_path: Absolute path to a file, directory, or module.
                Supports both Windows and Posix like paths.

        Returns:
            (list[str]): Absolute paths of .inf files that could be the
                         containing module.
        """
        if not os.path.isabs(input_path):
            raise ValueError("Input path must be absolute")
            
        norm_path = os.path.normpath(input_path)
        
        # If this is already an INF file, return it
        if norm_path.lower().endswith('.inf'):
            return [norm_path]
            
        # Search upwards for INF files
        inf_files = []
        current_dir = norm_path if os.path.isdir(norm_path) else os.path.dirname(norm_path)
        
        while True:
            # Look for INF files in current directory
            for f in os.listdir(current_dir):
                if f.lower().endswith('.inf'):
                    inf_files.append(os.path.join(current_dir, f))
                    
            if inf_files:
                return inf_files
                
            # Move up one directory
            parent_dir = os.path.dirname(current_dir)
            if parent_dir == current_dir:  # Reached root
                break
            current_dir = parent_dir
            
        return []
