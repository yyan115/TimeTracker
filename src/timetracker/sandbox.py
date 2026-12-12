"""Removes the process's ability to open network connections.

A seccomp filter allows local (AF_UNIX) sockets only. The kernel enforces it
for the rest of the process's life.
"""
import ctypes
import errno
import socket

ALLOW = 0x7FFF0000
ERRNO = 0x00050000
CMP_EQ = 4
CMP_GE = 5
FILTER_TSYNC = 4
HIGHEST_FAMILY = 64


class _Comparison(ctypes.Structure):
    _fields_ = [("arg", ctypes.c_uint), ("op", ctypes.c_int),
                ("datum_a", ctypes.c_uint64), ("datum_b", ctypes.c_uint64)]


def block_network():
    """Applies the filter. Raises OSError if it cannot be applied."""
    library = ctypes.CDLL("libseccomp.so.2", use_errno=True)
    library.seccomp_init.restype = ctypes.c_void_p
    library.seccomp_init.argtypes = [ctypes.c_uint32]
    library.seccomp_attr_set.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32]
    library.seccomp_rule_add_array.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int,
                                               ctypes.c_uint, ctypes.POINTER(_Comparison)]
    library.seccomp_load.argtypes = [ctypes.c_void_p]
    library.seccomp_release.argtypes = [ctypes.c_void_p]
    context = library.seccomp_init(ALLOW)
    if not context:
        raise OSError("seccomp is unavailable")
    try:
        if library.seccomp_attr_set(context, FILTER_TSYNC, 1):
            raise OSError("seccomp thread synchronisation is unavailable")
        deny = ERRNO | errno.EPERM
        create = library.seccomp_syscall_resolve_name(b"socket")
        rules = [(CMP_EQ, family) for family in range(HIGHEST_FAMILY) if family != socket.AF_UNIX]
        rules.append((CMP_GE, HIGHEST_FAMILY))
        for operator, family in rules:
            comparison = _Comparison(0, operator, family, 0)
            if library.seccomp_rule_add_array(context, deny, create, 1, ctypes.byref(comparison)):
                raise OSError("seccomp rule was rejected")
        # io_uring can create sockets without the socket system call.
        ring = library.seccomp_syscall_resolve_name(b"io_uring_setup")
        if library.seccomp_rule_add_array(context, deny, ring, 0, None):
            raise OSError("seccomp rule was rejected")
        result = library.seccomp_load(context)
        if result:
            raise OSError(-result, "seccomp filter could not be loaded")
    finally:
        library.seccomp_release(context)
    verify()


def verify():
    """Raises OSError if an internet socket can still be created."""
    for family in (socket.AF_INET, socket.AF_INET6):
        try:
            socket.socket(family, socket.SOCK_STREAM).close()
        except PermissionError:
            continue
        raise OSError("network access is not blocked")
