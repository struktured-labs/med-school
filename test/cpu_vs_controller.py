"""VS CPU regression, driven only by controller presses (fceux joypad, no RAM pokes).

Cold boot -> title -> VS CPU -> P2 avatar / difficulty / level chosen with the D-pad ->
START, then ~2 minutes of play. P1 is a scripted player that picks straight drops on its
own board and presses the pad itself, so it survives long enough to pressure the CPU.
Checks that the built-in CPU (no copro) keeps clearing viruses, does not top out, lands
where it planned, and that Pill on HARD still soft-drops.

usage: python test/cpu_vs_controller.py [rom] [labels]
"""
import os, re, subprocess, sys, tempfile

ROM = sys.argv[1] if len(sys.argv) > 1 else "build/medschool.nes"
LAB = sys.argv[2] if len(sys.argv) > 2 else "build/medschool.labels"
HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES = 7200

def labels():
    syms = {}
    for line in open(LAB):
        p = line.split()
        if len(p) == 3 and p[2].startswith("."):
            syms.setdefault(p[2][1:], []).append(int(p[1], 16))
    return syms

S = labels()
def one(n):
    return S[n][0]
def p2(n):
    # scoped player fields exist twice; the higher address is P2
    return max(S[n])
def p1(n):
    return min(S[n])

subs = {
    "MODE": one("mode"), "MS": one("mstate"), "WIN": one("round_winner"), "COPRO": one("copro_ok"),
    "P2STATE": p2("state"), "P2BTN": p2("btn"), "P2PX": p2("px"), "P2PO": p2("po"), "P2PIDX": p2("pidx"),
    "P2CA": p2("cur_a"), "P2CB": p2("cur_b"), "P2V": p2("vcount"), "P2CPU": p2("cpu"),
    "P2HAVE": p2("ai_have"), "P2O": p2("ai_o"), "P2FIN": p2("ai_fin"), "P2AV": p2("avatar"), "P2SOFT": p2("k_soft"),
    "P1STATE": p1("state"), "P1PX": p1("px"), "P1PO": p1("po"), "P1PIDX": p1("pidx"),
    "P1CA": p1("cur_a"), "P1CB": p1("cur_b"), "P1V": p1("vcount"),
}

# name, avatar, difficulty, minimum viruses cleared, require soft-drop
CASES = [
    ("defM", 1, 1, 14, False),
    ("defH", 1, 2, 20, False),
    ("pillH", 2, 2, 18, True),
    ("petriH", 4, 2, 18, False),
    ("gradH", 0, 2, 20, False),
    ("bandH", 3, 2, 14, False),
]

tmpl = open(os.path.join(HERE, "cpu_vs_controller.lua.tmpl")).read()
work = tempfile.mkdtemp(prefix="ms_cpuvs_")
# Retain the scripts and match logs, but release six emulator profiles
# and their desktop caches once all child processes have exited.
profiles = tempfile.TemporaryDirectory(dir=work, prefix="profiles_")
procs = []
for name, ch, diff, _, _ in CASES:
    lua = tmpl
    for k, v in subs.items():
        lua = lua.replace("__%s__" % k, str(v))
    lua = (lua.replace("__CHAR__", str(ch)).replace("__DIFF__", str(diff)).replace("__LEVEL__", "11")
              .replace("__TAG__", name).replace("__FRAMES__", str(FRAMES)).replace("__OUT__", work + "/"))
    path = os.path.join(work, name + ".lua")
    open(path, "w").write(lua)
    home = os.path.join(profiles.name, name)
    os.makedirs(home)
    env = dict(os.environ, HOME=home, XDG_CACHE_HOME=os.path.join(home, ".cache"), QT_QPA_PLATFORM="xcb")
    env.pop("WAYLAND_DISPLAY", None)
    cmd = ["timeout", "600", "xvfb-run", "-a", "-s", "-screen 0 640x480x24",
           "fceux", "--loadlua", path, ROM]
    procs.append((name, subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
for _, p in procs:
    p.wait()
profiles.cleanup()

fails = 0
for (name, ch, diff, minc, need_soft), _ in zip(CASES, procs):
    logp = os.path.join(work, name + ".log")
    if not os.path.exists(logp):
        print("FAIL %s: no log (fceux did not run)" % name); fails += 1; continue
    log = open(logp).read()
    start = re.search(r"start copro_ok=(\d+) .*P2cpu=(\d+) avatar=(\d+) cfg_diff=(\d+),(\d+).*k_soft=(\d+)", log)
    end = re.search(r"END f=(\d+) spawns=(\d+) P2cleared_total=(\d+) down_frames=(\d+)", log)
    losses = len(re.findall(r"round \d+ over .* winner=0", log))
    wins = len(re.findall(r"round \d+ over .* winner=1", log))
    # planned column (ai_fin) vs landed column, planned orientation vs landed orientation
    fin = po = None; n = mm = 0
    for line in log.splitlines():
        m = re.search(r"plan .* o=(\d+) .* fin=(\d+)", line)
        if m:
            po, fin = int(m.group(1)), int(m.group(2)); continue
        m = re.search(r"lock .* landed col=(\d+) o=(\d+)", line)
        if m and fin is not None:
            n += 1
            if int(m.group(1)) != fin or int(m.group(2)) != po:
                mm += 1
            fin = None
    probs = []
    if not start or not end:
        probs.append("did not reach/finish play")
    else:
        if start.group(1) != "0": probs.append("copro_ok=%s (built-in CPU not selected)" % start.group(1))
        if start.group(2) != "1": probs.append("P2 is not the CPU")
        if int(start.group(3)) != ch: probs.append("avatar %s != %d" % (start.group(3), ch))
        if int(start.group(5)) != diff: probs.append("difficulty %s != %d" % (start.group(5), diff))
        cleared = int(end.group(3)); down = int(end.group(4)); spawns = int(end.group(2))
        if cleared < minc: probs.append("cleared %d < %d" % (cleared, minc))
        if losses: probs.append("CPU topped out %d time(s)" % losses)
        if mm: probs.append("%d/%d locks differ from plan" % (mm, n))
        if need_soft and (int(start.group(6)) == 0 or down == 0):
            probs.append("Pill HARD not soft-dropping (k_soft=%s down=%d)" % (start.group(6), down))
        if spawns < 40: probs.append("only %d CPU capsules" % spawns)
    status = "FAIL" if probs else "PASS"
    fails += bool(probs)
    print("%s %s: %s | rounds won by CPU=%d lost=%d%s" % (status, name, end.group(0) if end else "-", wins, losses,
          (" | " + "; ".join(probs)) if probs else ""))
print("logs in", work)
sys.exit(1 if fails else 0)
