"""The tables of a map, and streams of small symbols packed with rANS (section 5 of the spec)."""

import zlib

ODDS = 2048
SHAPE_CONTEXTS = 1180
PROPERTY_CONTEXTS = 295


class Bad(Exception):
    """The file breaks a rule of the spec."""


def need(ok, why):
    if not ok:
        raise Bad(why)


def bits(v):
    return v.bit_length()


def zigzag(u):
    return -(u + 1) // 2 if u & 1 else u // 2


class Bytes:
    """A run of bytes that is read from front to back."""

    def __init__(self, data, at=0):
        self.data, self.at = data, at

    def u8(self):
        need(self.at < len(self.data), "ends early")
        self.at += 1
        return self.data[self.at - 1]

    def varint(self):
        value = 0
        for shift in range(0, 56, 7):
            byte = self.u8()
            value |= (byte & 127) << shift
            if byte < 128:
                need(value < 2**53, "number too large")
                return value
        raise Bad("number too long")

    def take(self, n):
        need(n <= len(self.data) - self.at, "ends early")
        self.at += n
        return self.data[self.at - n : self.at]


class Table:
    """The odds of all symbols, and for each of the 2,048 slots the symbol it belongs to."""

    def __init__(self, odds):
        need(sum(odds) == ODDS, "odds do not add up")
        self.odds, self.start, self.slots = odds, [], []
        for symbol, n in enumerate(odds):
            self.start.append(len(self.slots))
            self.slots += [symbol] * n


def unpack(data, size):
    """Raw DEFLATE that must give exactly `size` bytes."""
    unzip = zlib.decompressobj(-15)
    try:
        data = unzip.decompress(data, size + 1)
    except zlib.error as e:
        raise Bad("does not unpack") from e
    need(unzip.eof and not unzip.unused_data, "packed bytes do not end well")
    need(len(data) == size, "unpacks to another length")
    return data


class Tables:
    """The map's tables. For each kind of stream: the tables, and which one every context uses."""

    def __init__(self, data):
        packed = Bytes(data)
        size = packed.varint()
        need(size <= 2**20, "tables too long")
        b = Bytes(unpack(packed.take(len(data) - packed.at), size))

        def tables():
            found = [Table([b.varint() for _ in range(256)]) for _ in range(b.u8())]
            need(found, "no tables")
            return found

        def uses(contexts, tables):
            found = b.take(contexts)
            need(max(found) < len(tables), "a context uses no such table")
            return found

        shapes = tables()
        self.shapes = shapes, uses(SHAPE_CONTEXTS, shapes)
        both = tables()
        self.drawing = both, uses(PROPERTY_CONTEXTS, both)
        self.other = both, uses(PROPERTY_CONTEXTS, both)
        need(b.at == size, "tables go on")


class Stream:
    """Made from its head; `fill` hands it its body."""

    def __init__(self, head, tables):
        self.tables, uses = tables
        self.words, self.rare, self.length = (head.varint() for _ in range(3))
        need(self.length >= 4 + 2 * self.words + self.rare, "stream too short")
        self.table_of, context = bytearray(uses), 0
        for i in range(head.varint()):
            step = head.varint()
            need(step > 0 or i == 0, "contexts must go up")
            context += step
            need(context < len(self.table_of), "no such context")
            self.table_of[context] = head.u8()
            need(self.table_of[context] < len(self.tables), "no such table")

    def fill(self, body):
        self.body = body
        self.state = int.from_bytes(body[:4], "little")
        need(32768 <= self.state < 2**31, "bad starting state")
        self.word, self.word_end = 4, 4 + 2 * self.words
        self.next_rare, self.rare_end = self.word_end, self.word_end + self.rare
        self.bit, self.bit_end = 8 * self.rare_end, 8 * len(body)

    def sym(self, context):
        table, low = self.tables[self.table_of[context]], self.state % ODDS
        s = table.slots[low]
        self.state = table.odds[s] * (self.state // ODDS) + low - table.start[s]
        if self.state < 32768:
            need(self.word < self.word_end, "out of words")
            self.state = self.state << 16 | self.body[self.word] | self.body[self.word + 1] << 8
            self.word += 2
        if s == 255:
            need(self.next_rare < self.rare_end, "out of rare bytes")
            s = self.body[self.next_rare]
            self.next_rare += 1
        return s

    def pick(self, context, most):
        """A symbol that must be at most `most`."""
        s = self.sym(context)
        need(s <= most, "symbol out of range")
        return s

    def plain(self, n):
        need(self.bit + n <= self.bit_end, "out of plain bits")
        first, last = self.bit // 8, (self.bit + n + 7) // 8
        value = int.from_bytes(self.body[first:last], "little") >> self.bit % 8
        self.bit += n
        return value & (1 << n) - 1

    def finish(self, s):
        """The number that starts with symbol `s`."""
        if s < 128:
            return s
        need(s <= 228, "symbol out of range")
        if s == 228:
            return self.plain(53)
        e = (s - 128) // 4 + 7
        return 2**e + (s - 128) % 4 * 2 ** (e - 2) + self.plain(e - 2)

    def num(self, context):
        return self.finish(self.sym(context))

    def zig(self, context):
        return zigzag(self.num(context))

    def done(self):
        need(self.state == 32768, "stream does not end well")
        need(self.word == self.word_end and self.next_rare == self.rare_end, "stream has more than was read")
        left = self.bit_end - self.bit
        need(left < 8 and self.plain(left) == 0, "plain bits left over")
