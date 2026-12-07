from __future__ import annotations

import base64
import binascii
import re

KEY = re.compile(r'[a-z*][a-z0-9_.*-]*')
TOKEN = re.compile(r"[A-Za-z*][A-Za-z0-9!#$%&'*+.^_`|~:/-]*")
NUMBER = re.compile(r'-?[0-9]+(?:\.[0-9]+)?')


class Invalid(ValueError):
    pass


class Parser:
    def __init__(self, text: str):
        self.text = text
        self.i = 0

    def take(self, char: str) -> bool:
        if self.text.startswith(char, self.i):
            self.i += len(char)
            return True
        return False

    def spaces(self) -> None:
        while self.take(' '):
            pass

    def key(self) -> str:
        match = KEY.match(self.text, self.i)
        if not match:
            raise Invalid()
        self.i = match.end()
        return match.group()

    def bare(self):
        s = self.text
        if self.take('?'):
            if self.i >= len(s) or s[self.i] not in '01':
                raise Invalid()
            value = s[self.i] == '1'
            self.i += 1
            return ('other', value)
        if self.take('%"'):
            data = bytearray()
            while self.i < len(s) and s[self.i] != '"':
                c = s[self.i]
                if c == '%':
                    part = s[self.i + 1:self.i + 3]
                    if len(part) != 2 or not re.fullmatch(r'[0-9a-f]{2}', part):
                        raise Invalid()
                    data.append(int(part, 16))
                    self.i += 3
                elif 0x20 <= ord(c) <= 0x7e:
                    data.append(ord(c))
                    self.i += 1
                else:
                    raise Invalid()
            if not self.take('"'):
                raise Invalid()
            try:
                data.decode('utf-8')
            except UnicodeDecodeError:
                raise Invalid()
            return ('other', None)
        if self.take('"'):
            while self.i < len(s) and s[self.i] != '"':
                c = s[self.i]
                self.i += 1
                if c == '\\':
                    if self.i >= len(s) or s[self.i] not in '\\"':
                        raise Invalid()
                    self.i += 1
                elif not 0x20 <= ord(c) <= 0x7e:
                    raise Invalid()
            if not self.take('"'):
                raise Invalid()
            return ('other', None)
        if self.take(':'):
            end = s.find(':', self.i)
            if end < 0:
                raise Invalid()
            data = s[self.i:end]
            if not re.fullmatch(r'[A-Za-z0-9+/]*={0,2}', data) or len(data.rstrip('=')) % 4 == 1:
                raise Invalid()
            try:
                raw = data.rstrip('=')
                padded = raw + '=' * ((-len(raw)) % 4)
                if '=' in data and data != padded:
                    raise Invalid()
                base64.b64decode(padded, validate=True)
            except (ValueError, binascii.Error):
                raise Invalid()
            self.i = end + 1
            return ('other', None)
        date = self.take('@')
        match = NUMBER.match(s, self.i)
        if match:
            value = match.group()
            self.i = match.end()
            pieces = value.lstrip('-').split('.')
            if date and len(pieces) != 1 or len(pieces[0]) > (12 if len(pieces) == 2 else 15) or len(pieces) == 2 and len(pieces[1]) > 3:
                raise Invalid()
            return ('other', None)
        if date:
            raise Invalid()
        match = TOKEN.match(s, self.i)
        if not match:
            raise Invalid()
        self.i = match.end()
        return ('token', match.group())

    def params(self) -> None:
        while self.take(';'):
            self.spaces()
            self.key()
            if self.take('='):
                self.bare()

    def item(self):
        value = self.bare()
        self.params()
        return value

    def member(self):
        if not self.take('('):
            return self.item()
        self.spaces()
        while not self.take(')'):
            self.item()
            if self.take(')'):
                self.params()
                return ('other', None)
            if not self.take(' '):
                raise Invalid()
            self.spaces()
        self.params()
        return ('other', None)


def parse_dictionary(data: bytes):
    try:
        s = data.decode('ascii')
        p = Parser(s)
        p.spaces()
        result = {}
        if p.i == len(s):
            return result, False
        while True:
            key = p.key()
            if p.take('='):
                value = p.member()
            else:
                value = ('other', True)
                p.params()
            result[key] = value
            whitespace_start = p.i
            while p.i < len(s) and s[p.i] in ' \t':
                p.i += 1
            if p.i == len(s):
                if '\t' in s[whitespace_start:p.i]:
                    raise Invalid()
                return result, False
            if not p.take(','):
                raise Invalid()
            while p.i < len(s) and s[p.i] in ' \t':
                p.i += 1
            if p.i == len(s):
                raise Invalid()
    except (UnicodeDecodeError, Invalid):
        return {}, True
