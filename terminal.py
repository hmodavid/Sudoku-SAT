"""Terminal cru multiplataforma (so biblioteca padrao): VT, teclado, mouse e tela alternativa."""
from __future__ import annotations
import os
import shutil
import sys
import time

IS_WIN = os.name == "nt"
if IS_WIN:
    import msvcrt
else:
    import select
    import termios
    import tty

_WIN_KEYS = {"H": "up", "P": "down", "K": "left", "M": "right", "G": "home", "O": "end",
             "S": "delete", "I": "pgup", "Q": "pgdn"}
_NIX_KEYS = {"A": "up", "B": "down", "C": "right", "D": "left", "H": "home", "F": "end"}
_NIX_TILDE = {"3": "delete", "5": "pgup", "6": "pgdn", "1": "home", "4": "end", "7": "home", "8": "end"}


def _mouse(seq: str):
    """Sequencia SGR '<b;x;yM' -> 'mouse:<botao>:<x>:<y>' (coordenadas a partir de 0); so pressionar e rolar."""
    try:
        b, x, y = (int(p) for p in seq[1:-1].split(";"))
    except ValueError:
        return None
    if seq[-1] != "M" or b & 32:
        return None
    if b >= 64:
        return f"mouse:{'wheeldown' if b & 1 else 'wheelup'}:{x - 1}:{y - 1}"
    kind = {0: "left", 1: "middle", 2: "right"}.get(b & 3)
    return f"mouse:{kind}:{x - 1}:{y - 1}" if kind else None


def parse_input(data: str) -> list:
    """Texto cru do terminal -> lista de teclas ('a', 'up', 'enter', 'esc', 'mouse:left:10:4'...)."""
    keys, i, n = [], 0, len(data)
    while i < n:
        ch = data[i]
        if ch == "\x1b":
            if i + 1 < n and data[i + 1] in "[O":
                j = i + 2
                while j < n and not (data[j].isalpha() or data[j] == "~"):
                    j += 1
                seq = data[i + 2:j + 1]
                if seq.startswith("<"):
                    ev = _mouse(seq)
                    if ev:
                        keys.append(ev)
                elif seq.endswith("~"):
                    keys.append(_NIX_TILDE.get(seq[:-1].split(";")[0], "?"))
                elif seq:
                    keys.append(_NIX_KEYS.get(seq[-1], "?"))
                i = j + 1
                continue
            keys.append("esc")
        elif ch in "\r\n":
            keys.append("enter")
        elif ch in "\x7f\x08":
            keys.append("backspace")
        elif ch == "\t":
            keys.append("tab")
        elif ch == "\x03":
            keys.append("ctrl-c")
        elif ch >= " ":
            keys.append(ch)
        i += 1
    return keys


class Terminal:
    def __init__(self, mouse: bool = True):
        self.want_mouse = mouse
        self.mouse = False
        self.vt_in = False
        self._old_win_mode = None

    def __enter__(self):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
        if IS_WIN:
            self._win_enable_output()
            self.vt_in = self._win_enable_input()
        else:
            self.fd = sys.stdin.fileno()
            self.old = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)
        self.mouse = self.want_mouse and (not IS_WIN or self.vt_in)
        self.write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J" + ("\x1b[?1000h\x1b[?1006h" if self.mouse else ""))
        return self

    def __exit__(self, *a):
        self.write(("\x1b[?1006l\x1b[?1000l" if self.mouse else "") + "\x1b[0m\x1b]111\x07\x1b[?7h\x1b[?25h\x1b[?1049l")
        if IS_WIN:
            self._win_restore_input()
        else:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)

    # -- Windows: saida VT, entrada VT (necessaria para o mouse) e restauracao
    @staticmethod
    def _k32():
        import ctypes
        k = ctypes.windll.kernel32
        k.GetStdHandle.restype = ctypes.c_void_p
        k.GetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        k.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        return k, ctypes

    def _win_enable_output(self):
        k, ct = self._k32()
        h = k.GetStdHandle(-11)
        mode = ct.c_ulong()
        if k.GetConsoleMode(h, ct.byref(mode)):
            k.SetConsoleMode(h, mode.value | 0x0004)

    def _win_enable_input(self) -> bool:
        try:
            k, ct = self._k32()
            h = k.GetStdHandle(-10)
            mode = ct.c_ulong()
            if not k.GetConsoleMode(h, ct.byref(mode)):
                return False
            self._old_win_mode = mode.value
            # entrada VT (0x200) liga o mouse por sequencias; sem QuickEdit (0x40) o clique chega ao app
            return bool(k.SetConsoleMode(h, (mode.value | 0x0200 | 0x0080) & ~0x0040))
        except Exception:
            return False

    def _win_restore_input(self):
        if self._old_win_mode is not None:
            try:
                k, _ = self._k32()
                k.SetConsoleMode(k.GetStdHandle(-10), self._old_win_mode)
            except Exception:
                pass

    def set_bg(self, rgb):
        """Pinta o fundo padrao do terminal (OSC 11): elimina faixas nas bordas."""
        self.write("\x1b]11;#%02x%02x%02x\x07" % tuple(rgb))

    @staticmethod
    def size():
        for f in (sys.__stdout__, sys.__stderr__, sys.__stdin__):
            try:
                sz = os.get_terminal_size(f.fileno())
                if sz.columns > 0 and sz.lines > 0:
                    return sz.columns, sz.lines
            except Exception:
                continue
        sz = shutil.get_terminal_size((100, 30))
        return sz.columns, sz.lines

    @staticmethod
    def write(s: str):
        sys.stdout.write(s)
        sys.stdout.flush()

    def read_keys(self, timeout: float = 0.0) -> list:
        if not IS_WIN:
            return self._nix(timeout)
        return self._win_vt(timeout) if self.vt_in else self._win_legacy(timeout)

    def _nix(self, timeout):
        r, _, _ = select.select([sys.stdin], [], [], max(0.0, timeout))
        if not r:
            return []
        return parse_input(os.read(self.fd, 1024).decode("utf-8", "ignore"))

    def _win_vt(self, timeout):
        end = time.perf_counter() + timeout
        while True:
            data = ""
            while msvcrt.kbhit():
                data += msvcrt.getwch()
            if data:
                return parse_input(data)
            if time.perf_counter() >= end:
                return []
            time.sleep(0.004)

    def _win_legacy(self, timeout):
        end = time.perf_counter() + timeout
        while True:
            keys = []
            while msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch in ("\x00", "\xe0"):
                    keys.append(_WIN_KEYS.get(msvcrt.getwch(), "?"))
                else:
                    keys += parse_input(ch)
            if keys or time.perf_counter() >= end:
                return keys
            time.sleep(0.004)
