#!/bin/bash
cd /home/struktured/projects/grok-pushes/med-school-cpuhuman-wt
PY=/home/struktured/projects/med-school/.venv/bin/python
LOG=${LOG:-/home/struktured/tmp/cpuhuman/native.log}; : > $LOG
run() { n="$1"; shift; echo "======= $n =======" >> $LOG; if timeout 2400 $PY "$@" >> $LOG 2>&1; then echo "OK  $n" >> $LOG; else echo "FAIL $n" >> $LOG; fi; }
for t in attract_demo democheck sdt_ai capsule_bounds tuck_window pause_visible vs_portrait_play vs_portrait spawn_input menu_cursor menu_sfx pause_music title_parade trophies tempo_garbage smoke builtin_cpu single_copro menu_mode_keep lock_visible; do run $t.py test/$t.py; done
run cpu_input_timing.py test/cpu_input_timing.py 2500 2 3,50 1,2 6
run personality_h2h test/personality.py h2h 2 11 4
run tuck_ai_h2h test/tuck_ai.py h2h 2 4
run padcheck.py test/padcheck.py build/medschool.nes build/medschool.labels
run compare.py test/compare.py 1000 12
run vs.py test/vs.py 24 12 3,2,1 3
echo SUITEDONE >> $LOG
