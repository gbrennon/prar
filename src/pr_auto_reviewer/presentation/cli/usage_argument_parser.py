"""Argument parser with full help on invalid input."""

from __future__ import annotations

import argparse
import sys


class UsageArgumentParser(argparse.ArgumentParser):
    """Argument parser that includes the relevant help on errors."""

    def error(self, message: str) -> None:
        """Print full command help before exiting with an argument error."""
        self.print_help(sys.stderr)
        self.exit(2, f"{self.prog}: error: {message}\n")
