"""A minimal Wayland client, enough to be told when input stops and resumes.

Python bindings for the ext-idle-notify protocol are not available, so the
messages are written directly.
"""
import os
import socket
import struct

DISPLAY = 1


def string(value):
    data = value.encode() + b"\0"
    return struct.pack("=I", len(data)) + data + b"\0" * (-len(data) % 4)


def uint(*values):
    return struct.pack(f"={len(values)}I", *values)


class Connection:
    def __init__(self, name=None):
        name = name or os.environ.get("WAYLAND_DISPLAY") or "wayland-0"
        if not os.path.isabs(name):
            name = os.path.join(os.environ["XDG_RUNTIME_DIR"], name)
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.socket.settimeout(5)
        self.socket.connect(name)
        self.buffer = b""
        self.last_id = DISPLAY
        self.handlers = {DISPLAY: self._display_event}
        self.globals = {}
        self.registry = self.new_id(self._registry_event)
        self.send(DISPLAY, 1, uint(self.registry))  # get_registry
        self.roundtrip()

    def fileno(self):
        return self.socket.fileno()

    def close(self):
        self.socket.close()

    def new_id(self, handler=None):
        self.last_id += 1
        self.handlers[self.last_id] = handler or (lambda opcode, body: None)
        return self.last_id

    def send(self, target, opcode, body=b""):
        self.socket.sendall(uint(target, (8 + len(body)) << 16 | opcode) + body)

    def bind(self, interface, version, handler=None):
        name, available = self.globals[interface]
        version = min(version, available)
        identifier = self.new_id(handler)
        self.send(self.registry, 0, uint(name) + string(interface) + uint(version, identifier))
        return identifier, version

    def dispatch(self):
        """Reads from the socket once and handles every complete message."""
        data = self.socket.recv(65536)
        if not data:
            raise ConnectionError("The display connection closed.")
        self.buffer += data
        while len(self.buffer) >= 8:
            target, word = struct.unpack_from("=II", self.buffer)
            size, opcode = word >> 16, word & 0xFFFF
            if size < 8 or len(self.buffer) < size:
                break
            body, self.buffer = self.buffer[8:size], self.buffer[size:]
            handler = self.handlers.get(target)
            if handler:
                handler(opcode, body)

    def roundtrip(self):
        done = []
        callback = self.new_id(lambda opcode, body: done.append(True))
        self.send(DISPLAY, 0, uint(callback))  # sync
        while not done:
            self.dispatch()

    def _display_event(self, opcode, body):
        if opcode == 0:  # error(object, code, message)
            code = struct.unpack_from("=II", body)[1]
            message = body[12:].split(b"\0")[0].decode(errors="replace")
            raise ConnectionError(f"Wayland protocol error {code}: {message}")

    def _registry_event(self, opcode, body):
        if opcode == 0:
            name, length = struct.unpack_from("=II", body)
            interface = body[8:8 + length - 1].decode()
            version = struct.unpack_from("=I", body, 8 + length + (-length % 4))[0]
            self.globals.setdefault(interface, (name, version))


class IdleWatcher:
    """Calls on_idle after `seconds` without input and on_resume on the next input."""

    def __init__(self, seconds, on_idle, on_resume, display=None):
        self.on_idle = on_idle
        self.on_resume = on_resume
        self.connection = Connection(display)
        connection = self.connection
        if "ext_idle_notifier_v1" not in connection.globals or "wl_seat" not in connection.globals:
            raise ConnectionError("The compositor does not report input idle time.")
        self.seat, _ = connection.bind("wl_seat", 1)
        self.notifier, self.version = connection.bind("ext_idle_notifier_v1", 2)
        self.notification = None
        self.watch(seconds)

    def watch(self, seconds):
        connection = self.connection
        if self.notification:
            connection.send(self.notification, 0)  # destroy
        self.notification = connection.new_id(self._event)
        # Version 2 measures input only, so a playing video does not hide idleness.
        opcode = 2 if self.version >= 2 else 1
        connection.send(self.notifier, opcode, uint(self.notification, int(seconds * 1000), self.seat))
        connection.roundtrip()

    def _event(self, opcode, body):
        if opcode == 0:
            self.on_idle()
        elif opcode == 1:
            self.on_resume()

    def fileno(self):
        return self.connection.fileno()

    def dispatch(self):
        self.connection.dispatch()

    def close(self):
        self.connection.close()
