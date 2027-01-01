// Exhaustive placement search for test/order_audit.py. No coach data.
// Stream winners instead of retaining the search tree in memory.
#include <algorithm>
#include <array>
#include <iostream>
using Board = std::array<unsigned char, 128>;

static bool gravity(Board &b) {
  bool moved = false;
  for (int i = 119; i >= 0; --i) {
    int cell = b[i], link = cell >> 4;
    if (!cell || (cell & 4) || b[i + 8])
      continue;
    if (link == 4 && !b[i + 9]) {
      b[i + 9] = b[i + 1];
      b[i + 1] = 0;
    } else if (link != 0 && link != 1)
      continue;
    b[i + 8] = cell;
    b[i] = link == 1 ? b[i - 8] : 0;
    if (link == 1)
      b[i - 8] = 0;
    moved = true;
  }
  return moved;
}

struct Stats {
  int waves = 0, lines = 0;
};

static Stats settle(Board &b) {
  Stats out;
  constexpr int delta[] = {0, -8, 8, -1, 1};
  for (;;) {
    Board mask{};
    int lines = 0;
    for (int i = 0; i < 128; ++i) {
      int color = b[i] & 3;
      if (!color)
        continue;
      for (int d : {1, 8}) {
        int first = d == 1 ? i / 8 * 8 : 0, last = d == 1 ? first + 8 : 128;
        if (i + 3 * d >= last || (i >= first + d && (b[i - d] & 3) == color))
          continue;
        int end = i + d;
        while (end < last && (b[end] & 3) == color)
          end += d;
        if (end - i < 4 * d)
          continue;
        for (int j = i; j < end; j += d)
          mask[j] = 1;
        ++lines;
      }
    }
    if (!lines)
      return out;
    ++out.waves;
    out.lines += lines;
    for (int i = 0; i < 128; ++i)
      if (mask[i]) {
        b[i + delta[b[i] >> 4]] &= 7;
        b[i] = 0;
      }
    while (gravity(b)) {
    }
  }
}

// A clean position can start a clear only through a newly placed cell.
static bool match(const Board &b, int i) {
  int c = b[i] & 3;
  for (int d : {1, 8}) {
    int lo = d == 1 ? i / 8 * 8 : 0, hi = d == 1 ? lo + 8 : 128;
    int n = 1;
    for (int j = i - d; j >= lo && (b[j] & 3) == c; j -= d)
      ++n;
    for (int j = i + d; j < hi && (b[j] & 3) == c; j += d)
      ++n;
    if (n >= 4)
      return true;
  }
  return false;
}

struct Pose {
  int x, y, o;
};
static bool legal(const Board &b, int x, int y, int o) {
  if (x < 0 || x > 7 || y > 15 || b[8 * y + x])
    return false;
  return o & 1 ? y == 0 || !b[8 * y + x - 8] : x < 7 && !b[8 * y + x + 1];
}

struct Search {
  int id, goal, target, par, pills[7];
  Board junk[7]{};
  Pose path[7];

  void visit(const Board &b, int turn) {
    if (turn == par || !legal(b, 3, 0, 0))
      return;
    if (goal == 9 && par == 7) {
      // Necessary condition only. A half may fall within its column, germs stay
      // fixed. Relax obstacles, allow all future halves anywhere.
      if (turn >= 3) {
        int f[4] = {}, supply[4][8] = {}, above[4] = {};
        for (int k = turn; k < par; ++k) {
          ++f[pills[k] / 3 + 1];
          ++f[pills[k] % 3 + 1];
        }
        for (int j = 0; j < 128; ++j)
          if (b[j] && !(b[j] & 4))
            ++supply[b[j] & 3][j % 8];
        for (int y = 0; y < 16; ++y) {
          int mask[4] = {};
          for (int x = 0; x < 8; ++x) {
            int v = b[8 * y + x];
            if (v & 4)
              mask[v & 3] |= 1 << x;
            else if (v)
              above[v & 3] |= 1 << x;
          }
          for (int c = 1; c <= 3; ++c)
            for (int m = mask[c]; m; m &= m - 1) {
              int x = __builtin_ctz(m);
              int n = f[c] + supply[c][x];
              for (int r = std::max(0, y - 3); r <= std::min(15, y + 3); ++r)
                n += (b[8 * r + x] == (4 | c));
              if (n >= 4)
                continue;
              bool ok = false;
              for (int k = std::max(0, x - 3); k <= std::min(4, x); ++k)
                if (__builtin_popcount((15 << k) & ~(mask[c] | above[c])) <=
                    f[c])
                  ok = true;
              if (!ok)
                return;
            }
        }
      }
    }
    Pose queue[512];
    bool seen[16][8][4]{};
    int size = 0;
    auto add = [&](int x, int y, int o) {
      if (!legal(b, x, y, o))
        return false;
      if (!seen[y][x][o]) {
        seen[y][x][o] = true;
        queue[size++] = {x, y, o};
      }
      return true;
    };
    add(3, 0, 0);
    for (int k = 0; k < size; ++k) {
      auto [x, y, o] = queue[k];
      add(x - 1, y, o);
      add(x + 1, y, o);
      for (int t : {(o + 1) % 4, (o + 3) % 4})
        if (!add(x, y, t) && !(t & 1))
          add(x - 1, y, t);
      if (add(x, y + 1, o))
        continue;
      int a = pills[turn] / 3 + 1, c = pills[turn] % 3 + 1;
      if (o >= 2)
        std::swap(a, c);
      int i = y * 8 + x, j = i + (o & 1 ? -8 : 1);
      Board next = b;
      next[i] = a | (j < 0 ? 0 : o & 1 ? 16 : 64);
      if (j >= 0)
        next[j] = c | (o & 1 ? 32 : 48);
      Stats s;
      if (match(next, i) || (j >= 0 && match(next, j)))
        s = settle(next);
      if (turn + 1 == par && !s.lines && !junk[turn][8])
        continue;
      // Each such lesson needs a hit on every drop. The Python
      // audit verifies target == par before enabling this pruning.
      if ((goal == 5 && s.lines < 2) || (goal == 7 && s.waves < 2) ||
          (goal == 8 && !s.lines))
        continue;
      auto cleared = [&] {
        return std::none_of(next.begin(), next.end(),
                            [](int v) { return v & 4; });
      };
      if (goal == 10 && s.lines && !cleared())
        continue;
      if (junk[turn][8] && !cleared()) {
        for (int q = 0; q < 8; ++q)
          if (!next[q])
            next[q] = junk[turn][q];
        while (gravity(next)) {
        }
        settle(next);
      }
      path[turn] = {x, y, o};
      if (!cleared()) {
        visit(next, turn + 1);
        continue;
      }
      // Pass every germ-free candidate to the independent Python
      // verifier, including misses of the secondary objective.
      std::cout << id;
      for (int n = 0; n <= turn; ++n)
        std::cout << ' ' << ((path[n].y * 8 + path[n].x) * 4 + path[n].o);
      std::cout << '\n';
    }
  }
};

int main() {
  std::ios::sync_with_stdio(false);
  Search s{};
  while (std::cin >> s.id >> s.goal >> s.target >> s.par) {
    Board b{};
    for (auto &cell : b) {
      int v;
      std::cin >> v;
      cell = v;
    }
    for (int i = 0; i < s.par; ++i) {
      int n;
      std::cin >> s.pills[i] >> n;
      s.junk[i] = {};
      s.junk[i][8] = n;
      while (n--) {
        int x, c;
        std::cin >> x >> c;
        s.junk[i][x] = c;
      }
    }
    if (!std::cin)
      return 1;
    s.visit(b, 0);
    std::cout << s.id << " -1\n" << std::flush;
  }
}
