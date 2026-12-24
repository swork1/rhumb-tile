"""The properties of a layer, column by column, and its ids (sections 8 and 9 of the spec)."""

import struct

from streams import bits, need, zigzag

NOTHING = object()  # this feature does not have this property


def as_bits(v):
    return struct.unpack("<Q", struct.pack("<d", v))[0]


def as_number(b):
    v = struct.unpack("<d", struct.pack("<Q", b))[0]
    need(v - v == 0, "not a finite number")
    return v


class Texts:
    """The texts one tile brings, and how many of them came up so far."""

    def __init__(self, values):
        self.values, self.seen = values, 0

    def use(self, i):
        need(0 <= i <= self.seen and i < len(self.values), "no such text")
        self.seen += i == self.seen
        return self.values[i]


def texts_of(layers):
    """Every text in a tile's columns, once, in order; for the tile below to borrow."""
    return list(dict.fromkeys(v for columns in layers for _, values in columns for v in values if isinstance(v, str)))


class Columns:
    """Reads the columns of one layer. `above` is the same half of the layer above; `lent` gives the texts of the tile above."""

    def __init__(self, stream, texts, parents, spans, above, lent):
        self.s, self.texts, self.parents, self.spans, self.above, self.lent = stream, texts, parents, spans, above, lent
        self.recent = [[] for _ in parents]
        self.last_lent = -1
        self.out = []

    def read(self):
        count, name, column = self.s.num(250), 0, -1
        need(count <= 4096, "too many columns")
        for _ in range(count):
            up = self.s.num(276) if self.above is not None else 0
            if up:
                column += 1 + zigzag(up - 1)
                need(0 <= column < len(self.above), "no such column above")
                title, old = self.above[column]
            else:
                name += self.s.zig(251)
                title, old = self.texts.use(name), None
                name += 1
                need(isinstance(title, str), "a name must be a text")
            self.out.append((title, self.column(old)))
        need(len({title for title, _ in self.out}) == count, "two columns with one name")
        return self.out

    def column(self, old):
        values, rows = [NOTHING] * len(self.parents), range(len(self.parents))
        if old is not None and any(p is not None for p in self.parents):
            stays = who_stays(self.s, 270, self.parents)
            values = [old[p] if stay else NOTHING for p, stay in zip(self.parents, stays)]
            rows = [r for r in rows if not stays[r]]
        if not rows:
            return values
        rows = self.rows_with(rows)
        style = self.s.pick(256, 9)
        for r, v in zip(rows, self.values(style, rows)):
            values[r] = v
        return values

    def rows_with(self, rows):
        s, how = self.s, self.s.pick(252, 2)
        if how == 0:
            return rows
        if how == 1:
            back = s.num(253)
            need(back < len(self.out), "no such column")
            like = self.out[-1 - back][1]
            return [r for r in rows if like[r] is not NOTHING]
        found, at, on = [], 0, False
        while at < len(rows):
            n = s.num(254 if on else 255)
            need(at + n <= len(rows), "more rows than there are")
            need(n or at == 0, "empty run")
            found += rows[at : at + n] if on else []
            at, on = at + n, not on
        return found

    def values(self, style, rows):
        if style < 7:
            return self.words(style, rows)
        return self.decimals(style, rows) if style < 9 else self.exact(rows)

    def words(self, style, rows):
        s, texts, own, last, context, out = self.s, self.texts, [], None, 0, []
        for r in rows:
            k, recent = s.sym(style * 20 + min(19, context)), self.recent[r]
            context = 3 if k >= 238 else k
            # A text is known by where it is from and its number there.
            if k == 0:
                text = 0, texts.seen
                texts.use(texts.seen)
            elif k == 1:
                need(last, "no row before")
                text = last
            elif k == 2 or 240 <= k <= 253:
                i = 0 if k == 2 else k - 239
                need(i < len(recent), "recent list is shorter")
                text = recent[i]
            elif k == 3:
                text = 0, texts.seen - 1 - s.num(200 + style)
                need(text[1] >= 0, "no such text")
            elif k == 238:
                need(self.above is not None, "no layer above")
                self.last_lent += 1 + s.zig(277)
                text = 1, self.last_lent
                need(0 <= text[1] < len(self.lent()), "no such text above")
            else:
                need(k < 234 and k - 4 < len(own), "no such text in this column")
                text = own[k - 4]
            if text not in own:
                own.append(text)
            if text in recent:
                recent.remove(text)
            recent.insert(0, text)
            del recent[15:]
            last = text
            out.append(self.lent()[text[1]] if text[0] else texts.values[text[1]])
        return out

    def decimals(self, style, rows):
        s, scale, size, total, out = self.s, 10 ** self.s.pick(258, 9), 0, 0, []
        for _ in rows:
            u = s.num(style * 20 + min(19, size))
            size = bits(u)
            total = zigzag(u) + (total if style == 8 else 0)
            need(abs(total) < 2**53, "number too large")
            out.append(total / scale)
        return out

    def exact(self, rows):
        s, along, guess, out = self.s, self.s.pick(259, 1), 0, []
        factor = as_number(s.plain(24) << 40) if along else 0
        for r in rows:
            context = 0
            if along:
                length, cut = self.spans()[r]
                guess = as_bits(length * factor)
                context = min(9, bits(int(length)) // 2) + 10 * cut
            step = s.sym(180 + context)
            n = (step + 1) // 2
            need(n <= 64, "symbol out of range")
            off = 2 ** (n - 1) + s.plain(n - 1) if n else 0
            guess += -off if step & 1 else off
            need(0 <= guess < 2**64, "number out of range")
            out.append(as_number(guess))
        return out


def who_stays(s, context, parents):
    """For each feature whether it keeps what its parent has."""
    how, last, out = s.pick(context, 2), 0, []
    for p in parents:
        if p is not None and how == 1:
            last = s.pick(context + 1 + last, 1)
        out.append(p is not None and (how == 0 or how == 1 and last == 1))
    return out


def read_ids(s, parents, above):
    """The ids of one layer. `above` are the ids of the layer above, or None."""
    if not s.pick(257, 1):
        return [0] * len(parents)
    stays = [False] * len(parents)
    if any(p is not None for p in parents):
        stays = who_stays(s, 273, parents)
    out, total, digit = [], 0, 0
    for p, stay in zip(parents, stays):
        if stay:
            out.append(above[p])
            continue
        e = s.pick(240 + digit, 10)
        if e == 10:
            out.append(s.plain(64))
            continue
        digit, total = e, total + s.zig(230)
        need(0 <= total * 10 + e < 2**64, "id out of range")
        out.append(total * 10 + e)
    return out
