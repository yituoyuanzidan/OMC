
import random


GAMES = [
    {"id": "gomoku", "name": "五子棋", "players": 2, "net": True,
     "desc": "15×15，先连五子者胜。可以邀请好友、匹配真人，也可以跟 AI 下。"},
    {"id": "go", "name": "围棋", "players": 2, "net": False,
     "desc": "9×9 小盘，数子定胜负。目前先做跟 AI 下。"},
    {"id": "landlord", "name": "斗地主", "players": 3, "net": False,
     "desc": "三个人斗一副牌，你当地主，两个 AI 当农民。"},
    {"id": "duel", "name": "一对一·21 点", "players": 2, "net": False,
     "desc": "你和对家各摸牌比点数，21 点最大、爆点直接输。"},
    {"id": "tic", "name": "三连棋", "players": 2, "net": True,
     "desc": "3×3 连成一线赢，规则最简单，适合热身。"},
    {"id": "rps", "name": "猜拳", "players": 2, "net": False,
     "desc": "石头剪刀布，五局三胜。先跟 AI 玩。"},
]

GAME_NAMES = {g["id"]: g["name"] for g in GAMES}
NET_GAMES = [g["id"] for g in GAMES if g.get("net")]


def game_name(gid):
    return GAME_NAMES.get(gid, gid or "对局")



DIRS = ((1, 0), (0, 1), (1, 1), (1, -1))


class Gomoku(object):
    SIZE = 15

    def __init__(self):
        self.size = self.SIZE
        self.reset()

    def reset(self):
        self.board = [[0] * self.size for _ in range(self.size)]
        self.last = None
        self.moves = 0

    def inside(self, r, c):
        return 0 <= r < self.size and 0 <= c < self.size

    def place(self, r, c, who):
        if not self.inside(r, c) or self.board[r][c]:
            return False
        self.board[r][c] = who
        self.last = (r, c)
        self.moves += 1
        return True

    def winner(self):
        if not self.last:
            return 0
        r, c = self.last
        who = self.board[r][c]
        for dr, dc in DIRS:
            n = 1
            for sign in (1, -1):
                k = 1
                while True:
                    rr, cc = r + dr * k * sign, c + dc * k * sign
                    if not self.inside(rr, cc) or self.board[rr][cc] != who:
                        break
                    n += 1
                    k += 1
            if n >= 5:
                return who
        return 0

    def full(self):
        return self.moves >= self.size * self.size

    def winner_line(self):
        if not self.last:
            return []
        r, c = self.last
        who = self.board[r][c]
        if not who:
            return []
        for dr, dc in DIRS:
            left, right = [], []
            for sign, box in ((1, right), (-1, left)):
                k = 1
                while True:
                    rr, cc = r + dr * k * sign, c + dc * k * sign
                    if not self.inside(rr, cc) or self.board[rr][cc] != who:
                        break
                    box.append((rr, cc))
                    k += 1
            pts = list(reversed(left)) + [(r, c)] + right
            if len(pts) >= 5:
                return pts
        return []



    _PAT = (
        ("XXXXX", 5),
        (".XXXX.", 4),
        ("XXXX.", 4), (".XXXX", 4),
        ("XXX.X", 4), ("X.XXX", 4), ("XX.XX", 4),
        (".XXX.", 3), (".XX.X.", 3), (".X.XX.", 3),
        ("XXX", 2), ("XX.X", 2), ("X.XX", 2),
        (".XX.", 1), (".X.X.", 1), ("XX", 1),
    )

    def _line_text(self, r, c, dr, dc, who):
        out = []
        for k in range(-4, 5):
            if k == 0:
                out.append("X")
                continue
            rr, cc = r + dr * k, c + dc * k
            if not self.inside(rr, cc):
                out.append("O")
            else:
                v = self.board[rr][cc]
                out.append("X" if v == who else ("." if v == 0 else "O"))
        return "".join(out)

    def _levels(self, r, c, who):
        res = []
        for dr, dc in DIRS:
            t = self._line_text(r, c, dr, dc, who)
            lv = 0
            for pat, level in self._PAT:
                if pat in t:
                    lv = level
                    break
            res.append(lv)
        return res

    def _eval_point(self, r, c, who):
        lv = self._levels(r, c, who)
        n5 = lv.count(5)
        n4 = lv.count(4)
        n3 = lv.count(3)
        n2 = lv.count(2)
        if n5:
            return 10000000
        v = n4 * 120000 + n3 * 9000 + n2 * 260 + lv.count(1) * 18
        if n4 >= 2:
            v += 700000
        elif n4 and n3:
            v += 260000
        if n3 >= 2:
            v += 80000
        return v

    def ai_move(self, me=2, level=2):
        if self.moves == 0:
            mid = self.size // 2
            return mid, mid
        opp = 3 - me
        cand = set()
        for r in range(self.size):
            for c in range(self.size):
                if self.board[r][c]:
                    for dr in range(-2, 3):
                        for dc in range(-2, 3):
                            rr, cc = r + dr, c + dc
                            if self.inside(rr, cc) and not self.board[rr][cc]:
                                cand.add((rr, cc))
        if not cand:
            for r in range(self.size):
                for c in range(self.size):
                    if not self.board[r][c]:
                        cand.add((r, c))
        for (r, c) in cand:
            if self._eval_point(r, c, me) >= 10000000:
                return r, c
        for (r, c) in cand:
            if self._eval_point(r, c, opp) >= 10000000:
                return r, c
        best, best_v = None, -1.0
        mid = self.size // 2
        for (r, c) in cand:
            mine = self._eval_point(r, c, me)
            theirs = self._eval_point(r, c, opp)
            v = mine + theirs * 0.92
            v += random.random() * 6
            v -= (abs(r - mid) + abs(c - mid)) * 0.3
            if v > best_v:
                best_v, best = v, (r, c)
        return best or (mid, mid)



class Go(object):
    SIZE = 9

    def __init__(self):
        self.size = self.SIZE
        self.reset()

    def reset(self):
        self.board = [[0] * self.size for _ in range(self.size)]
        self.passes = 0
        self.captured = {1: 0, 2: 0}
        self.ko = None
        self.last = None
        self.moves = []

    def inside(self, r, c):
        return 0 <= r < self.size and 0 <= c < self.size

    def _group(self, r, c):
        who = self.board[r][c]
        stack = [(r, c)]
        seen = {(r, c)}
        lib = set()
        while stack:
            rr, cc = stack.pop()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                r2, c2 = rr + dr, cc + dc
                if not self.inside(r2, c2):
                    continue
                v = self.board[r2][c2]
                if v == 0:
                    lib.add((r2, c2))
                elif v == who and (r2, c2) not in seen:
                    seen.add((r2, c2))
                    stack.append((r2, c2))
        return seen, len(lib)

    def play(self, r, c, who):
        if not self.inside(r, c) or self.board[r][c]:
            return False, 0
        if self.ko == (r, c):
            return False, 0
        self.board[r][c] = who
        opp = 3 - who
        taken = 0
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            r2, c2 = r + dr, c + dc
            if self.inside(r2, c2) and self.board[r2][c2] == opp:
                grp, lib = self._group(r2, c2)
                if lib == 0:
                    for (rr, cc) in grp:
                        self.board[rr][cc] = 0
                    taken += len(grp)

        grp, lib = self._group(r, c)
        if lib == 0 and taken == 0:
            self.board[r][c] = 0
            return False, 0
        self.captured[who] += taken
        self.ko = (r, c) if taken == 1 and len(grp) == 1 else None
        self.last = (r, c)
        self.moves.append((r, c))
        self.passes = 0
        return True, taken

    def pass_turn(self):
        self.passes += 1
        return self.passes >= 2

    def score(self):
        blacks = 0
        whites = 0
        seen = set()
        for r in range(self.size):
            for c in range(self.size):
                v = self.board[r][c]
                if v == 1:
                    blacks += 1
                elif v == 2:
                    whites += 1
                elif (r, c) not in seen:

                    area = set()
                    stack = [(r, c)]
                    seen.add((r, c))
                    around = set()
                    while stack:
                        rr, cc = stack.pop()
                        area.add((rr, cc))
                        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            r2, c2 = rr + dr, cc + dc
                            if not self.inside(r2, c2):
                                continue
                            v2 = self.board[r2][c2]
                            if v2 == 0 and (r2, c2) not in seen:
                                seen.add((r2, c2))
                                stack.append((r2, c2))
                            elif v2:
                                around.add(v2)
                    if len(around) == 1:
                        if 1 in around:
                            blacks += len(area)
                        else:
                            whites += len(area)
        return blacks, whites


    _NB = ((1, 0), (-1, 0), (0, 1), (0, -1))
    _STARS = ((2, 2), (2, 6), (6, 2), (6, 6), (4, 4))

    def _scan(self):
        seen, out = set(), []
        for r in range(self.size):
            for c in range(self.size):
                if not self.board[r][c] or (r, c) in seen:
                    continue
                grp, lib = self._group(r, c)
                seen |= grp
                out.append((self.board[r][c], grp, lib))
        return out

    def _position_map(self, me):
        opp = 3 - me
        b = self.board
        val = {}
        seen = set()
        for r in range(self.size):
            for c in range(self.size):
                if b[r][c] or (r, c) in seen:
                    continue
                area, stack, near = set(), [(r, c)], {1: 0, 2: 0}
                seen.add((r, c))
                while stack:
                    rr, cc = stack.pop()
                    area.add((rr, cc))
                    for dr, dc in self._NB:
                        r2, c2 = rr + dr, cc + dc
                        if not self.inside(r2, c2):
                            continue
                        v = b[r2][c2]
                        if v:
                            near[v] += 1
                        elif (r2, c2) not in seen:
                            seen.add((r2, c2))
                            stack.append((r2, c2))
                n = len(area)
                if not n:
                    continue
                cx = sum(p[0] for p in area) / float(n)
                cy = sum(p[1] for p in area) / float(n)
                weight = 1.0 if n >= 12 else 0.6

                rep = max(0, near[me] - 4) * 0.9
                base = (near[me] - near[opp]) * 0.35 + n * 0.25 - rep
                for (rr, cc) in area:
                    val[(rr, cc)] = (6.0 * weight - (abs(rr - cx) + abs(cc - cy)) * 0.5
                                     + base)
        for r in range(self.size):
            for c in range(self.size):
                if b[r][c]:
                    continue
                s = 0.0
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        if dr == 0 and dc == 0:
                            continue
                        r2, c2 = r + dr, c + dc
                        if not self.inside(r2, c2) or not b[r2][c2]:
                            continue
                        w = 1.0 / (1 + abs(dr) + abs(dc))
                        s += w if b[r2][c2] == me else -w
                val[(r, c)] = val.get((r, c), 0.0) + s
        return val

    def _own_risk(self, me):
        total, biggest = 0, 0
        for color, grp, lib in self._scan():
            if color == me and lib <= 1:
                total += len(grp)
                if len(grp) > biggest:
                    biggest = len(grp)
        return total, biggest

    def _move_score(self, r, c, me, posv, weak, recent):
        opp = 3 - me
        b = self.board
        own_nb, opp_pts = {}, {}
        for dr, dc in self._NB:
            r2, c2 = r + dr, c + dc
            if not self.inside(r2, c2) or not b[r2][c2]:
                continue
            g, l = self._group(r2, c2)
            key = frozenset(g)
            if b[r2][c2] == me:
                own_nb[key] = l
            else:
                opp_pts.setdefault(key, set()).add((r2, c2))

        b[r][c] = me
        cleared, taken, grp, lib, opp_after = [], 0, set(), 0, []
        try:
            for dr, dc in self._NB:
                r2, c2 = r + dr, c + dc
                if not self.inside(r2, c2) or b[r2][c2] != opp:
                    continue
                g, l = self._group(r2, c2)
                if l == 0:
                    taken += len(g)
                    for (rr, cc) in g:
                        if b[rr][cc] == opp:
                            b[rr][cc] = 0
                            cleared.append((rr, cc))
            grp, lib = self._group(r, c)
            if lib == 0:
                return None
            for dr, dc in self._NB:
                r2, c2 = r + dr, c + dc
                if self.inside(r2, c2) and b[r2][c2] == opp:
                    g, l = self._group(r2, c2)
                    opp_after.append((frozenset(g), l))
        finally:
            for (rr, cc) in cleared:
                b[rr][cc] = opp
            b[r][c] = 0

        v = float(taken) * 16.0
        v += lib * 3.0
        v += len(grp) * 1.2

        saved = [k for k, l in own_nb.items() if l == 1]
        if saved and lib >= 2:

            v += sum(45.0 + len(k) * 8.0 for k in saved)
        if len(own_nb) >= 2:
            v += 16.0 * (len(own_nb) - 1)
        elif own_nb and lib >= 3:
            v += 1.5

        n_atari = sum(1 for _g, l in opp_after if l == 1)
        if n_atari >= 2:
            v += 52.0
        elif n_atari == 1:
            v += 14.0
        v += sum(len(_g) for _g, l in opp_after if l <= 2) * 1.5

        cut_same = sum(1 for _k, pts in opp_pts.items() if len(pts) >= 2)
        if cut_same:
            v += 24.0 * cut_same
            if sum(1 for _g, l in opp_after if l <= 2) >= 2:
                v += 12.0
        if len(opp_pts) >= 2:
            v += 14.0

        cnt = {1: 0, 2: 0}
        for dr, dc in self._NB:
            r2, c2 = r + dr, c + dc
            if self.inside(r2, c2) and self.board[r2][c2]:
                cnt[self.board[r2][c2]] += 1
        if cnt[opp] >= 3:
            v += 26.0
        if cnt[me] >= 3:
            v -= 22.0

        v += posv.get((r, c), 0.0)

        if not weak and (r, c) in self._STARS:
            v += 9.0
        if weak:
            d = min(abs(r - wr) + abs(c - wc) for (wr, wc) in weak)
            if d > 3:
                v -= 5.0
        if recent:
            dmin = min(abs(r - rr) + abs(c - cc) for (rr, cc) in recent)
            if dmin <= 1:
                v -= 9.0
            elif dmin <= 2:
                v -= 5.0
        return v + random.random() * 0.8

    def ai_move(self, me=2):
        if not any(any(row) for row in self.board):
            return (2, 2)
        opp = 3 - me
        posv = self._position_map(me)
        weak = []
        for _color, grp, lib in self._scan():
            if lib <= 2:
                weak.extend(grp)
        recent = self.moves[-3:]
        cands = []
        for r in range(self.size):
            for c in range(self.size):
                if self.board[r][c] or self.ko == (r, c):
                    continue
                v = self._move_score(r, c, me, posv, weak, recent)
                if v is not None:
                    cands.append((v, (r, c)))
        if not cands:
            return None
        cands.sort(reverse=True)



        best, best_net, best_v = None, -1e9, -1e9
        for v0, mv in cands[:8]:
            rec = self._place(mv[0], mv[1], me)
            if rec is None:
                continue
            reply, risk, big = 0.0, 0, 0
            try:
                risk, big = self._own_risk(me)
                for r in range(self.size):
                    for c in range(self.size):
                        if self.board[r][c] or self.ko == (r, c):
                            continue
                        v = self._move_score(r, c, opp, posv, weak, recent)
                        if v is not None and v > reply:
                            reply = v
            finally:
                self._unplace(rec)


            net = v0 - reply * 0.85 - risk * 10.0
            if big >= 5:
                net -= 26.0 + big * 4.0
            if net > best_net:
                best_net, best_v, best = net, v0, mv
        if best is None:
            return None
        return best if best_v >= 2.0 else None

    def _place(self, r, c, who):
        b = self.board
        if not self.inside(r, c) or b[r][c]:
            return None
        b[r][c] = who
        opp = 3 - who
        cleared = []
        for dr, dc in self._NB:
            r2, c2 = r + dr, c + dc
            if self.inside(r2, c2) and b[r2][c2] == opp:
                g, l = self._group(r2, c2)
                if l == 0:
                    for (rr, cc) in g:
                        if b[rr][cc] == opp:
                            b[rr][cc] = 0
                            cleared.append((rr, cc))
        g, l = self._group(r, c)
        if l == 0 and not cleared:
            b[r][c] = 0
            for (rr, cc) in cleared:
                b[rr][cc] = opp
            return None
        return (r, c, cleared, opp)

    def _unplace(self, rec):
        r, c, cleared, opp = rec
        self.board[r][c] = 0
        for (rr, cc) in cleared:
            self.board[rr][cc] = opp



def _rank(card):
    return card % 13 + 3


def _rank_name(v):
    return {11: "J", 12: "Q", 13: "K", 14: "A", 15: "2", 16: "小王",
            17: "大王"}.get(v, str(v))


def card_label(card):
    if card == 52:
        return "小王"
    if card == 53:
        return "大王"
    suit = "♠♥♣♦"[card // 13]
    return suit + _rank_name(_rank(card))


def new_deck():
    return list(range(54))


TYPE_NAMES = {"single": "单张", "pair": "对子", "triple": "三张",
              "triple1": "三带一", "triple2": "三带二", "straight": "顺子",
              "pairs": "连对", "plane": "飞机", "bomb": "炸弹",
              "rocket": "王炸", "four2": "四带二"}


def _card_val(card):
    if card == 52:
        return 16
    if card == 53:
        return 17
    return card % 13 + 3


def _seg_runs(vs):
    out, cur = [], []
    for v in sorted(vs):
        if cur and v == cur[-1] + 1:
            cur.append(v)
        else:
            if cur:
                out.append(cur)
            cur = [v]
    if cur:
        out.append(cur)
    return out


def play_type(cards):
    cards = list(cards or [])
    if not cards:
        return None, 0, 0
    if len(set(cards)) != len(cards):

        return None, 0, 0
    vals = sorted(_card_val(c) for c in cards)
    n = len(vals)
    cnt = {}
    for v in vals:
        cnt[v] = cnt.get(v, 0) + 1
    kinds = sorted(cnt.values(), reverse=True)
    has_joker = (52 in cards) or (53 in cards)

    if 52 in cards and 53 in cards:
        return ("rocket", 99, 2) if n == 2 else (None, 0, 0)
    if n == 1:
        return "single", vals[0], 1
    if has_joker:

        return None, 0, 0
    if n == 2:
        return ("pair", vals[0], 2) if vals[0] == vals[1] else (None, 0, 0)
    if n == 3:
        return ("triple", vals[0], 3) if kinds == [3] else (None, 0, 0)
    if n == 4:
        if kinds == [4]:
            return "bomb", vals[0], 4
        if kinds == [3, 1]:
            return "triple1", cnt_key(cnt, 3), 4
        return None, 0, 0
    if n == 5 and kinds == [3, 2]:
        return "triple2", cnt_key(cnt, 3), 5
    if n == 6 and kinds in ([4, 1, 1], [4, 2]):
        return "four2", cnt_key(cnt, 4), 6

    if n >= 5 and len(cnt) == n and vals[-1] <= 14:
        if all(vals[i] + 1 == vals[i + 1] for i in range(n - 1)):
            return "straight", vals[0], n

    if n >= 6 and n % 2 == 0 and kinds[0] == 2 and len(cnt) == n // 2:
        vs = sorted(cnt)
        if vs[-1] <= 14 and all(vs[i] + 1 == vs[i + 1] for i in range(len(vs) - 1)):
            return "pairs", vs[0], n

    tri = [v for v, k in cnt.items() if k == 3 and v <= 14]
    if len(tri) >= 2:
        for run in _seg_runs(tri):
            m = len(run)
            if m < 2:
                continue
            others = {v: k for v, k in cnt.items() if v not in run}
            osum = sum(others.values())
            singles_ok = all(k <= 2 for k in others.values())
            if osum == 0:
                return "plane", run[0], 3 * m
            if osum == m and singles_ok:
                return "plane", run[0], 4 * m
            if (osum == 2 * m and singles_ok
                    and all(k == 2 for k in others.values())):
                return "plane", run[0], 5 * m
    return None, 0, 0


def cnt_key(cnt, k):
    for v, n in cnt.items():
        if n == k:
            return v
    return 0


def beats(new, old):
    t1, v1, n1 = new
    t2, v2, n2 = old
    if not t1:
        return False
    if t1 == "rocket":
        return True
    if t2 == "rocket":
        return False
    if t1 == "bomb" and t2 != "bomb":
        return True
    if t2 == "bomb" and t1 != "bomb":
        return False
    if t1 != t2:
        return False
    if n1 != n2:
        return False
    return v1 > v2


class Landlord(object):

    def __init__(self):
        self.reset()

    def reset(self):
        deck = new_deck()
        random.shuffle(deck)
        self.hands = {1: deck[0:20], 2: deck[20:37], 3: deck[37:54]}
        for u in (1, 2, 3):
            self.hands[u].sort(key=_card_val)
        self.owner = 1
        self.turn = 1
        self.last = None
        self.last_type = (None, 0, 0)
        self.passes = 0
        self.over = False
        self.win = 0

    def hand(self, who):
        return list(self.hands[who])

    def label(self, who):
        if who == 1:
            return "你"
        return "农民%s" % ("A" if who == 2 else "B")

    def _remove(self, who, cards):
        for c in cards:
            if c in self.hands[who]:
                self.hands[who].remove(c)
        if not self.hands[who]:
            self.over = True
            self.win = who

    def play(self, who, cards):
        if self.over or who != self.turn:
            return False, "还没轮到你"
        if not cards:
            return False, "先选牌再出"
        hand = self.hands[who]
        if not set(cards) <= set(hand) or len(set(cards)) != len(cards):
            return False, "手里没有这几张"
        pt = play_type(cards)
        if not pt[0]:
            return False, "这个牌型不合法"
        if self.last and self.last[0] != who and not beats(pt, self.last_type):
            return False, "压不过上家"
        self._remove(who, cards)
        self.last = (who, list(cards))
        self.last_type = pt
        self.passes = 0
        if not self.over:
            self._next()
        return True, ""

    def pass_turn(self, who):
        if self.over or who != self.turn:
            return False, "还没轮到你"
        if not self.last or self.last[0] == who:
            return False, "你是这一轮的头一家，必须出牌"
        self.passes += 1
        if self.passes >= 2:
            self.last = None
            self.last_type = (None, 0, 0)
            self.passes = 0
        self._next()
        return True, ""

    def _next(self):
        self.turn = self.turn % 3 + 1


    def _groups(self, hand):
        g = {}
        for c in sorted(hand, key=_card_val):
            g.setdefault(_card_val(c), []).append(c)
        return g

    def _runs(self, g, need_count):
        vs = [v for v in sorted(g) if v <= 14 and len(g[v]) >= need_count]
        return _seg_runs(vs)

    def _find_beats(self, hand, need, allow_bomb=False):
        t, v, n = need
        if not t:
            return []
        g = self._groups(hand)
        out = []

        def add(cs):
            if not cs or out:
                return
            pt = play_type(cs)
            if pt[0] and beats(pt, need):
                out.append(list(cs))

        if t == "single":

            tiers = []
            for vv in sorted(g):
                if vv <= v:
                    continue
                n = len(g[vv])
                tiers.append((0 if n == 1 else (1 if n == 2 else (2 if n == 3 else 9)), vv))
            if tiers:
                tiers.sort()
                add([g[tiers[0][1]][0]])
        elif t == "pair":
            tiers = []
            for vv in sorted(g):
                if vv <= v or len(g[vv]) < 2:
                    continue
                tiers.append((0 if len(g[vv]) == 2 else (1 if len(g[vv]) == 3 else 9), vv))
            if tiers:
                tiers.sort()
                add(g[tiers[0][1]][:2])
        elif t == "triple":
            for vv in sorted(g):
                if vv > v and len(g[vv]) >= 3:
                    add(g[vv][:3])
                    break
        elif t in ("triple1", "triple2"):
            want = 1 if t == "triple1" else 2
            for vv in sorted(g):
                if vv <= v or len(g[vv]) < 3:
                    continue
                extra = []
                for v2 in sorted(g):
                    if v2 == vv or len(g[v2]) < want:
                        continue
                    extra = g[v2][:want]
                    break
                if extra:
                    add(g[vv][:3] + extra)
                    break
        elif t == "straight":
            for run in self._runs(g, 1):
                if len(run) < n:
                    continue
                for i in range(len(run) - n + 1):
                    seg = run[i:i + n]
                    if seg[0] > v:
                        add([g[s][0] for s in seg])
                        break
                if out:
                    break
        elif t == "pairs":
            m = n // 2
            for run in self._runs(g, 2):
                if len(run) < m:
                    continue
                for i in range(len(run) - m + 1):
                    seg = run[i:i + m]
                    if seg[0] > v:
                        add([c for s in seg for c in g[s][:2]])
                        break
                if out:
                    break
        elif t == "plane":

            if n % 5 == 0 and n % 3 != 0:
                m, wings = n // 5, 2
            elif n % 4 == 0:
                m, wings = n // 4, 1
            else:
                m, wings = n // 3, 0
            for run in self._runs(g, 3):
                if len(run) < m:
                    continue
                for i in range(len(run) - m + 1):
                    seg = run[i:i + m]
                    if seg[0] <= v:
                        continue
                    cs = [c for s in seg for c in g[s][:3]]
                    if wings:
                        extra = []
                        for v2 in sorted(g):
                            if v2 in seg or len(g[v2]) < wings:
                                continue
                            extra = g[v2][:wings]
                            break
                        if not extra:
                            continue
                        cs = cs + extra
                    add(cs)
                    break
                if out:
                    break
        elif t == "four2":
            for vv in sorted(g):
                if vv <= v or len(g[vv]) != 4:
                    continue
                cs = list(g[vv][:4])
                extra = []
                for v2 in sorted(g):
                    if v2 == vv:
                        continue
                    if len(g[v2]) >= 2:
                        extra = g[v2][:2]
                        break
                if not extra:
                    for v2 in sorted(g):
                        if v2 == vv:
                            continue
                        extra.append(g[v2][0])
                        if len(extra) == 2:
                            break
                add(cs + extra)
                break

        if out:
            return out[0]
        if not allow_bomb:
            return []

        if 52 in hand and 53 in hand:
            return [52, 53]
        if t == "rocket":
            return []
        bombs = [vv for vv in sorted(g) if len(g[vv]) == 4]
        if t == "bomb":
            for vv in bombs:
                if vv > v:
                    return list(g[vv][:4])
            return []
        if bombs:
            return list(g[bombs[0]][:4])
        return []

    def _pick_lead(self, hand):
        if not hand:
            return []
        if play_type(hand)[0]:
            return list(hand)
        g = self._groups(hand)

        for run in sorted(self._runs(g, 1), key=len, reverse=True):
            if len(run) >= 5:
                return [g[s][0] for s in run]
        for run in sorted(self._runs(g, 2), key=len, reverse=True):
            if len(run) >= 3:
                return [c for s in run for c in g[s][:2]]
        for vv in sorted(g):
            if vv <= 14 and len(g[vv]) == 1:
                return [g[vv][0]]
        for vv in sorted(g):
            if vv <= 14 and len(g[vv]) == 2:
                return list(g[vv][:2])
        for vv in sorted(g):
            if len(g[vv]) == 3:

                return list(g[vv][:3])
        return [min(hand, key=_card_val)]

    def hint(self, who):
        hand = self.hands.get(who) or []
        if not hand:
            return []
        need = self.last_type if (self.last and self.last[0] != who) else None
        if need and need[0]:
            return self._find_beats(hand, need, allow_bomb=True)
        return self._pick_lead(hand)


    def ai_play(self, who):
        hand = self.hands.get(who) or []
        if not hand:
            return []
        need = self.last_type if (self.last and self.last[0] != who) else None
        last_who = self.last[0] if self.last else 0
        pt_all = play_type(hand)

        if pt_all[0] and (not need or not need[0] or beats(pt_all, need)):
            return list(hand)
        if not need or not need[0]:
            return self._ai_lead(hand)
        lord_left = len(self.hands.get(1, []))
        me_left = len(hand)

        if who in (2, 3) and last_who in (2, 3) and last_who != who:
            if lord_left > 4 and me_left > 2:
                return []
        if me_left <= 2:
            return self._find_beats(hand, need, allow_bomb=True)
        enemy_min = (lord_left if who in (2, 3)
                     else min(len(self.hands.get(2, [])),
                              len(self.hands.get(3, []))))
        best = self._find_beats(hand, need, allow_bomb=enemy_min <= 3)
        if not best:
            return []

        if len(best) == 1 and me_left > 6 and need[1] <= 12:
            if _card_val(best[0]) >= 15:
                return []
        return best

    def _ai_lead(self, hand):
        if not hand:
            return []
        if play_type(hand)[0]:
            return list(hand)
        g = self._groups(hand)
        options = []
        for run in self._runs(g, 1):
            if len(run) >= 5:
                options.append([g[s][0] for s in run])
        for run in self._runs(g, 2):
            if len(run) >= 3:
                options.append([c for s in run for c in g[s][:2]])
        for vv in sorted(g):
            if len(g[vv]) == 3:
                cs = list(g[vv][:3])
                single = next((g[v2][0] for v2 in sorted(g)
                               if v2 != vv and len(g[v2]) == 1), None)
                if single is not None:
                    cs = cs + [single]
                options.append(cs)
        for vv in sorted(g):
            if len(g[vv]) == 2 and vv <= 14 and len(g[vv]) != 4:
                options.append(list(g[vv][:2]))
        for vv in sorted(g):
            if len(g[vv]) == 1 and vv <= 15:
                options.append([g[vv][0]])
        best, best_key = None, None
        for cs in options:
            pt = play_type(cs)
            if not pt[0]:
                continue
            key = (-len(cs), max(_card_val(c) for c in cs))
            if best_key is None or key < best_key:
                best_key, best = key, cs
        return best or [min(hand, key=_card_val)]

    def _ai_follow(self, hand, need):
        return self._find_beats(hand, need, allow_bomb=True)




def bj_value(cards):
    total = 0
    aces = 0
    for c in cards:
        if c >= 52:
            total += 10
            continue
        v = c % 13 + 1
        if v == 1:
            aces += 1
            total += 11
        elif v >= 11:
            total += 10
        else:
            total += v
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


class Blackjack(object):

    def __init__(self):
        self.reset()

    def reset(self):
        deck = [c for c in new_deck() if c < 52]
        random.shuffle(deck)
        self.deck = deck
        self.me = [self._draw(), self._draw()]
        self.opp = [self._draw(), self._draw()]
        self.done = False
        self.win = 0

    def _draw(self):
        if not self.deck:
            self.deck = [c for c in new_deck() if c < 52]
            random.shuffle(self.deck)
        return self.deck.pop()

    def my_value(self):
        return bj_value(self.me)

    def opp_value(self):
        return bj_value(self.opp)

    def hit(self):
        if self.done:
            return False
        self.me.append(self._draw())
        if bj_value(self.me) > 21:
            self.finish()
        return True

    def _ai_should_hit(self):
        v = bj_value(self.opp)
        if v <= 11:
            return True
        if v >= 17:
            return False
        hard = 0
        has_ace = False
        for c in self.opp:
            if c >= 52:
                hard += 10
            else:
                r = c % 13 + 1
                if r == 1:
                    has_ace = True
                    hard += 1
                elif r >= 11:
                    hard += 10
                else:
                    hard += r
        if has_ace and hard <= 16:
            return v <= 17
        return False

    def stand(self):
        if self.done:
            return False
        guard = 0
        while self._ai_should_hit() and len(self.opp) < 21 and guard < 20:
            self.opp.append(self._draw())
            guard += 1
        self.finish()
        return True

    def finish(self):
        self.done = True
        a = bj_value(self.me)
        b = bj_value(self.opp)
        if a > 21:
            self.win = 2
        elif b > 21:
            self.win = 1
        elif a > b:
            self.win = 1
        elif a < b:
            self.win = 2
        else:
            self.win = 0
        return self.win



class Tic(object):
    SIZE = 3
    LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8),
             (0, 3, 6), (1, 4, 7), (2, 5, 8),
             (0, 4, 8), (2, 4, 6))

    def __init__(self):
        self.reset()

    def reset(self):
        self.cells = [0] * 9
        self.moves = 0

    def place(self, idx, who):
        if not (0 <= idx < 9) or self.cells[idx]:
            return False
        self.cells[idx] = who
        self.moves += 1
        return True

    def winner(self):
        for a, b, c in self.LINES:
            if self.cells[a] and self.cells[a] == self.cells[b] == self.cells[c]:
                return self.cells[a]
        return 0

    def full(self):
        return self.moves >= 9

    def winner_line(self):
        for a, b, c in self.LINES:
            if self.cells[a] and self.cells[a] == self.cells[b] == self.cells[c]:
                return [a, b, c]
        return []

    def ai_move(self, me=2):
        opp = 3 - me
        for who in (me, opp):
            for i in range(9):
                if not self.cells[i]:
                    self.cells[i] = who
                    if self.winner() == who:
                        self.cells[i] = 0
                        return i
                    self.cells[i] = 0
        empties = [i for i in range(9) if not self.cells[i]]
        best = None
        best_v = -99
        for i in empties:
            self.cells[i] = me
            v = self._minimax(opp, me, 0)
            self.cells[i] = 0
            if v > best_v:
                best_v = v
                best = i
        return best if best is not None else (empties[0] if empties else 4)

    def _minimax(self, turn, me, depth):
        w = self.winner()
        if w == me:
            return 10 - depth
        if w and w != me:
            return depth - 10
        scores = []
        for i in range(9):
            if not self.cells[i]:
                self.cells[i] = turn
                scores.append(self._minimax(3 - turn, me, depth + 1))
                self.cells[i] = 0
        if not scores:
            return 0
        return max(scores) if turn == me else min(scores)



RPS_NAMES = ("石头", "剪刀", "布")


def rps_result(mine, opp):
    if mine == opp:
        return 0
    return 1 if (mine - opp) % 3 == 2 else 2


def rps_ai(history=None):
    if history:
        cnt = [0, 0, 0]
        for h in list(history)[-10:]:
            if h in (0, 1, 2):
                cnt[h] += 1
        if sum(cnt) >= 2:
            pick = cnt.index(max(cnt))
            if (pick + 1) % 3 == pick:
                return random.randint(0, 2)
            return (pick + 1) % 3
    return random.randint(0, 2)
