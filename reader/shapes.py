"""The shapes of a layer: points, parts, and the triangles that fill areas (section 7 of the spec)."""

import math

from streams import bits, need, zigzag

FAR = 2**24
FULL_HOLES = 500


class Part:
    def __init__(self, points, kind, closed, feature):
        self.points, self.kind, self.closed, self.feature = points, kind, closed, feature

    def walk_list(self):
        """The points with an end at both sides, for repeating them."""
        p = self.points
        return [p[-1], *p, p[0], p[1 % len(p)]] if self.closed else [p[0], *p, p[-1]]


class Shapes:
    """What came out: for each feature its type, parts, roles, triangles and parent."""

    def __init__(self):
        self.kinds, self.parts, self.roles, self.triangles, self.parents = [], [], [], [], []

    def spans(self, extent):
        """For each feature the length of its shape, and whether it is cut by the tile's edge."""
        found = []
        for parts in self.parts:
            length, cut = 0.0, False
            for part in parts:
                p = part.points + part.points[:1] if part.closed else part.points
                cut = cut or any(x < 0 or y < 0 or x >= extent or y >= extent for x, y in p)
                for (x, y), (x2, y2) in zip(p, p[1:]):
                    dx, dy = x2 - x, y2 - y
                    length += math.sqrt(dx * dx + dy * dy)
            found.append((max(length, 0.5), cut))
        return found


def turned(px, py):
    """The larger and smaller side of the last move, which of the two is larger, and how it slopes."""
    a, b, swap = abs(px), abs(py), abs(py) > abs(px)
    if swap:
        a, b = b, a
    return a, swap, 0 if b == 0 else 1 if 4 * b < a else 2 if 2 * b < a else 3


def rounded(v):
    low = math.floor(v)
    return low + (v - low >= 0.5)


class Reader:
    """Reads one layer. `above` is the layer above with (qx, qy), when this one grows."""

    def __init__(self, stream, head, above):
        self.s, self.head, self.out = stream, head, Shapes()
        self.kind = self.length_class = 0
        self.start_class, self.path = 9, 0
        self.at = self.start = (0, 0)
        self.sent = {}  # place -> (walk list, index) of the point sent last there
        self.last_followed, self.followed = -1, 0
        self.above = self.parts_above(*above) if head.grows else []
        self.points = self.parts = self.cuts = 0

    def parts_above(self, shapes, qx, qy):
        e, kept = self.head.extent, []
        for feature, parts in enumerate(shapes.parts):
            for part in parts:
                p = [(2 * x - qx * e, 2 * y - qy * e) for x, y in part.points]
                if not p:
                    continue
                xs, ys = [x for x, _ in p], [y for _, y in p]
                if max(xs) >= -512 and max(ys) >= -512 and min(xs) <= e + 512 and min(ys) <= e + 512:
                    kept.append(Part(p, part.kind, part.closed, feature))
        return kept

    def read(self):
        for i in range(self.head.features):
            self.feature(i)
        h = self.head
        need((self.points, self.parts, self.cuts) == (h.points, h.parts, h.triangles), "counts do not match")
        return self.out

    def feature(self, i):
        s, out = self.s, self.out
        kind = self.kind = s.pick(0 + self.kind, 3)
        count = s.num(4 + kind)
        need(self.parts + count <= self.head.parts, "too many parts")
        self.parts += count
        roles, closed, role = [], [kind == 3] * count, 0
        if kind == 3:
            for p in range(count):
                role = s.pick(24 + role, 2)
                roles.append(role)
                if self.head.open_rings:
                    closed[p] = not s.pick(27, 1)
        sizes = []
        for _ in range(count):
            n = s.num(8 + kind * 4 + self.length_class)
            self.length_class = min(3, bits(n) // 2)
            self.points += n
            need(self.points <= self.head.points, "too many points")
            sizes.append(n)
        self.parent = None
        parts = [Part(self.part(n, kind, ring) if n else [], kind, ring, i) for n, ring in zip(sizes, closed)]
        out.kinds.append(kind)
        out.parts.append(parts)
        out.roles.append(roles)
        out.parents.append(self.parent)
        out.triangles.append(self.cut(parts, roles) if kind == 3 else [])

    def check(self, x, y):
        far = FAR if self.head.wide else 32767
        need(-far <= x <= far and -far <= y <= far, "point too far away")
        return x, y

    def part(self, n, kind, closed):
        s = self.s
        if self.head.grows:
            self.followed = s.pick(784 + kind * 2 + self.followed, 1)
        if self.head.grows and self.followed:
            points = self.follow(n, kind)
            if self.head.start_mode == 1:
                self.start = points[0]
        else:
            points = self.own(n, kind)
        if self.head.repeats and kind > 1:
            ways = Part(points, kind, closed, None).walk_list()
            for index, p in enumerate(points):
                self.sent[p] = ways, index + 1
        self.at = points[-1]
        return points

    def first(self, kind):
        s, mode, low = self.s, self.head.start_mode, self.head.lowest
        if mode == 2:
            return low[0] + s.num(40), low[1] + s.num(41)
        if mode == 3:
            self.path += s.num(40)
            need(self.path < 2**32, "path too long")
            x, y = (sum((self.path >> 2 * b + odd & 1) << b for b in range(16)) for odd in (0, 1))
            return low[0] + x, low[1] + y
        dx = s.zig(44 + mode * 44 + kind * 11 + self.start_class)
        self.start_class = min(10, bits(abs(dx)))
        dy = s.zig(132 + mode * 33 + max(0, kind - 1) * 11 + self.start_class)
        x, y = self.start if mode else self.at
        if mode:
            self.start = x + dx, y + dy
        return x + dx, y + dy

    def own(self, n, kind):
        s, area = self.s, int(kind == 3)
        points = [self.check(*self.first(kind))]
        repeats, ways, index, step, run = self.head.repeats and kind > 1, None, 0, 0, 0
        moves = [(0, 0), (0, 0)]
        while len(points) < n:
            x, y = points[-1]
            found, asked = None, 0
            if repeats and run:
                if s.pick(34 + min(3, run - 1), 1):
                    index += step
                    found, run = ways[index], run + 1
                else:
                    run, asked = 0, 1
            if repeats and not found and (x, y) in self.sent:
                way = s.pick(38 + asked, 2)
                if way:
                    ways, index = self.sent[x, y]
                    step = 1 if way == 2 else -1
                    index += step
                    found, run = ways[index], 1
            if found:
                if index in (0, len(ways) - 1):
                    run = 0
                dx, dy = found[0] - x, found[1] - y
            elif len(points) == 1:
                dx = s.zig(198 + kind)
                dy = s.zig(202 + min(9, bits(abs(dx))) + area * 10)
            else:
                dx, dy = self.move(area, moves[-1], moves[-2] if area else None)
            points.append(self.check(x + dx, y + dy))
            moves = [moves[-1], (dx, dy)]
        return points

    def move(self, area, last, before):
        s, (px, py) = self.s, last
        a, swap, slope = turned(px, py)
        first = s.sym(222 + area * 40 + min(9, bits(a)) * 4 + slope)
        if before and 240 <= first <= 248:
            return (first - 240) // 3 - 1 - before[0], (first - 240) % 3 - 1 - before[1]
        u = zigzag(s.finish(first))
        w = s.zig(302 + area * 80 + min(9, bits(abs(u))) * 8 + (4 if u < 0 else 0) + slope)
        if swap:
            return -w if px < 0 else w, -u if py < 0 else u
        return -u if px < 0 else u, -w if py < 0 else w

    def nudge(self, context, point):
        r = self.s.pick(context, 8)
        return self.check(point[0] + r // 3 - 1, point[1] + r % 3 - 1)

    def follow(self, m, kind):
        s, area, extent = self.s, int(kind == 3), self.head.extent
        which = self.last_followed + 1 + s.zig(797 + kind)
        need(0 <= which < len(self.above), "no such part above")
        self.last_followed, part = which, self.above[which]
        need(part.kind == kind, "part above has another type")
        if self.parent is None:
            self.parent = part.feature
        above, size = part.points, len(part.points)
        if kind == 1:
            need(m == 1, "only single points can follow")
            return [self.nudge(807, above[0])]
        j, i = s.num(801 + area), s.num(803 + area)
        need(j < size and i < m, "no such point")
        points = [self.nudge(805 + area, above[j])]
        for _ in range(i):
            dx = s.zig(1150 + area)
            dy = s.zig(1152 + area * 10 + min(9, bits(abs(dx))))
            points.insert(0, self.check(points[0][0] + dx, points[0][1] + dy))
        used, before = 0, 0
        while len(points) < m:
            x, y = points[-1]
            reach = out = 0
            if part.closed or j + 1 < size:
                nx, ny = above[(j + 1) % size]
                reach = max(abs(nx - x), abs(ny - y))
                out = int(nx < 0 or ny < 0 or nx > extent or ny > extent)
            op = s.pick(808 + ((area * 4 + before) * 2 + out) * 11 + min(10, bits(reach)), 45)
            if op == 45:
                last = (x - points[-2][0], y - points[-2][1]) if len(points) > 1 else (0, 0)
                while len(points) < m:
                    last = self.move(area, last, None)
                    points.append(self.check(points[-1][0] + last[0], points[-1][1] + last[1]))
                break
            new, skipped = divmod(op, 5)
            new += s.num(988) if new == 8 else 0
            skipped += s.num(989) if skipped == 4 else 0
            used += 1 + skipped
            need(used <= size if part.closed else j + 1 + skipped < size, "past the end of the part above")
            j = (j + 1 + skipped) % size
            need(len(points) + new + 1 <= m, "too many new points")
            target = self.nudge(805 + area, above[j])
            for left in range(new, 0, -1):
                points.append(self.check(*self.between(area, points[-1], target, left)))
            points.append(target)
            before = (new > 0) + 2 * (skipped > 0)
        return points

    def between(self, area, here, target, left):
        s, (x, y) = self.s, here
        dx, dy = target[0] - x, target[1] - y
        swap = abs(dy) > abs(dx)
        a_side, b_side = (dy, dx) if swap else (dx, dy)
        length = abs(a_side)
        k = 0 if length < 16 else bits(length) - 4
        g = area * 3 + min(3, left) - 1
        a = s.sym(990 + g * 16 + (length // 2 if length < 16 else length >> k))
        if a == 200:
            v = s.num(1086)
            a = -(v + 1) // 2 if v & 1 else length + v // 2
        else:
            need(a < 16, "symbol out of range")
            a = (a << k) + s.plain(k)
        w = s.zig(1090 + g * 10 + min(9, bits(length)))
        if length:
            w += rounded(b_side * a / length)
        if a_side < 0:
            a = -a
        return (x + w, y + a) if swap else (x + a, y + w)

    def cut(self, parts, roles):
        """The triangles of all shapes of an area, each as three points."""
        shapes = []
        for part, role in zip(parts, roles):
            if role == 0:
                shapes.append([part.points])
            elif role == 1:
                need(shapes, "hole without a shape")
                shapes[-1].append(part.points)
        return [t for rings in shapes for t in self.cut_one(rings)]

    def cut_one(self, rings):
        s, how = self.s, self.s.pick(28, 2)
        if how == 1:
            return []
        need(all(len(ring) >= 3 for ring in rings), "ring too short to fold")
        need(len(rings) <= FULL_HOLES + 1, "too many holes")
        stops = sum(map(len, rings)) + 2 * (len(rings) - 1)
        self.count(stops - 2)
        return Fold(s, rings, stops, how == 2).run()

    def count(self, triangles):
        self.cuts += triangles
        need(self.cuts <= self.head.triangles, "too many triangles")


class Fold:
    """Fold marks: a walk around a shape that says at each corner how many triangles end there."""

    def __init__(self, stream, rings, stops, broken):
        self.s, self.rings, self.stops, self.broken = stream, rings, stops, broken
        self.size = min(stops, 5) - 3
        self.leftmost = {h: min(range(len(r)), key=lambda i, r=r: r[i]) for h, r in enumerate(rings) if h}
        self.stack, self.found, self.stop, self.last = [], [], 0, 0

    @staticmethod
    def turn(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return (v > 0) - (v < 0)

    def gap(self):
        wait = self.s.num(29)
        need(wait > 0, "no stops before the next hole")
        return wait

    def run(self):
        self.wait = self.gap() if self.leftmost else 0
        self.tour(self.rings[0], 0, 0)
        need(self.stop == self.stops and not self.leftmost, "a hole was not visited")
        return self.found

    def tour(self, ring, first, again):
        # A list of visits still to make, not recursion: a shape may have hundreds of holes, one inside the walk of another.
        todo = [(ring, i % len(ring)) for i in range(first + len(ring) + again - 1, first - 1, -1)]
        while todo:
            ring, i = todo.pop()
            c = ring[i]
            self.visit(c, ring[(i + 1) % len(ring)])
            self.wait -= 1
            if self.wait == 0:
                need(self.leftmost, "no holes left")
                rank = self.s.num(30)
                need(rank < len(self.leftmost), "no such hole")

                def far(h):
                    x, y = self.rings[h][self.leftmost[h]]
                    return (x - c[0]) ** 2 + (y - c[1]) ** 2, h

                hole = sorted(self.leftmost, key=far)[rank]
                start = self.s.num(31)
                entry, inner = self.leftmost.pop(hole), self.rings[hole]
                need(start <= len(inner), "no such corner")
                start = start - 1 if start else entry
                self.wait = self.gap() if self.leftmost else 0
                todo.append((ring, i))
                todo += [(inner, q % len(inner)) for q in range(start + len(inner), start - 1, -1)]

    def visit(self, c, after):
        stack = self.stack
        self.stop += 1
        need(self.stop <= self.stops, "too many stops")
        m = 0
        if self.stop == self.stops:
            m = len(stack) - 1
        elif len(stack) > 1 and (self.broken or self.turn(stack[-2], stack[-1], c) >= 0):
            a, b = stack[-2:]
            under = self.turn(stack[-3], a, c) + 1 if len(stack) > 2 else 3
            bend = 12 * (self.turn(b, c, after) + 1) + 4 * (self.turn(a, c, after) + 1)
            m = self.s.num(462 + 108 * self.size + 36 * self.last + bend + under)
            need(m < len(stack), "too many triangles end here")
        self.last = min(2, m)
        for _ in range(m):
            b = stack.pop()
            turn = self.turn(stack[-1], b, c)
            if not (self.broken and turn and self.s.pick(32 + (turn < 0), 1)):
                self.found.append((stack[-1], b, c))
        stack.append(c)
