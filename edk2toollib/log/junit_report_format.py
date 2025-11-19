##
# junit_report_format
# This module contains support for Outputting Junit test results xml.
#
# Used to support CI/CD and exporting test results for other tools.
# This does test report generation without being a test runner.
#
# Copyright (c) Microsoft Corporation
#
# SPDX-License-Identifier: BSD-2-Clause-Patent
##
"""Module for outputting Junit test results to xml.

Used to support CI/CD and exporting test results for other tools.
This does test report generation without being a test runner.
"""

import time
from typing import IO
from xml.sax.saxutils import escape


class JunitReportError(object):
    """Object representing a Test Error."""

    def __init__(self, type: str, msg: str) -> "JunitReportError":
        """Init the type of error."""
        self.Message = escape(msg.strip(), {'"': "&quot;"})
        self.Type = escape(type.strip(), {'"': "&quot;"})


class JunitReportFailure(object):
    """Object representing a Test Failure."""

    def __init__(self, type: str, msg: str) -> "JunitReportFailure":
        """Init the type of Failure."""
        self.Message = escape(msg.strip(), {'"': "&quot;"})
        self.Type = escape(type.strip(), {'"': "&quot;"})


class JunitReportTestCase(object):
    """Object representing a single test case."""
    NEW = 1
    SKIPPED = 2
    FAILED = 3
    ERROR = 4
    SUCCESS = 5

    def __init__(self, Name: str, ClassName: str) ->'JunitReportTestCase':
        """Init a Test case with it's name and class name."""
        self.Name = escape(Name.strip(), {'"': "&quot;"})
        self.ClassName = escape(ClassName.strip(), {'"': "&quot;"})
        self.Status = self.NEW
        self.Error = None
        self.Failure = None
        self.StdOut = []
        self.StdErr = []
        self.Time = 0
        self._TestSuite = None
        self._start_time = time.time()

    def SetFailed(self, Msg: str, Type: str) ->None:
        """Sets internal state if the test failed."""
        self.Status = self.FAILED
        self.Failure = JunitReportFailure(Type, Msg)
        self.Time = time.time() - self._start_time

    def SetError(self, Msg: str, Type: str) ->None:
        """Set internal state if the test had an error."""
        self.Status = self.ERROR
        self.Error = JunitReportError(Type, Msg)
        self.Time = time.time() - self._start_time

    def SetSuccess(self) ->None:
        """Set internal state if the test passed."""
        self.Status = self.SUCCESS
        self.Time = time.time() - self._start_time

    def SetSkipped(self) ->None:
        """Set internal state if the test was skipped."""
        self.Status = self.SKIPPED
        self.Time = time.time() - self._start_time

    def LogStdOut(self, msg: str) ->None:
        """Log to the standard out."""
        self.StdOut.append(escape(msg.strip(), {'"': "&quot;"}))

    def LogStdError(self, msg: str) ->None:
        """Log to the standard err."""
        self.StdErr.append(escape(msg.strip(), {'"': "&quot;"}))

    def Output(self, outstream: IO) ->None:
        """Write the test result to the outstream."""
        outstream.write('<testcase name="{0}" classname="{1}" time="{2:.3f}">'.format(
            self.Name, self.ClassName, self.Time))
        
        if self.Status == self.FAILED and self.Failure:
            outstream.write('<failure type="{0}" message="{1}"/>'.format(
                self.Failure.Type, self.Failure.Message))
        elif self.Status == self.ERROR and self.Error:
            outstream.write('<error type="{0}" message="{1}"/>'.format(
                self.Error.Type, self.Error.Message))
        elif self.Status == self.SKIPPED:
            outstream.write('<skipped/>')
            
        if self.StdOut:
            outstream.write('<system-out>')
            for msg in self.StdOut:
                outstream.write(msg)
            outstream.write('</system-out>')
            
        if self.StdErr:
            outstream.write('<system-err>')
            for msg in self.StdErr:
                outstream.write(msg)
            outstream.write('</system-err>')
            
        outstream.write('</testcase>')


class JunitReportTestSuite(object):
    """Object representing the overall test suite.

    Create new suites by using the JunitTestReport Object
    """

    def __init__(self, Name: str, Package: str, Id: id) -> "JunitReportTestSuite":
        """Initialize a new test suite."""
        self.Name = escape(Name.strip(), {'"': "&quot;"})
        self.Package = escape(Package.strip(), {'"': "&quot;"})
        self.TestId = Id
        self.TestCases = []

    def create_new_testcase(self, name: str, classname: str) -> JunitReportTestCase:
        """Create a new test case.

        Returns:
            (JunitReportTestCase): newly created test case
        """
        tc = JunitReportTestCase(name, classname)
        self.TestCases.append(tc)
        tc._TestSuite = self
        return tc

    def Output(self, outstream: IO) -> None:
        """Output the test results to the stream."""
        Errors = 0
        Failures = 0
        Skipped = 0
        Tests = len(self.TestCases)

        for a in self.TestCases:
            if a.Status == JunitReportTestCase.FAILED:
                Failures += 1
            elif a.Status == JunitReportTestCase.ERROR:
                Errors += 1
            elif a.Status == JunitReportTestCase.SKIPPED:
                Skipped += 1

        outstream.write(
            '<testsuite id="{0}" name="{1}" package="{2}" errors="{3}" tests="{4}" '
            'failures="{5}" skipped="{6}">'.format(
                self.TestId, self.Name, self.Package, Errors, Tests, Failures, Skipped
            )
        )

        for a in self.TestCases:
            a.Output(outstream)

        outstream.write("</testsuite>")


class JunitTestReport(object):
    """Object representing a Test Report.

    Top level object test reporting.
    """

    def __init__(self) -> "JunitTestReport":
        """Init an empty test report."""
        self.TestSuites = []

    def create_new_testsuite(self, name: str, package: str) -> JunitReportTestSuite:
        """Create a new test suite.

        Returns:
            (JunitReportTestSuite): newly created testsuite
        """
        id = len(self.TestSuites)
        ts = JunitReportTestSuite(name, package, id)
        self.TestSuites.append(ts)
        return ts

    def Output(self, filepath: str) -> None:
        """Write report to file."""
        f = open(filepath, "w", encoding="utf-8")
        f.write("")
        f.write('<?xml version="1.0" encoding="UTF-8"?>')
        f.write("<testsuites>")
        for a in self.TestSuites:
            a.Output(f)
        f.write("</testsuites>")
        f.close()
