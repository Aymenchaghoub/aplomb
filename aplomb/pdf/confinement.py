"""Take away from the process that reads a PDF everything it does not need.

The engine is native code: a hostile PDF could make it run anything. After « confine », the process
can only read this PDF and write its answer: no network, no other file, no other program.
Linux only, without any special right. https://docs.kernel.org/userspace-api/landlock.html
"""

from __future__ import annotations

import ctypes
import os
import platform
import resource
import struct
import sys
from pathlib import Path

NO_NEW_PRIVILEGES, SET_SECCOMP, SECCOMP_FILTER = 38, 22, 2  # prctl

# Landlock: same numbers on every architecture.
CREATE_RULESET, ADD_RULE, RESTRICT_SELF = 444, 445, 446
READ_FILE = 1 << 2
# Rights on files known by each version of Landlock: moving since 2, truncating since 3,
# devices since 5.
FILE_RIGHTS = {1: 13, 2: 14, 3: 15, 4: 15, 5: 16}

# System calls refused: connections, new processes, and everything that acts on another one.
REFUSED = {
    "x86_64": (
        0xC000003E,
        {
            "socket": 41,
            "clone": 56,
            "fork": 57,
            "vfork": 58,
            "execve": 59,
            "kill": 62,
            "ptrace": 101,
            "rt_sigqueueinfo": 129,
            "tkill": 200,
            "tgkill": 234,
            "rt_tgsigqueueinfo": 297,
            "process_vm_readv": 310,
            "process_vm_writev": 311,
            "execveat": 322,
        },
    ),
    "aarch64": (
        0xC00000B7,
        {
            "ptrace": 117,
            "kill": 129,
            "tkill": 130,
            "tgkill": 131,
            "rt_sigqueueinfo": 138,
            "socket": 198,
            "clone": 220,
            "execve": 221,
            "rt_tgsigqueueinfo": 240,
            "process_vm_readv": 270,
            "process_vm_writev": 271,
            "execveat": 281,
        },
    ),
}
REFUSED_EVERYWHERE = {
    "pidfd_send_signal": 424,
    "io_uring_setup": 425,
    "pidfd_open": 434,
    "clone3": 435,
    "pidfd_getfd": 438,
}


def limit(memory: int, seconds: int) -> None:
    """The parser of a hostile PDF may ask for any amount of memory, or never end."""
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    # The application stops this process earlier. This limit is for when it is no longer there.
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def confine(pdf: Path) -> list[str]:
    """Call it once everything is imported. Returns what this system could not refuse."""
    if not sys.platform.startswith("linux"):
        return ["files", "network"]
    if len(os.listdir("/proc/self/task")) > 1:  # the other threads would keep their rights
        return ["files", "network"]
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    if libc.prctl(NO_NEW_PRIVILEGES, 1, 0, 0, 0):
        return ["files", "network"]
    missing = []
    if not _refuse_files(libc, pdf):
        missing.append("files")
    if not _refuse_calls(libc):
        missing.append("network")
    return missing


def _refuse_files(libc: ctypes.CDLL, pdf: Path) -> bool:
    def call(number: int, *arguments) -> int:
        return libc.syscall(ctypes.c_long(number), *arguments)

    version = call(CREATE_RULESET, None, ctypes.c_size_t(0), ctypes.c_uint(1))
    if version < 1:
        return False
    rights = struct.pack("=Q", (1 << FILE_RIGHTS[min(version, 5)]) - 1)
    rules = call(CREATE_RULESET, rights, ctypes.c_size_t(len(rights)), ctypes.c_uint(0))
    if rules < 0:
        return False
    file = os.open(pdf, os.O_PATH | os.O_CLOEXEC)
    try:
        only_this_pdf = struct.pack("=Qi", READ_FILE, file)
        return (
            call(ADD_RULE, ctypes.c_int(rules), ctypes.c_int(1), only_this_pdf, ctypes.c_uint(0))
            == 0
            and call(RESTRICT_SELF, ctypes.c_int(rules), ctypes.c_uint(0)) == 0
        )
    finally:
        os.close(file)
        os.close(rules)


def _refuse_calls(libc: ctypes.CDLL) -> bool:
    if platform.machine() not in REFUSED:
        return False
    architecture, calls = REFUSED[platform.machine()]
    numbers = sorted([*calls.values(), *REFUSED_EVERYWHERE.values()])

    # A small program run by the kernel before each system call: (code, if true, if false, value).
    load, equal, at_least, answer = 0x20, 0x15, 0x35, 0x06
    allow, refuse, stop = 0x7FFF0000, 0x00050000 | 1, 0x80000000  # 1: « not permitted »
    program = [
        (load, 0, 0, 4),
        (equal, 1, 0, architecture),
        (answer, 0, 0, stop),
        (load, 0, 0, 0),
        # The second numbering of x86_64 would be a way around the list.
        (at_least, len(numbers) + 1, 0, 0x40000000),
        *((equal, len(numbers) - i, 0, number) for i, number in enumerate(numbers)),
        (answer, 0, 0, allow),
        (answer, 0, 0, refuse),
    ]
    code = ctypes.create_string_buffer(b"".join(struct.pack("=HBBI", *line) for line in program))
    header = struct.pack("@HP", len(program), ctypes.addressof(code))
    return libc.prctl(SET_SECCOMP, SECCOMP_FILTER, header, 0, 0) == 0
