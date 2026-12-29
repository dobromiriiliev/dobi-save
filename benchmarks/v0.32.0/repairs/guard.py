"""Run a pre-screened task under a deny-by-default Seatbelt profile on macOS."""

# Preload standard modules that the corpus needs before blocking filesystem reads.
# ruff: noqa: F401
import array
import bisect
import cmath
import collections
import copy
import ctypes
import datetime
import functools
import hashlib
import heapq
import itertools
import json
import math
import operator
import os
import random
import re
import resource
import statistics
import string
import sys
import typing


def restrict():
    lib = ctypes.CDLL("/usr/lib/libsandbox.dylib")
    err = ctypes.c_char_p()
    if lib.sandbox_init(b"(version 1)(deny default)", 0, ctypes.byref(err)):
        raise RuntimeError(err.value)
    for probe in [__file__, "/etc/passwd"]:
        try:
            open(probe, "rb")
        except PermissionError:
            continue
        raise RuntimeError("File access not blocked")
    resource.setrlimit(resource.RLIMIT_CPU, (1, 1))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    random.seed(42)


restrict()
payload = sys.stdin.read()
try:
    exec(compile(payload, "<repair>", "exec"), {})
except BaseException as e:
    print("failed", type(e).__name__, file=sys.stderr)
    sys.exit(1)
print("verified", file=sys.stderr)
