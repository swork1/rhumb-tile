"""Streams of small symbols, packed with rANS (section 5 of the spec), and the library of odds (appendix B)."""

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


class Library:
    def __init__(self, path):
        with open(path, "rb") as f:
            b = Bytes(f.read())
        need(b.take(4) == b"RHLB" and b.u8() == 1, "not a library of this format")

        def tables():
            return [Table([b.varint() for _ in range(256)]) for _ in range(b.u8())]

        def types(contexts, tables):
            found = [b.take(contexts) for _ in range(b.u8())]
            need(all(max(t) < len(tables) for t in found), "no such table")
            return found

        shapes = tables()
        self.shapes = shapes, types(SHAPE_CONTEXTS, shapes)
        both = tables()
        self.drawing = both, types(PROPERTY_CONTEXTS, both)
        self.other = both, types(PROPERTY_CONTEXTS, both)
        need(b.at == len(b.data), "library too long")


class Stream:
    """Made from its head; `fill` hands it its body."""

    def __init__(self, head, books):
        self.tables, types = books
        self.words, self.rare, self.length, kind = (head.varint() for _ in range(4))
        need(self.length >= 4 + 2 * self.words + self.rare, "stream too short")
        need(kind < len(types), "no such map type")
        self.table_of, context = bytearray(types[kind]), 0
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
