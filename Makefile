COPRO ?= 0
AUDIO ?= 1
PASTEL ?= 0
NAME ?= medschool
all: build/$(NAME).nes
build/lesson_data.inc: tools/gen_lessons.py tools/gen_puzzles.py src/lessons.txt src/lesson_labels.txt src/chart_labels.txt src/case_labels.txt src/lesson_paths.txt
	python3 tools/gen_lessons.py
ASSETS := build/chr.bin build/nt_title.bin build/nt_menu.bin build/nt_vs.bin build/nt_game.bin
$(ASSETS) &: tools/mkassets.py tools/pause_chr.py src/robot_frames.txt test/puzzle_solutions.json
	python3 tools/mkassets.py build
build/audio.o: music/engine/med_school_audio.s music/engine/famistudio_ca65.s music/export/med_school_sfx.s music/export/med_school_music.s music/engine/famistudio_cfg.inc music/engine/NoteTables/famistudio_note_table_lsb.bin music/engine/NoteTables/famistudio_note_table_msb.bin
	mkdir -p build && cd music/engine && ca65 -g med_school_audio.s -o ../../build/audio.o
build/$(NAME).nes: src/main.s src/menu_ui.inc src/player.inc src/lv20.inc src/commentary.inc src/throw_tab.inc src/audio.inc src/mmc1.inc src/sram.inc src/sram_journal.inc src/file_pool.inc src/exp_state.inc src/exp_trampolines.inc src/ui_shell.inc src/static_text.inc src/training.inc src/review.inc src/lesson_boards.inc build/lesson_data.inc src/tutor.inc src/scoring.inc src/puzzle.inc src/packed_history.inc src/puzzle_data.inc src/field_data.inc src/menu_repeat.inc src/mmc1.cfg $(ASSETS) $(if $(filter 1,$(AUDIO)),build/audio.o)
	ca65 -g -I src -I . -D PASTEL=$(PASTEL) -D AUDIO=$(AUDIO) src/main.s -o build/$(NAME).o
	ld65 -C src/mmc1.cfg build/$(NAME).o $(if $(filter 1,$(AUDIO)),build/audio.o) -o $@ -Ln build/$(NAME).labels -m build/$(NAME).map
	md5sum $@
variants:
	$(MAKE) NAME=medschool
	$(MAKE) NAME=medschool_pastel PASTEL=1
	$(MAKE) NAME=medschool_silent AUDIO=0
	$(MAKE) copro
	python3 tools/cart_space.py
# same PRG/CHR, iNES mapper 100 (MMC1 + copro window)
copro: build/medschool.nes
	python3 -c "b=bytearray(open('build/medschool.nes','rb').read()); b[6]=0x43; b[7]=0x68; b[10]=0x70; open('build/medschool_copro.nes','wb').write(b)"
	md5sum build/medschool_copro.nes
clean:
	rm -rf build
.PHONY: all variants clean copro
