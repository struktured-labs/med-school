#!/usr/bin/env python3
"""Run the cartridge release checks against a variants build."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "build" / "checks"

# Start the longest checks first. Keep all checks independent, including
# after a failure, so one bad menu assertion can't hide a gameplay failure.
CHECKS = """
puzzle_mode chart_poses still builtin_cpu cpu_vs_controller music_banks mirror tuck_cues cpu_random
study_board endurance pulse on_call chief_rounds drop_review
fellowship overtime zero_waste pause_commentary puzzle_draws
training_mode menu_music menu_fast_scroll preset_status coach_compare
attract_demo link_lab lv20_cutscene finals skill_paths personal_best variant_saves
tail_history height_history three_history flip_history compact_history height_bookmarks angles_history order_history flank_history extended_sram mmc1_sram menu_cursor menu_sfx pause_music democheck smoke
leaderboards solo_run puzzle_lines spawn_input ramrand lock_visible trophy_lag menu_mode_keep
""".split()


def run(name):
    log = LOGS / (name + ".log")
    env = os.environ.copy()
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("DISPLAY", None)
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["SMOKE_DIR"] = str(LOGS)
    env.pop("PYTHONOPTIMIZE", None)
    start = time.monotonic()
    with log.open("w") as out:
        result = subprocess.run([sys.executable, "-u", f"test/{name}.py"],
                                cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT)
    print(name, "pass" if result.returncode == 0 else "FAIL",
          f"{time.monotonic()-start:.1f}s", flush=True)
    if result.returncode:
        print(f"See {log}", flush=True)
    return result.returncode


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    for variant in ("", "_pastel", "_silent", "_copro"):
        if not (ROOT / "build" / f"medschool{variant}.nes").is_file():
            raise SystemExit("Run make variants before the release checks.")
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {pool.submit(run, name): name for name in CHECKS}
        failed = [jobs[job] for job in as_completed(jobs) if job.result()]
    if failed:
        raise SystemExit("Failed checks include " + ", ".join(sorted(failed)))
    print(f"All {len(CHECKS)} checks passed")


if __name__ == "__main__":
    main()
