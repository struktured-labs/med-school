// Find a fastest pad trace to a particular lock, including the lock tick.
// Input rows: STILL, speed, first active frame parity, x y o, occupancy.
#include <algorithm>
#include <array>
#include <iostream>
#include <queue>
#include <string>
#include <unordered_set>

struct Node {
    int x, y, o, gravity, das, prev, estimate;
    std::string path;
    int moves = 0;
    bool operator<(const Node& other) const {
        if (estimate != other.estimate) return estimate > other.estimate;
        // Break frame ties in favor of fewer successful shifts and turns.
        if (moves != other.moves) return moves > other.moves;
        return path.size() < other.path.size();
    }
};

int main(int argc, char** argv) {
    const bool reportMoves = argc == 2 && std::string(argv[1]) == "--moves";
    bool still;
    int speed, parity, tx, ty, to;
    std::string b;
    while (std::cin >> still >> speed >> parity >> tx >> ty >> to >> b) {
        auto legal = [&](int x, int y, int o) {
            int i = y*8+x;
            if (x<0 || x>7 || y>15 || b[i]!='0') return false;
            return o&1 ? y==0 || b[i-8]=='0' : x<7 && b[i+1]=='0';
        };
        const int threshold[] = {39,19,12};
        std::priority_queue<Node> open;
        std::unordered_set<unsigned> seen;
        open.push({3,0,0,0,0,0,0,""});
        std::string answer;
        int moves = 0;
        while (!open.empty()) {
            Node p = open.top();
            open.pop();
            int odd = (p.path.size()+parity)&1;
            unsigned key = (((((p.y*8+p.x)*4+p.o)*40+p.gravity)*16+p.das)*256+p.prev)*2+odd;
            if (!seen.insert(key).second) continue;
            // Gravity or SELECT locks before this tick's shift or turn.
            moves = p.moves;
            // In STILL a fresh SELECT commits the lowest legal row.
            if (still && p.x==tx && p.o==to) {
                int y=p.y;
                while (legal(tx,y+1,to)) ++y;
                if (y==ty) { answer=p.path+char(32); break; }
            }
            // Holding a rotation is dominated by releasing it. DOWN with
            // a side direction is just that direction in falling play.
            for (int d : {4,0,1,2}) for (int turn : {0,64,128}) {
                int pad=d|turn;
                if ((turn & p.prev) || (still && ((d&p.prev) || (d==4 && turn)))) continue;
                Node q=p;
                q.prev=pad;
                if (still ? d==4 : (d==4 && odd) || ++q.gravity>threshold[speed]) {
                    if (!legal(p.x,p.y+1,p.o)) {
                        if (p.x==tx && p.y==ty && p.o==to) answer=p.path+char(pad);
                        continue;
                    }
                    ++q.y;
                    if (q.y>ty) continue;
                    q.gravity=0;
                }
                if (d==1 || d==2) {
                    bool held = d&p.prev;
                    if (!held) q.das=0;
                    if (!held || ++q.das==16) {
                        int x=p.x+(d==1?1:-1);
                        if (legal(x,q.y,p.o)) {
                            ++q.moves;
                            q.x=x;
                            if (held) q.das=10;
                        } else if (held) q.das=15;
                    }
                } else q.das=0;
                if (turn) {
                    int o=(p.o+(turn==64?1:3))&3;
                    if (legal(q.x,q.y,o)) q.o=o;
                    else if (!(o&1) && legal(q.x-1,q.y,o)) { --q.x; q.o=o; }
                }
                q.moves += q.o != p.o;
                q.path.push_back(char(pad));
                // A natural drop can be immediately followed by DOWN.
                // After those two, drops cost at least two ticks each.
                int left=ty-q.y;
                q.estimate=q.path.size()+(still?1:std::max(1,2*left));
                open.push(std::move(q));
            }
            if (!answer.empty()) break;
        }
        if (reportMoves) std::cout << moves << ' ';
        for (unsigned char button : answer) std::cout << int(button) << ' ';
        std::cout << std::endl;
    }
}
