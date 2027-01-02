# Med School (NES)

A clean-room falling-capsule puzzle for real NES hardware (MMC1, 256 KB PRG, 8 KB battery SRAM). See CLEANROOM.md for provenance.

    make            # build/medschool.nes (music on)
    make variants   # build stock, pastel, silent and copro. Check headers and report free PRG bytes by bank.
    .venv/bin/python tools/check_release.py    # headless checks, logs and smoke images in build/checks
    .venv/bin/python test/variant_saves.py     # shared save and copro payload
    .venv/bin/python test/compare.py 1000 12   # ROM vs reference, frame by frame
    test/shots.sh 1 1                          # fceux under a private Xvfb -> shots/

Controls: D-pad moves, DOWN soft-drops, A rotates -1, B rotates +1, START starts or continues. In setup and on Training and Puzzle cards, simultaneous opposite directions cancel on that axis. On the Training and Puzzle lists, B returns to setup without applying a simultaneous edit from either pad. On result cards and drop reviews, B takes priority over SELECT, then A or START, then directions, across both pads. Pressing A and B together on a seed digit leaves the digit and seed mode unchanged. Soft reset to the title: hold SELECT+START+A+B together on either pad for about half a second.
The hold must come from one controller. If you cancel, release the four
buttons before pressing another action. The other controller stays live.
In solo and VS CPU, either pad controls the same capsule. A fresh tap
works even if the other pad holds that button. Pressing it on both pads
at once counts as one tap. In 2P each pad controls its own bottle.
Menu: UP/DOWN picks the row, LEFT/RIGHT sets level 0-20 and speed LOW/MED/HI. After graduation, solo play continues through Level 99. Returning to setup leaves the starting level at 20.
Harness hooks: write `$0300` level, `$0301` speed, `$0302/$0303` seed and `$0304=$A5` (seed lock) before START.

To leave a solo or versus game, press START and then B on the pause
chart. P1 or P2 shows which controller pressed B. Press A on that
controller to return to setup without recording
the unfinished stage. B cancels. START resumes play. SELECT cancels the
prompt and shows the frozen board. On that board you can release
and re-press a direction or rotation button and hold it through START
to prepare a move for the first playable frame. Keeping a rotation
button held continuously through pause does not turn the pair again.

## Residency and Case Files

In Puzzle, START freezes the visible board. PLAN above the bottle shows
the remaining pairs in their starting orientation, including the one
in hand. Read left to right, top row first. The strip disappears on
resume. This works in NORMAL and STILL, including Random and Daily
after the draw. Press START to resume,
B to leave for the list (ending a Daily Dose run), or SELECT to retry.
Each pause costs two points up to a total of 40. A fresh solve starts
at 100 and a retry starts at 90. S, A, B and C require 95, 85, 75
and 65 points respectively. Other solves earn D. The result and drop
review show the deductions. Retrying resets them. Your best grade stays saved.

In NORMAL, each extra move costs one point, up to 20 per attempt.
A move is a successful turn or one column of horizontal travel,
including a repeat while holding a direction. Gravity, DOWN and blocked
moves are free. The game compares each lock with the shortest legal
route on that bottle, including wall kicks, tucks and slides. Three A
turns instead of one B cost two points. Flipping a pair of the same
color has no effect on its destination. The receipt shows up to 99
extra moves. STILL keeps movement free so that you can explore a route
at your own pace with touch controls. The same pause and retry rules
apply in both settings. A valid clear always earns a grade.

Gold S+ is an S completed at 90% of perfect controller speed or faster.
The cutoff is specific to the case and fall setting. For example, STILL
case 1 takes 111 frames with perfect inputs. A finish in 123 frames
qualifies and 124 earns S. The comparison uses exact frame counts
(`9 * player <= 10 * robot`). Any winning route counts. Slower solves
keep the saved S+. Records shows its count beside the fall setting.

CASE FILES shows your personal best (PB) beside the grades once
you solve a case. NORMAL and STILL keep separate times. The result
shows the current time and best, or NEW BEST TIME for a first or faster
finish. Records counts timed cases for the selected fall setting.
Older saves retain all progress and start with blank times.

The clock counts active gameplay frames from the first throw through
the final clear, including cascades and time spent thinking in STILL.
Briefings, pauses and results do not count. Retry restarts the clock.
There is no time limit. Records compare frames at 60 per second and
display seconds to the nearest hundredth, capped at 999.98 seconds.

In Training, press START to pause. On the chart, press B to leave the
attempt and end the current path. Earned grades, stars and the
saved streak stay intact. SELECT switches between the chart and the
paused board. Press START again to resume. If you press SELECT as
the chart opens, hold it until the chart appears to switch straight
to the frozen board. To exit, tap B once the chart is visible.
The chart shows drops used against par. While a capsule is in play,
PLAN below the meters shows that pair in its starting orientation and
every pair left through par. The row stays blank while a drop resolves.
Pause a Training drill to reread the three coach tips below the virus
meters. Progress appears beside the lesson title when there is an extra
goal. The goal itself sits below the advice, so you can check the rule
while the clock is stopped. Mirror adjusts the directions, columns and turns for the side
in play. In Pulse Lab the counter shows how many lines remain. While a
drop resolves, the chart waits to suggest another placement. When the last germ disappears, the goal
stays pending until the board settles. Resume to see the verdict.
In Hold Fire, the chart flags a color and column that would clear too
soon when it spots one. It tells you when to finish. In standard solo play the chart counts drops for the
level through 999, then shows OVER 999.
The chart favors openings that match either color and that the current
pair can reach by sliding, turning and dropping. PLAN FOR LATER marks
a setup above the pair, behind a wall or missing a color. The chart
checks which end can reach the opening, even in a shaft too narrow
to turn. TUCK marks a stack of three you can finish by sliding a
matching half under a roof. The chart favors open clears when both
are possible. You still need to move before the pair locks.
When both halves have the
same color, the chart can also suggest stacking them on two matching
pieces or laying them across two columns to finish a row.
For a flat pair, DOUBLE gives both columns and the color to put on
the left. One half can hang over a gap if the other has support. Look for two stacks of three, a gap
between two runs of three, or a row beside a stack. When an upright pair finishes two rows
together, DOUBLE names the
color to put on the bottom. CHAIN uses the same cue when the top half
drops onto three matching pieces after the lower row clears.
The chart can also spot a chain when a horizontal clear cuts the bottom
off an upright pair and its top drops into a matching line. It also
checks intact uprights and loose halves falling together. When a horizontal
pair rests on the cleared row, both ends must be free to drop. The chart
checks where the first end will hit support.

Training has 85 lessons and 255 stars. The picker shows the selected
lesson’s best time above the list once you have one. Press RIGHT and
SELECT together to switch between regular and Mirror lists at the same
lesson. Grades, stars, best times and both searches follow the list you
choose. A or START opens that side’s tips. B from the tips, results or
pause chart returns to that list. Returning to setup resets the list to
regular.
Tap UP or DOWN for one lesson,
hold to scroll, or press SELECT for the next list. Press UP and SELECT
together for the previous list. Both directions wrap across the ten
lists. Release between taps to keep paging while the list redraws.
During a page change, A or START opens the lesson selected at that
moment. A direction pressed at the same time still moves the cursor
before confirmation. B cancels a pending confirmation.
Each heading shows the stars earned on that list and how many
are available. RIGHT finds the next lesson
with no grade. LEFT finds a completed lesson below S. Both wrap and
show a message above the controls if no other lesson qualifies.
Press A or START to open the selected coach card. You can tap either
button on the very next frame after moving the cursor or changing
lists. B also works while the new list is drawing.
Check par and speed above the first list or below the shorter lists.
On the goal line, 2+ LINES EACH DROP allows two lines to clear together.
For 2+ WAVES EACH DROP a second match must fall into place after the
first clear on every turn. GERMS + 3-WAVE CHAIN asks for at least
three waves on one turn and a clear of every germ by the end.
Cleared lessons also show your best grade and stars on the card. Press RIGHT
to study the board without starting the clock. Study and drop review keep
the lesson name at the top, with MIRROR on the reflected side. The
grade and stars beside the goal are your saved best for that side.
The numbers beside the
bottle mark every fourth row from the top. Check the
speed and par. FIRST and NEXT each show the capsule at spawn and how
its colors line up after one tap of A or B. One-drop drills show only
FIRST. For longer drills PLAN shows every
capsule through par, from left to right. In junk drills the numbered rows show
which columns receive each color after that drop. LEFT returns to the tips.
A or START plays from either page. B returns to the lesson list from
either side of the study board. During a drill, SELECT retries it.

Press UP on a coach card to open Mirror practice. The bottle and incoming
junk switch sides. Your capsule colors stay in the same order, so check
which half should land on the left before you rotate. In Wall Kick,
tap B to stand upright. At the floor, press A at the right wall or B
at the mirrored left wall.
UP on the study screen switches sides again. LEFT shows tips for the
displayed side, including the turns and columns for Mirror. RIGHT returns
to that board. A or START plays the side on display. When that side has
a saved best, press DOWN to race the time shown. SELECT retries that
side during play. The panel above the drill number reads MIRROR in
practice and M RACE when racing your mirrored best. New lessons open on the selected list’s side.
Skill paths always start on the regular side. The PATH row always previews regular grades.
On Mirror cards it reads BASE. SEL:BASE PATH starts the regular path
at its first lesson. The PLAY reminders apply during a drill.

Mirror has its own grades, best times and 255 stars. Press SELECT in
Records to switch between regular and mirrored progress.
You can tap SELECT again on the first visible frame to switch back.
Earlier saves keep their regular records and start with an empty Mirror page.

The PATH row on each coach card lists five lesson numbers and your
best grade for each. The arrow marks the open lesson and a dash means
ungraded. Before starting a path, press DOWN to browse its next coach
card. The fifth wraps to the first. A plays just the displayed lesson
and B returns to its list entry. SELECT starts the five-drill path. You
begin at the first drill even if you opened the card for a later one.
The arrow after PATH shows the next lesson. Look for its number and
title on the path card and after a win. Outside a path, the win card
shows the next lesson in list order. A or START after a pass
continues the path. Retry a miss without losing your place. B exits to
the list. Each lesson keeps its own best grade and time. Path position
lasts until you leave Training or return to the list. During a path
or Daily Dose, the counter beside the drill or case number shows your
current step from 1/5 to 5/5.

<details>
<summary>All 17 practice paths</summary>

| Practice path | Lessons in order |
| --- | --- |
| Foundations | 1 → 3 → 4 → 5 → 6 |
| Tucks | 2 → 13 → 20 → 21 → 53 |
| Cascades | 7 → 8 → 16 → 24 → 55 |
| Neck rescue | 9 → 15 → 23 → 30 → 52 |
| Read ahead | 10 → 43 → 44 → 45 → 54 |
| Buried targets | 11 → 41 → 42 → 46 → 48 |
| Incoming junk | 12 → 28 → 29 → 37 → 38 |
| Drop timing | 14 → 19 → 35 → 65 → 66 |
| Empty bottle | 17 → 73 → 74 → 36 → 50 |
| Crosses and attacks | 18 → 26 → 33 → 34 → 75 |
| Relay | 22 → 27 → 31 → 32 → 51 |
| Rhythm | 25 → 49 → 57 → 58 → 59 |
| Under the roof | 47 → 76 → 77 → 78 → 79 |
| Long pulses | 60 → 61 → 62 → 63 → 64 |
| Deadlines | 67 → 68 → 69 → 70 → 71 |
| Mixed final | 39 → 40 → 56 → 72 → 80 |
| Hold Fire | 81 → 82 → 83 → 84 → 85 |

</details>

After a missed drill on either side, press LEFT to reread the three
coach tips. LEFT returns to the score. RIGHT opens the board comparison.
The retry grade and your place in a skill path stay the same. On a Mirror retry the
tips stay on the reflected side, even when the original lesson and its
mirror use different rotations.

For ordinary germ clears in Training and Puzzle, the scorecard shows
the lines and waves from the last drop. Two lines at once count as one
wave. Press UP to see how that drop landed.

After a drill, press RIGHT to compare the opening bottle with your final
board. DOWN steps from the first drop forward. UP steps back from the
last drop. LOCKED shows the capsule before any clears. White brackets outline the
placed halves. Compare shows the same marks around the coach’s move. The arrow marks
the row of its left or bottom half. AFTER shows the board once the
matches and gravity finish, before any following junk arrives. The middle
column lists the drop, waves, lines and landing coordinates. When a drill
or case scores each drop separately, HIT or MISS tells you whether your
placement counted toward the goal. The coach shows one possible route.
Following a different route has no effect on the grade. NEXT shows
the preview you had when you placed that capsule. LEFT returns
to the score, SELECT retries and B returns to the list.

In lessons 2–4, turn before tucking, read the reversed NEXT colors,
and fit both halves into the gap. Lesson 5 uses an upright pair to finish
a row and a column at their crossing. Lesson 6 asks you to pass up a blue
clear and park the junk flat to support both red halves on the next
drop. In lesson 7, take both towers together. The red tower releases
a yellow half for the second wave. In lesson 8, both plans can clear
all five germs in four lines. Hold off until the red trigger drops yellow
into place and the blue pair falls into the crossing for wave three.
Lesson 9 teaches how to clear two uneven stacks in a single
drop. These eight drills keep their original
numbers, stars and grades. Set a new time on each revised board before
racing it. The older times stay in the save.

Lessons 10–16 cover NEXT, buried germs, clearing mixed junk, sliding under
overhangs at two speeds, rescuing a blocked neck and staging a three-wave finish.
Read the Next offers two doubles. Only one leaves neighboring towers
for the next pair. For an extra challenge, drop through the opening
and slide twice to clear from below.
In Buried Red, either yellow stack can clear. Look for the one covering
the intersection of two red lines.
Volley Cleanup asks you to break two links at once. Catch both loose
blue halves in the same row and fill the gap between them.
In Under the Lip, put red on the side facing the gap. Land on the blue
stack two rows above the floor and slide under the roof.
In Fast Return, turn upright before you drop so both rows clear together.
Critical Neck asks you to shave two towers together before heading to the wall.
In both modes, NECK 2X4 marks a rescue goal. BLOCKED counts occupied cells
in the top four rows of the center two columns. Clear those cells and all germs.
On a miss, BLOCK AT points to the highest obstruction. Count columns from
the left and rows from the top, starting at 1.
Night Shift has yellow stacks at both walls. Free the hanging blue
without covering it so the last wave can reach the blue germ.
Lessons 10–16 retain earlier grades and start fresh race clocks.

Every successful drill records your fastest time. When you beat a previous
best, the result shows your old time and how much you saved. The game
subtracts active frames before rounding to hundredths. On a coach card with
a saved best, press LEFT to race it. Finish the original goal in fewer
active frames. In regular and Mirror races, TIME replaces the score
with your elapsed time. BEST shows the time to beat. A tie misses the
target. Pausing stops the clock.
Timed drills show how far under or over the deadline you finished. Finishing
exactly on time counts. In a race, once you meet the lesson goal, the result
compares your time with your previous best to the nearest hundredth. A or
START on the coach card still plays the ordinary drill.

An S earns three stars. A successful retry earns two and preserves a higher best.
A slower clear can still improve your grade. Replaying a lesson without
improving the time, grade, stars or capsule count leaves both save slots intact.

Lesson 17 opens with a cascade. Watch where the two loose halves land
and leave room to join them to the last germ.
Fellowship (17–24) adds an empty-bottle challenge, consecutive attacks, timed
clears, wall kicks, twin tucks and a four-wave final. Twin Tucks needs two
different heights. Slide the upright pair left at the floor, then
slide the flat pair right one row higher. Double Send counts separate
locks that each clear at least two lines. You can make both attacks with
simultaneous clears or let a hanging half fall for a second wave each time.
In Beat the Clock both ends of the row clear both red germs. Cut the
second row at the same time to drop blue into place for the wall finish.
Chain Relay offers a cascade on either side.
Choose the one that opens the blue stack, then start another cascade.
Two lines cleared at once count as a single wave. Timed drills count active frames at 60 per second,
including the throw and falling debris. Pausing freezes the timer. Result cards
show your count alongside the target for chains, attacks, pulses and
clearing drops. Check GERMS LEFT if you beat the deadline or hit the
target and the drill still failed. GERMS CLEARED on a miss means you
met that part of the goal. Check the clock, remaining cells or drop count.

In Triple Offense, opening the yellow roof lets you reach the blue
stack. Let red fall off blue into the second roof. Three attacks can
still leave a germ behind if you stand either of the first two pairs
upright. In Aftershocks, the first two cascades each release a half
that starts the next one. A cross can score two lines at the wall
and still miss the required second wave.

Chief Rounds (25–32) asks you to clear on every drop, send three attacks,
and start three separate cascades. Drills 28–31 deliver a scripted VS attack
after your first capsule. Open space for the falling colors and let them work.
In Free Finish you have just one drop to set up a win on the incoming attack.
Final Consult requires five waves on a single lock.

On Call (33–40) combines floor slides with intersecting clears, a timed
entry and an empty-bottle challenge. In Cross Cut the exposed towers
send an attack but leave every germ. Slide into the red cross to drop
the last blue into the floor row. In Twin Crosses the far red stack
only scores one line. Stand the mixed pair in the gap to clear the path
for the yellow slide. The last four drills deliver two or
three waves of VS junk on successive turns. Night Watch asks for four
attacks while you keep a route open under the last red column.

Link Lab (41–48) teaches how a connected pair falls. Break one end to
release its partner, then drop a bridge that lands intact. Both drills
offer a second red stack. In Break the Link, free yellow so blue drops
with it. In Bridge Drop, cut the red row under the linked pair. Earlier grades carry over. Both drills
start fresh race clocks. In Build a
Bridge, both runs in the middle row need to clear together so the spare blue half
can drop into the floor and reach the buried germ. Split Landing
starts with red, followed by yellow and blue. Twin Levers now requires two
upright cuts. Match the lower half to each support. The old grade stays
and the new layout has its own clock. In Low Release, flip the capsule before the floor
slide so the yellow bridge falls first and the blue row follows. Last Link combines a bridge, two double clears and a
slide under a suspended column to leave the bottle empty.

In drills that require a clear, an attack, a chain or a specific wave
count on every turn, MISSED DROP marks the first turn that fell short.
Press DOWN on the result card to jump to that drop. UP and DOWN step
through the other placements. LEFT returns to the score. RIGHT on the
result card still opens the full board comparison.

Endurance (49–56) requires five to seven capsules. In Five Beats the
first two clears leave blue and red on the short stacks. Keep them
there for the final double while clearing the right side. In Mixed Ward,
free the hanging yellow half to build the next double. A flat finish
clears the last germ but strands the red row. Alternate flat and
upright clears. In Narrow Escape a tempting upright triple opens only
one wall. Keep both crossings intact for a four-line clear on drop four.
In later drills, keep a chain going on seven separate locks or open
both floor pockets under a pair of roofs. Final Shift asks for seven
attacks while three volleys refill the lanes you just cleared. Play
columns 5 and 7 three times. Start the last drop in 5 and slide left
to 4 at the floor. In Mirror, count from the right and slide right.

Pulse Lab (57–64) counts lines across the entire attempt. A setup drop
can score zero and a later gravity cascade can make up the difference.
Two simultaneous lines and two lines in separate waves both count twice.
In Turn the Beat, use the red half to
clear a row and a column while blue clears the other column. Starting
upright can keep the beat but strand the blue germ. In Switch Sides,
either center pair can go first. Ignore the loose triples and stand red
at each wall so its partner falls into the second clear. Finish with two
floor slides in Two Pockets and a seven-drop sequence in Final Pulse.

Overtime (65–72) puts a four- to six-second clock on high-speed drills.
In Quick Turn, placing a color on its tallest stack earns a clear
but leaves the germ. Stand both doubles over the shorter stacks.
In Flip Flop, moving one column in from either wall still clears
two lines. Check which stacks have germs before starting the sprint.
Double Dive starts with an upright slide two rows above the floor.
Keep the red pair flat for the lower opening. In Late Cut, flip the first
pair flat with red on the left. That saves time as you release a
hanging half and slide under the opposite roof. Last Second combines a
vertical clear, a floor slide and a chain. The clock includes the time
it takes for each match to resolve.

Zero Waste (73–80) requires an empty bottle. Plan where both halves end
up before clearing the last germ. In No Scraps, skip the five-wide
blue row. Stand the double at the wall to cut both rows and a column
at once. Split Fall uses towers of different
heights, Low Bridge needs a floor slide to free a hanging pair, and Final
Sweep stacks two crosses above three pairs of columns.

Finals (81–85) teaches Hold Fire. In Level First, raise the short tower
before finishing both towers and the crossing row with one flat pair. Even a line of loose halves ends the
attempt if a germ survives the drop. In Double Bridge, tuck the upright pair under the
link before closing the gap. Both rows must clear together to drop
the red half into the floor match. In Save the Gap, build a red bridge
from opposite ends with blue halves above both buried stacks. Save a
gap for NEXT so both blues fall through the bridge together. In Delayed Fall,
fill the gap with blue above yellow. The final red match releases
yellow, then blue, then another red row. Last Word
combines an upright slide with two rows that have to finish together.

During a drill or case, LEFT includes the current capsule. Empty-bottle
goals show CELLS. The count includes each half as it locks and drops
with each wave, even when you pause during the clear.
In Hold Fire, NO CLEARS changes to CLEAR NOW on the final capsule.
For other goals the bottom row
tracks the best chain wave by wave, counts qualifying drops or attacks,
or shows the remaining time to the nearest tenth rounded up. Reaching zero
capsules can still leave a winning volley in flight. SPAWN BLOCKED means
a cell at the neck stopped the next capsule before you used all your
drops. Press UP on the result to inspect the last actual placement.

The version 1 save keeps the original 16 grades at slot offset $80.
Fellowship records at $1C0–$1DF, Chief Rounds at $1E0–$1FF, On Call at
$200–$21F, Link Lab at $220–$23F, Endurance at $240–$25F and Pulse Lab
at $260–$27F use the same CRC and dual-slot recovery as the rest of the profile.
Overtime grades use $380–$39F and Zero Waste uses $3A0–$3BF.
Finals grades use $3C0–$3D3. Personal bests use two bytes per lesson
at $280–$329 in each slot. Revised drills 2, 3, 4, 9, 6, 13, 14, 15, 5, 7,
81, 83, 67, 34, 84, 46, 82, 21, 33, 43, 49, 50, 11, 17, 18, 22, 26, 19, 27, 10, 12, 16, 8, 41, 42 and 45
use $32A–$371 in that order.
Earlier times remain in the
original slots. Mirror totals, grades and clocks use the same
offsets plus $400. The two sets share the slot checksum.
They count active frames and update with the grade in the same save.
Older profiles start with no time to beat.

Run `python test/mmc1_sram.py` to check both directions of a live case save.
It boots a fresh emulator with only the battery data from each frame of
the write, including when the generation counter rolls over to zero.

Press a direction together with START or A to open the newly selected
Training coach card or play the newly selected puzzle.
On entering Puzzle from setup, the picker opens on the last case played,
including the numbered case behind a Random or Daily Dose draw. UP + SELECT
jumps back to it after browsing. Starting a case saves its number at slot
offset $19. NORMAL marks attempts at $800 plus the zero-based case index.
Old saves open normally. Grades and streaks are independent of this history.

### Puzzle fall setting

On the CASE FILES picker, tap **START** to switch FALL between
NORMAL (the default) and STILL. The arrow and gold text mark the active
choice. Press **A** to play. LEFT + SELECT still works as a shortcut. In STILL the capsule waits for you,
even when resting on a ledge. Take as long as you need between taps.
The panel replaces SPEED with the current SELECT action. DROP changes
to RETRY while paused. The lower right panel reminds you to tap DOWN
again to lock after stepping onto a ledge.

| Tap | Action |
| --- | --- |
| LEFT or RIGHT | Move one column |
| A or B | Rotate in either direction |
| DOWN | Step one row if clear. Tap again when resting to lock in place. |
| SELECT | Drop straight to the first support and lock |
| START | Pause with the board visible |
| START then SELECT | Retry from pause |

Release between taps. A touch controller can send one pressed frame
followed by a neutral frame for each action. Wait for the throw to
finish before the first tap. For a tuck, step down beside the overhang,
slide or turn underneath, then tap DOWN against the support to lock.
Holding DOWN never repeats a step or spends another turn. UP cannot
lift the capsule. With a live pair, SELECT drops straight down even if
you press a direction or START at the same time. To retry, pause first,
then tap SELECT after the PAUSE label appears.
After locking, the same clears, cascades, goals and par apply.

The picker shows grades and totals for the selected setting. Results
and the live panel identify STILL. Records opens on the saved fall setting. Press
LEFT or RIGHT there to compare the two sets of Puzzle totals without
changing how the next case plays. SELECT still flips the Training grades. The last case number is shared. Each setting keeps its own
attempts, grades, solved count, streak and Daily best. In each CRC slot,
$1A stores FALL, $911–$918 hold the STILL counters, $9C0–$ABB hold
grades and $B00–$BFB hold attempt and time markers. Grade 6 stores S+
in either setting. A marker of 0 means unplayed, 1 means tried without
a time, and 2 or more stores the frame high byte plus two. Low bytes
use $4C0–$5BB in NORMAL and $420–$47F then $920–$9BB in STILL. Zero in the setting byte preserves
NORMAL for older profiles. Run `python test/still.py` to play all
252 cases through the controller and check save isolation.

For the original 252, run `python test/robot_times.py` to enumerate all goal-valid routes,
find the fastest inputs and play each winning benchmark on the ROM.
The solver includes the throw, direction repeat, both rotations, gravity,
settling and the lock tick. The columns in `src/robot_frames.txt` are
NORMAL and STILL in case order. After a gameplay change regenerate
with `python test/robot_times.py --write`, rebuild and rerun the check.
The asset builder packs both thresholds into two bytes per case in
unused pattern slots. The game reads them while rendering is off.

**Fault Lines, cases 253–270.** From the first category press RIGHT fourteen
times. Use UP and DOWN to choose a row and LEFT or RIGHT to change the
tier or case. SELECT finds the next unsolved case in this file. UP with
SELECT goes back to your last attempt, even across files. Random and
Daily keep their original pool.

Clear every germ in two, three or four drops. Look for the color a linked
half will land on after its partner disappears. Each board has multiple
winning opening columns. You can use any clear within par.

**Late Bloom, cases 271–288.** Press RIGHT fifteen times from the first
category. Plan the second capsule before locking the first. A quiet
opening can join a buried group to a later cascade. Only the germ count
and drop budget determine a win. The expansion categories share SELECT
search and RIGHT on the win card, including the 270 to 271 boundary.

**Pinch Point, cases 289–306.** Press RIGHT sixteen times from the first
category. Every board needs at least one slide under a shelf. In STILL,
step down to the entry row, steer into the gap and press SELECT. After
a miss, RIGHT shows a possible entry and the taps that finish the move.
Any route that clears the germs within par counts.

**Forked Path, cases 307–324.** Press RIGHT seventeen times from the first
category. Each board lets you win with an immediate clear or a quiet
setup. At least one tempting clear leaves too much to finish in par.
Check the next colors before choosing which group to break.

**Split Shift, cases 325–342.** Press RIGHT eighteen times from the first
category. Look for a second clear before taking the first one. Each
board has an opening that clears a group but leaves too much for the
remaining capsules. Every route that clears all germs within par wins.

**High Wire, cases 343–360.** Press RIGHT nineteen times from the first
category. A tall stack crowds one of the two entry columns. Look for
a way to pull the support out from under it while keeping a route
open for the next capsule. Clearing all germs within par wins.

**Side Door, cases 361–378.** Press RIGHT twenty times from the first
category. Every case can be won by dropping straight down or by
sliding under an overhang. Try a different opening column if the
hinted path looks awkward.

**Double Echo, cases 379–396.** Press RIGHT twenty-one times from the first
category. Look for two cascades on separate drops. Check which halves
will fall when you remove a support. The goal is still to clear all
germs within par, in any order.

**Long Fuse, cases 397–414.** Press RIGHT twenty-two times from the first
category. Try setting up a final cascade of three or more waves. You
can also win by clearing a group on the very first drop. Any route
that clears all germs within par counts.

**Anchor Point, cases 415–432.** Press RIGHT twenty-three times from the first
category. Try parking the first capsule where the last drop can use it.
Every board also has an opening that clears a group immediately. Both
approaches win if you clear every germ within par.

**Cross Talk, cases 433–450.** Press RIGHT twenty-four times from the first
category. Try breaking two lines at once. You can also set off a chain
that breaks one line at a time. The goal is to clear all germs within
par, regardless of how you group the clears.

**Wide Open, cases 451–468.** Press LEFT thirty-eight times from the first
category. Look across the whole bottle before taking the first germ.
Every board has a tempting germ clear that leaves too much to finish
in par. Winning first moves are available at least four columns apart.
A cascade is one way through. Any route that clears all germs in par wins.

**Trade Places, cases 469–486.** Press LEFT thirty-seven times from the first
category. Try the first two placements in either order. The colors on
the second capsule may be reversed, so check the orientation first.
Each board lets you make the same two placements in either order and
finish with the same remaining moves. Other solutions work too. Clear
every germ within par.

**Change Pace, cases 487–504.** Press LEFT thirty-six times from the first
category. Try setting off a cascade, then start in another column and
solve the same board with single waves. Either approach wins if you
clear every germ within par.

**New Angles, cases 505–522.** Press LEFT thirty-five times from the first
category. Each board has a flat opening and an upright opening that
win from different columns. Check which halves will fall after a clear.
An early match can leave a buried germ out of reach. Clear all germs
in two drops on Easy, three on Medium or four on Hard.

**False Leads, cases 523–540.** Press LEFT thirty-four times from the first
category. A tempting opening clears at least two germs but leaves too
much for the remaining capsules. Look at the next colors and work
backward from the buried germs. Each board has winning openings in
different columns. Clear every germ within par.

**Two Finishes, cases 541–558.** Press LEFT thirty-three times from the first
category. Pick a side for your final capsule and plan backward. Each
board has one solution finishing entirely on the left and another
finishing on the right, with different opening columns. Any route
that clears every germ within par wins.

**High and Low, cases 559–576.** Press LEFT thirty-two times from the first
category. Compare a landing high on the pile with a move deep in a gap.
Every case has winning openings in different columns at least four rows
apart. Check the preview for the color that can reach a buried germ.
Clear every germ within par using any route.

**Three Ways, cases 577–594.** Press LEFT thirty-one times from the first
category. Each board has winning openings in at least three different
columns. Look for a way to uncover the buried germs that still leaves
room for the next pair. Any route that clears every germ within par wins.

**Color Flip, cases 595–612.** Press LEFT thirty times from the first
category. Two colors fit in the same gap either way around. Which half
will still be useful after the first clear? Each board has at least two
winning opening columns where reversing the colors leaves too much work
to finish within par. Any route that clears every germ within par wins.

**Long Reach, cases 613–630.** Press LEFT twenty-nine times from the first
category. You can cross four or more columns between drops, or start
somewhere else and keep the next landing close. Look for the germ
under the pile before committing to a side. Clear all germs in two
drops on Easy, three on Medium or four on Hard. Either plan can win.

**Late Turn, cases 631–648.** Press LEFT twenty-eight times from the first
category. Find the buried germs, then look for an opening that leaves
room to finish flat or upright. Both routes work. Clear all germs in
two drops on Easy, three on Medium or four on Hard.

**Triage, cases 649–666.** Press LEFT twenty-seven times from the first
category. Try clearing one group of germs first, then take a different
group on your next attempt. Both openings can work. Watch where the
loose halves will land above the buried germs. Clear all germs in two
drops on Easy, three on Medium or four on Hard.

**Big Finish, cases 667–684.** Press LEFT twenty-six times from the first
category. Will you pick off the buried germs early or set up a bigger
last clear? Try starting in a different column to change how many germs
you leave for the final capsule. Both plans win if you clear all germs
in two drops on Easy, three on Medium or four on Hard.

**Spare Parts, cases 685–702.** Press LEFT twenty-five times from the first
category. Clear all germs in two drops on Easy, three on Medium or
four on Hard. Two opening columns can lead to very different amounts
of debris. You can leave the spare halves in the bottle.

**Last Color, cases 703–720.** Press LEFT twenty-four times from the first
category. Try a different opening column to change which color of
germs remains for the last drop. Every finish counts if you clear all
germs within two drops on Easy, three on Medium or four on Hard.

**Right Angle, cases 721–738.** Press LEFT twenty-three times from the first
category. Look for a germ you could clear in either a row or a column.
The two approaches start in different columns. Clear all germs in par
by any route. Easy gives two drops, Medium three and Hard four.

**Second Wave, cases 739–756.** Press LEFT twenty-two times from the first
category. Look for a buried germ that can clear on contact or in a
cascade. Try a different opening column to let gravity do the work.
Clear all germs by any route in two, three or four drops by difficulty.

**Chain Timing, cases 757–774.** Press LEFT twenty-one times from the first
category. Try switching your opening column to shift the chain to a
different drop. A chain can help, but all that matters is clearing the
germs within two drops on Easy, three on Medium or four on Hard.

**Twin Finish, cases 775–792.** Press LEFT twenty times from the first
category. The coach takes multiple lines at once on the final drop.
Another opening lets you finish one line at a time. Either way, clear
all germs within two drops on Easy, three on Medium or four on Hard.

**Deep Choice, cases 793–810.** Press LEFT nineteen times from the first
category. Find a germ under three layers. You can reach it with your
first drop or start in a different column and leave it for the last.
Clear all germs in two drops on Easy, three on Medium or four on Hard.

**Either Half, cases 811–828.** Press LEFT eighteen times from the first
category. Both colors on your first capsule can start a winning clear.
Look for a different opening column to switch which color clears first.
Clear all germs in two drops on Easy, three on Medium or four on Hard.

**Same Landing, cases 829–846.** Press LEFT seventeen times from the first
category. Start in different columns and you can leave different germs
for the same final placement. Look for a spot that works with either
setup. Any finish that clears all germs counts. You have two drops on
Easy, three on Medium or four on Hard.

**Split Levels, cases 847–864.** Press LEFT sixteen times from the first
category. A quick opening clear can strand a buried germ. Look for a
second opening that changes the height of the last landing by four
or more rows. Either finish works. Clear all germs in two drops on Easy,
three on Medium or four on Hard.

**One or Both, cases 865–882.** Press LEFT fifteen times from the first
category. You can clear both halves of the opening capsule at once or
save one half for later. Look at where the loose half will fall before
you commit. Any all-clear counts within two drops on Easy, three on
Medium or four on Hard.

**Peak Shift, cases 883–900.** Press LEFT fourteen times from the first
category. Look for a chain of at least three waves, then try a different
opening column that wins with a shorter chain. Any all-clear counts
within two drops on Easy, three on Medium or four on Hard.

**Swap Sides, cases 901–918.** Press LEFT thirteen times from the first
category. Two different starts can leave entirely different groups of
germs for the final capsule. Look for a finish on either side of the
bottle. Clear all germs within two, three or four drops according to
difficulty. Any winning route within par counts.

**Long Lines, cases 919–936.** Press LEFT twelve times from the first
category. One route clears at least five cells in a single line. Try
a different opening column to get by with groups of four. Neither
approach is required. Clear all germs in two drops on Easy, three on
Medium or four on Hard.

**Cut Loose, cases 937–954.** Press LEFT eleven times from the first
category. Look for a linked pair you can split on the opening clear.
You can also win while leaving the pairs intact on that first flash.
Clear all germs in two drops on Easy, three on Medium or four on Hard.

**First Flash, cases 955–972.** Press LEFT ten times from the first
category. A clear made entirely of capsule halves can open a path to
the buried germs. Try another opening column to hit a germ on the
first flash instead. Clear all germs in two drops on Easy, three on
Medium or four on Hard.

**Two at Once, cases 973–990.** Press LEFT nine times from the first
category. Find two germs that one drop can clear together, then try
a different opening column and take them out on separate drops.
Both plans count. Clear all germs within two drops on Easy, three on
Medium or four on Hard.

**Last Flash, cases 991–1008.** Press LEFT eight times from the first
category. On the last drop, you can get every remaining germ on
contact. With a different opening column, you can also let gravity
finish the job. Clear all germs in two drops on Easy, three on Medium
or four on Hard.

**Color Sweep, cases 1009–1026.** Press LEFT seven times from the first
category. Look for a group of germs of the same color. You can wipe out
that color on your first drop or open in another column and leave the
whole group for the last drop. Any clear within par counts. You get two
drops on Easy, three on Medium and four on Hard.

**Dig or Skim, cases 1027–1044.** Press LEFT six times from the first
category. Look for a buried germ and another at least three rows
higher. You can take either one first by changing your opening.
On Medium and Hard, watch for an inviting clear that leaves too much
work for the remaining capsules. Clear every germ within par.

**Make Room, cases 1045–1062.** Press LEFT five times from the first
category. A clear can open a landing spot for the last capsule. Try
another opening column and you can finish in space that was empty
from the start. On Medium and Hard, some opening clears leave too
much work for the remaining drops. Clear all germs in two drops on
Easy, three on Medium or four on Hard.

**Hang Time, cases 1063–1080.** Press LEFT four times from the first
category. A flat pair can hang over a gap and still lead to a win.
Try a different opening column to rest both halves on solid support.
On Medium and Hard, watch for a tempting clear that strands a germ.
Any opening counts if you clear all germs within two drops on Easy,
three on Medium or four on Hard.

**Back Again, cases 1081–1098.** Press LEFT three times from the first
category. You can return to a column you used earlier. Change your
opening and you can also finish without using a column twice.
On Medium and Hard some opening clears leave too many germs behind.
Clear every germ within two drops on Easy, three on Medium or four on Hard.

**Saving expansion progress.** In each fall setting, Pinch Point and
Forked Path store five four-bit values per case in bits 3 through 6 of
the first 180 original grades. Cases 325–396 use the same bits in
the last 72 original grades. Cases 397–414 use bits 3 through 6 of
the Fault Lines grades. Cases 325–409 store each best time across
the upper four bits of four consecutive Training record bytes. NORMAL
uses the regular side and STILL uses Mirror. The lower bits still hold
completion, grade, capsule count and stars. Training clocks stay in
their original locations. Cases 410–414 store two bytes per time,
high byte first, at slot offsets $40E, $410, $412, $417 and $419
for NORMAL and $41B, $41D, $5BC, $5BE and $7FC for STILL.

Anchor Point uses bits 3 through 6 of the Late Bloom grades. Cases
415–428 spread each time byte across three Training completion flags
14 lessons apart. Bits 1–3 of the first two flags and bits 1–2 of the
third hold the byte. The low byte starts at lesson 1 through 14 and
the high byte starts 42 lessons later. Bit 0 still records completion.
Cases 429–432 use two bytes each, high first, at slot offsets $01E,
$7FE, $9BC and $9BE for NORMAL and $90E, $91E, $BFC and $BFE for STILL.

Cross Talk shares only spare bits in Training. The lesson grade and
capsule count each use bits 0–2. Stars use bits 0–1. Cases 433–449 use
bit 3 of the grade, bit 3 of the count and bits 2–3 of the stars as
one four-bit value. Five groups of 17 lessons store the grade and
four time digits in base 16, least significant first. Case 450 uses
$915–$917 for NORMAL and $919–$91B for STILL, high time byte first
and grade in bits 3–6 of the final byte.

Cases 451–558 use at least version 2. In each
extension, bytes 0–101 store one grade per mode per case. NORMAL takes
the low nibble and STILL the high nibble. Two clock tables begin at 102
and 306. Each holds 102 two-byte entries with the high byte first. A high
byte of 0 means unplayed and 1 means attempted. Subtract 2 from a larger
high byte to read the best time. Back up before downgrading. Old builds
cannot read version 2 and can overwrite progress.

Starting with case 505, the expansion bookmark at $1B uses 253
and the local case number goes in $19. Streaks use $FE at $18 for the
new page and $FF for the first page. Both use $1C for the local number.
The second page starts at local number 199. Its first grade occupies
extension byte 54. Records counts these extra grades directly.

Cases 553–558 use reserved bytes in each CRC-protected slot. The
first attempt marks the inactive copy with T6 at $76–$77. Until then,
reserved bytes hold no grades or times. Six two-mode grades begin at
$58. Six two-byte clocks per mode start at $5E and $6A, with the same
encoding as the extension. Run `python test/tail_history.py` to check
both modes through interrupted writes, cold boots and clock damage.

Starting a case from 559 through 576 upgrades the inactive copy to version 3.
This adds 128 bytes per slot at $7F00 and $7F80. Each holds 18 grade
bytes and two tables of 18 clocks at offsets 18 and 54. The original
CRC now covers these bytes after the two version 2 pages. The marker
is still written last. Older case and streak IDs are unchanged.
Cases 559–576 use local numbers 181–198 with the same page markers.
Back up before using an older build, which cannot load version 3.
Run `python test/height_history.py` to check the first upgrade from a
full 558-case save, interrupted writes and fallback after clock damage.

Starting a Three Ways case upgrades the inactive save copy to version 4.
The original 252 grades in each setting now use three bits each. Zero
means unsolved and seven preserves a legacy clear with no grade. Cases
577–590 store each clock in the top bits of sixteen consecutive original
grades. The other four clocks per setting and all eighteen grade pairs
fit in the version 3 extension. The new bookmark numbers are 163–180.
Back up your battery file before returning to an older build. Older builds
cannot read version 4. Run `python test/three_history.py` to check migration
and recovery, then `python test/compact_history.py` to verify that solving
an original case preserves its neighbors' records.

The first Color Flip attempt upgrades the inactive copy to version 5.
Cases 595–612 use bookmark numbers 145–162. Grades share extension
bytes 108–125, with NORMAL in the low nibble. Each clock uses sixteen
solved flags recovered by packing earlier grades into three bits. The
old and new cases retain separate times and grades for each setting.

The upgrade moves the times for cases 591 and 592 to slot offsets
$78–$7F. Case 593 uses the top bits of original grades 225–240. Case
594 uses the final two bytes of the 512-byte extension for NORMAL
and the final two bytes of the 128-byte extension for STILL. The CRC
covers all three regions. Back up before downgrading. Earlier builds
cannot read version 5 and may overwrite newer progress.

Run `python test/extended_sram.py` to check both slots and interrupted
upgrades from each previous version. Run `python test/flip_history.py`
to play case 595 from a full version 4 save and test recovery after clock
damage. Run `python test/flip_neighbors.py` to improve the older grades
and times that share storage with Color Flip.

The first Long Reach attempt upgrades the inactive slot to version 6.
Its bookmarks use numbers 127–144. Each slot adds 96 bytes covered by
the CRC, at $7DA0 for A and $7EA0 for B. Eighteen grade bytes precede
two 36-byte clock tables, NORMAL first. The other six bytes are reserved.
All previous records keep their addresses. Back up before downgrading.
Older versions use the new storage as temporary memory and cannot read
version 6. The built-in CPUs now keep landing masks in their own idle
clear buffers and retire them at lock.
They score neighbors before temporarily placing a candidate on the
bottle, then remove both halves before the next candidate. The review
uses the idle second mask for the second pair of snapshots. After that
lock it can show the opening by removing the actual first capsule from
the first lock.

The first Late Turn attempt promotes the inactive slot to version 7.
The new bookmarks use numbers 109–126. The new grade and clock tables
use the same layout as Long Reach at $7D40–$7D9F and $7E40–$7E9F.
The CRC covers these 96 bytes immediately before the Long Reach data.
The previous slot stays readable until the new write commits. Back up
before downgrading as older releases cannot read version 7.

The first Triage attempt upgrades the inactive copy to version 8.
Its bookmarks use 91–108. The checksum now covers the whole $7D00
or $7E00 page. The first 18 bytes hold the new grades. Ten clocks per
mode follow at offsets 18 and 38. Three more start at 58 and 154,
then one per mode at 250 and 252. Cases 663–666 each use sixteen
grades from Color Flip, Long Reach, Late Turn and Triage respectively.
Bit 3 in each grade byte holds one NORMAL time bit and bit 7 holds
one STILL time bit, most significant first. All previous grades and
clocks stay in place. Back up before downgrading as older builds use
the start of these pages for temporary review boards.

The first Big Finish attempt upgrades the inactive copy to version 9.
Bookmarks use 73–90. After the version 8 payload the checksum covers
88 more bytes at $7850 for A or $78A8 for B. These hold the 18 grade
pairs, 18 NORMAL times and 17 STILL times. The last STILL time uses
the reserved bytes at $7DFE or $7EFE. Both slots retain every previous
grade and frame count. Back up before downgrading. Older builds use
the new area for temporary data.

**Version 10 saves.** Starting any case from 685 onward
upgrades older saves. Bookmarks use 55–72 for Spare Parts, 37–54
for Last Color, 19–36 for Right Angle and 1–18 for Second Wave.
On the next page (marker 254), Chain Timing uses 1–18, Twin Finish
uses 19–36, Deep Choice uses 37–54, Either Half uses 55–72,
Same Landing uses 73–90, Split Levels uses 91–108, One or Both uses 109–126
Peak Shift uses 127–144, Swap Sides uses 145–162, Long Lines uses 163–180,
Cut Loose uses 181–198, First Flash uses 199–216, Two at Once uses 217–234
and Last Flash uses 235–252. Color Sweep uses marker 255 with
IDs 1–18. It fills the nineteenth mapped file. Dig or Skim uses
the same page with IDs 19–36 in the first shared extension file.
Make Room uses IDs 37–54 in the second shared file.
Hang Time uses IDs 55–72 in the third and Back Again uses 73–90 in the fourth.
The page streak tag is zero
with a nonzero local ID. A loss clears both bytes.
Back up before downgrading. Older builds cannot
read version 10 and may initialize over it.

The battery still holds 8 KiB. During conversion the game keeps a
complete version 9 profile in A until B has committed. Both generations
then share the 3,056 bytes at $6010. Each has a separate header, CRC,
extension data, repair data and undo journal. The old B payload holds
two 1,528-byte records starting at $6C10 and $7208. The first 1,080
bytes in each record reserve space for twelve sets of 18 cases.
Each set stores 18 paired grades, then 18 NORMAL times and 18 STILL
times, high byte first. The clock encoding and attempt flags are unchanged.

**Shared extensions (10.2).** Opening any case from Color Sweep onward moves a mapped profile
to version 10.2. The game first commits a full copy in A if needed.
The old records in A keep both clocks and grades. Their former copies
in B make room for eight more sets of 18 cases. The cartridge still
uses 8 KiB of battery memory. Back up the save before switching to
an earlier build.

The shared write log now also covers $7900–$7FFF. Ten more stripe
checksums fit in bytes 58–77 of each directory. The existing XOR
recovery block protects all 26 stripes. Sweep still has two copies.
Run `python test/wide_history.py` and `python test/wide_play.py`
with py65 to check both upgrade paths, interrupted writes, damaged
records, controller saves and the full picker.

**Mapped case files (10.1).** Starting a case from 901 onward converts
the profile to mapped storage. Earlier cases alone keep the old format. The
mapped layout reserves space for seven more sets without shortening
either clock. Each side contributes ten 90-byte physical files, a
90-byte directory and a 90-byte recovery block. Nineteen files hold
records. To edit a file, copy it into the spare and swap the two entries
in the new directory. The old generation keeps its own map. During the
first conversion, the first ten files stay in place and the last two
are copied to the inactive side. The generation checksum covers the map,
all file checksums and the XOR recovery block. A failed file checksum
allows one file to be rebuilt and rechecked before any repair is written.
Use `python test/file_pool.py` for the reference model,
`python test/pool_writes.py` with py65 for per-write reset tests and
`python test/pool_history.py` for picker and controller replays.

Before changing a shared byte the game records its old value. It commits
only after writing the complete checksum. After an interrupted save it
can replay the undo journal in reverse. A parity block and 16 checksums
also allow repair of one damaged 192-byte stripe in the shared profile.
The game verifies the full generation before applying repairs. Damage
across multiple shared stripes can affect both generations. If neither
can be verified and a version 10 header is recognizable, the game runs
without saving and leaves the battery available for recovery. The title
shows SAVE ERROR and SAVING DISABLED. Records reports the unavailable
profile. You can still play, change FALL for this session and solve cases.
The picker shows blank grades. Puzzle results replace the streak with
SAVING IS DISABLED. A solve still shows your grade and elapsed time.
Training clears still earn grades and stars,
with NOT SAVED beside the time. Run `python test/save_notice.py` to verify
these screens and check that gameplay leaves the damaged profile intact.

Run `python test/promote.py` for conversions from versions 1–9,
`python test/recovery.py` for simulated power cuts and damaged data,
`python test/transactions.py` for the assembled transaction driver,
and `python test/journal_play.py` for leaderboard shifts and cold recovery.
Use `python test/flip_neighbors.py --journal` for grade and time updates
on a version 10 profile. Run `python test/journal_history.py` for
controller upgrades, cold reloads and damaged-clock fallback on all twelve files.

Run `python test/planner_saves.py` to verify both slots during a CPU
match on the standard, pastel and silent builds.

To verify these boards run `python test/field.py` and
`python test/field_routes.py`. The first checks minimum par, losing
openings, distinct winners and both fastest pad times. The second plays
every winning route in both settings. Use `python test/field_misses.py`
to replay a near miss on each board, verify the remaining germ count
and check that the picker shows an attempt without a grade or time.
Run `python test/pinch_cues.py`
to verify each sheltered entry on the coach route. The save tests are
`python test/field_history.py`, `python test/packed_history.py`,
`python test/split_history.py`, `python test/fuse_history.py` and
`python test/flank_history.py`. Run `python test/order_history.py` to
verify both first-drop orders on a complete 468-case save and both clear
patterns on a complete 486-case save. Run `python test/angles_history.py`
to check the 504- and 522-case upgrades, damaged-clock recovery and totals above 511. Run `python test/catalog.py` to check every
case number, grade strip and best time in both scroll directions and fall settings.
Run `python test/shared_training.py` to replay both Training profiles with all
1,368 version 9 puzzle times populated. Run `python test/history_capacity.py` after building the standard ROM to
check every shared address and timing table page in a disposable test build.
After a board change, run
`python test/field.py --write`, then `python tools/gen_field.py` and
`make variants` before running both tests again.

Puzzle has 1098 cases in sixty-one categories. Each has a distinct starting
layout, even ignoring color and left-right reflections. The line above
CATEGORY explains the selected case. X counts waves on one drop. L counts
lines on one drop, including simultaneous clears. A rule marked EACH DROP
applies to every capsule. On the picker, SELECT jumps
to the next unsolved case, wrapping around at the end. From Random or
Daily Dose it searches from the beginning within the selected difficulty.
MIXED includes all cases. When every case in the search is solved, the
selection stays put and the picker shows ALL SOLVED or TIER CLEAR until
you move the cursor. Press SELECT with A or START to play the next
unsolved case immediately. If the search is empty you stay on the picker.
For a grade you can improve, hold DOWN and press SELECT. This searches
the same range for a solved case graded D through A. It can wrap back
to the current case. NONE D-A means no grades in that range qualify.
Add A or START to the search to play the match immediately.
B cancels the search and returns to setup. UP and DOWN skip the
read-only case count on Random and Daily Dose. A plays the case on display. While holding a direction, A or START
plays the current case even when an automatic step falls due. B returns
to setup. A fresh direction there works immediately after leaving
Training, Puzzle or Records. Release and press LEFT or RIGHT again to scroll after a jump.
On a numbered case, PLAN shows every playable capsule from left to right
in its starting orientation. Random and Daily Dose keep the row blank
until you start. The picker shows six grades for the selected tier. A dash means unplayed. An exclamation mark means attempted but unsolved.
The arrow marks the current case. Check the capsule budget and any required
chain length. A chain counts successive waves from one lock. NECK means
the top four rows of the two center columns must also be clear. With
0PCS you must remove every capsule half along with the germs.

The result shows the category and difficulty of the case you played,
including Random Case and Daily Dose draws. On a win, the A/START
line shows the next case number for a regular set or Daily Dose.
Random Case draws on confirmation. After case 6 in a regular
set, A or START returns to case 1 of the same category and difficulty.
On a regular win, the card shows the next unsolved case number.
RIGHT plays that case across tiers in the current file. It wraps and
disappears when the file is complete. The original 252 cases and the
414 expansion cases each have their own search.
DOWN plays the next solved case below S, skipping the current case.
Its number appears on the win card only when there is one to improve.
This starts a fresh attempt, so a clean win can raise the grade to S.

The first five categories have 30 distinct Easy layouts. Case 6 ends
two rows with one upright capsule. In case 19, the red tower clears
either way. Leave blue on the side that opens the yellow stack for
the next capsule. In case 20, split the first pair to
prime a double clear. Drill through both layers of the stack in 21.
Build a flat bridge for the second pair in 22. In case 23, either end of the
raised row offers an immediate clear. Save the row for a cascade. In 24,
let one tower hold up the row trigger for a three-wave finish.

Chain Setup starts with a choice in case 37. The twin towers give two lines
in one wave. Trigger the buried row to make the second wave instead.
Drill into the buried stack in case 38. In 39, drop
the linked pair intact to finish both colors on the floor. Case 40
needs a third wave to clear the last germ. Case 41
uses a linked pair and case 42 a suspended row. In Neck Escape, 76
uses a raised shelf and 78 asks you to reach the high row.

Every case needs steering or rotation. The wall doubles in cases 1 and 2
clear only junk. In case 2 even a two-wave cascade can miss the far
tower. In case 3, both rows can give a second wave. Stand the pair
upright so the loose half reaches the marked row. Case 4 needs a simultaneous
clear across two stacks. In case 5, clear the tower that lets the loose half
reach the floor. In 6, clear both rows at once. The tall stack can give two
waves without removing a germ.

In Neck Escape case 74, watch where the spare half will land. It can
block the neck even after the last germ disappears. Cases 73, 75 and 77 ask for
two lines in one drop. In 75 the obvious double leaves a buried germ.
In 77 a hanging half needs another of its color to fall with it. Cases 48 and 80 require aiming both drops. Existing
grades carry over.

Medium 1-Move Clear includes two upright slides. A flat cut in case 9
leaves the buried triple intact. Stand the capsule over the stack so
the top half falls through. In case 10 that half must land beside a
row. In case 12, slip in from the wall under the link. Every board
has at least 24 filled cells and a tempting partial clear. Medium Neck
Escape starts with two tall stacks hiding the next targets. Both stacks
have to open on the same drop. In case 79, stand the second pair
over the blue stack so the yellow half falls into the side row.
In case 82, check which blue tower
sits beside the buried yellow germ before committing the second pair.
In case 84, send the upper half through the stack to complete the side
row. Earlier grades carry over.

Medium 2-Move Combo, Chain Setup and Tuck & Slide cases all take two drops.
In case 25, bridge the gap at the wall. Free both ends to complete the floor row.
In case 30, hang blue above its row and clear the support on your second drop.
In case 48, turn the first pair twice to build a bridge above the gap.
Every one of these 18 boards offers an opening clear that leaves no way to
finish in par. Try leaving the first capsule intact for a combo or chain.
For a tuck, clear the approach lane before sliding under the roof.
In case 65, stand the first pair upright so its top half drops into
the side row and opens the floor.
A 2L goal needs two or more lines on one lock. LINES shows your best
so far. You must also clear every germ. The result shows any germs left.
If you clear them but miss the extra goal, the card says GERMS CLEARED
below your result for that goal.

In Medium 2-Move Combo case 27, a flat finish earns the double but
misses the corner germ. Stand the final pair over blue so the two
loose ends land a row apart and finish both rows together.

Hard 1-Move Clear requires three waves from one capsule. Look for a
loose half that can finish the next line as its support falls away.
In Hard 2-Move Combo case 32, a cross can leave two germs. Flip the
second pair to clear the neighboring stack too. In case 33, stand both pairs upright to chain
through the two caps at the wall. In case 34, free the suspended blue
half before taking the exposed yellow stack. In cases 35 and 36, clear the support and let
the loose half build a triple for the finishing double.
In Hard Chain Setup case 53, the two red halves fire on waves two
and four. Open the right shaft first. Swapping the setup drops can
clear every germ but leave you one wave short.

In Neck Escape 80, stop the drop as the double reaches the side stacks.
One left tap clears two lines but misses a germ. Tap left again to
slip under the lip before the pair locks.

Hard Neck Escape gives you three drops. Open both stacks at once and
save room for the finish. In 85, stand the double upright or leave it
flat as a bridge for a three-line finish. In 86, move the double one
column right and save the final pair for the wall. In 87, compare the
three caps before spending your double. The biggest clear leaves the
wall sealed. The last two cases require a slide under a shelf. Each
of these 12 boards has only one winning opening cell and at least
one trap that clears germs. Earlier grades carry over.

Easy Tuck & Slide starts with a floor slide and a two-cell opening.
In 56 the left clear only removes junk. Use the raised support in 57.
Slide left one row above the floor in 58, then turn upright. Enter
high in 59. In 60 the wall clear leaves three germs behind. Slide
under the roof to start the second wave.

In Hard Tuck & Slide, the first four cases require at least two tucks.
The last two need three, one above the next. Leave the loose half
beside the gap to support your next entry. These six replacements
keep the original case numbers and grades.

Deep Dig adds 18 cases where clearing one layer opens the next move. Easy takes
two capsules, Medium three and Hard four. Some require a floor slide or a
three-wave chain after digging. In case 102, split the link to set up a
crossing or bridge the gap and set off a chain. In case 107, peel three layers from
the shaft and slide under the link to finish both colors on the floor. All six Easy cases have a tempting clear that strands a germ.
In 91 and 95, follow the hanging half to see where the next pair fits.
In 93, one double opens a floor slide and another leaves the shaft blocked.

Cascade Lab has 18 cases. Easy asks for three waves in two capsules.
Watch both goals. Case 110 can lose every germ in a short chain, while
case 112 can chain three times and still leave a germ. Medium adds a fourth wave and a third capsule.
In 115 and 116, two upright drops or two flat drops can set up the finish.
In 119 the double can bridge the middle or stand in the side shaft.
In 120 look for a second bridge near the left wall. Both cases allow
a flat opening or an upright one.
Hard requires a five-wave chain in four capsules on boards with over 50 filled cells.
Cross Fire asks you to make a VS attack on every drop. Clear at least two
lines with one capsule, either together or in successive waves. Even the
three-wave opener in case 130 counts as one attack. Some cases
require sliding under a suspended column to complete two lines at an
intersection.

Link Break adds 18 cases where a suspended pair supplies the second wave.
Cut one end free or remove its support to drop both halves. In case 145,
clear the towers together or drop yellow through the blue tower to
start a chain. Cut the red link with a flat pair to catch the blue row
under the leftover halves. In case 148,
each half has to complete a different row on landing. Six cases
require a slide under the overhang. Hard takes four capsules and starts
with at least 52 filled cells.

Chain Relay adds 18 cases. Make at least two waves on every drop and clear
all germs. Two lines at once count as one wave. Easy takes two drops,
Medium three and Hard five. Six cases require a tuck. In 164 and 168,
stand the first pair upright to cut through both layers.

Pulse Check requires all germs cleared within par and at least 3 lines
on Easy, 4 on Medium or 7 on Hard. Every line counts, including simultaneous lines
and cascades after gravity. Case 194 accepts all ten lines whether they
resolve in seven waves or nine.

Clean Sweep requires an empty bottle when the last germ disappears.
In four cases you must slide under a linked pair and clear the pieces
it leaves behind. In case 204, turn under the roof and finish upright
between the two rows. In 205, lay blue and red across the uneven
middle stacks to open both walls. Standing the pair up opens only one.
In 206 you can park the middle pair before
removing the two crosses. In 208, split the first pair across uneven
supports to avoid leaving loose halves. In case 209, clear the higher crossing first to
drop the other half into the lower one. Hard starts with 48 to 54
cells and five drops.
In cases 212 through 216, open both sides with upright three-line clears.
Read the floor before the final drop. In 213 and 214 one half must fall
three rows after its partner clears. In 215 and 216 the two colors
need the same gap, one after the other.

Triple Play requires at least three lines from one capsule. Each row and
column counts once, including later waves from that lock. Easy takes two
drops, Medium three and Hard four. Six cases require sliding a vertical
capsule beneath a suspended column. In case 218 raise the short stack
before completing the crossing. In 220 two upright pairs with blue
on top chain all three rows. You can also open flat and stand red on
blue, or bridge the gap with a flat finish. In 222 slide one row above
the floor.

Hold Fire ends the attempt if a drop clears even one line and leaves a
germ behind. CLEARED TOO SOON means you had drops left. On the last
drop, check the remaining germ count instead. Build both rows before closing the gap, or support a bridge
until the final cascade. Watch for tempting stacks of loose halves.
Thread upright capsules under the roofs in the last two cases of each tier. In case 236 keep
two towers level. In 238 take three waves on the last drop. In 240 slide
upright one row above the floor before closing the entry. Existing grades
carry over. Daily Dose draws five distinct categories each run.

Cases 248, 250 and 252 in Hard Hold Fire need at least two tucks.
In 248 split the colors above the long row so both
ends drop into place. In 250 leave the crossing for last. In 252
release both roof pairs to finish four lines with
your last capsule.

After a Random Case win, A draws a different case. SELECT replays the same one.
For Random Case and Daily Dose, change DIFF to EASY, MED or HARD to draw
from the 84 cases in that tier. The SOLVED row shows how many you have
cleared in each tier, with an arrow beside the active filter. MIXED
draws from the original 252 and has no arrow on this row. The filter
is shared between these two modes, independent of the regular picker,
and resets to MIXED on boot.

Consecutive wins on the same case count once toward the streak. A replay
can improve the grade. If a replay earns a lower grade or misses the goal,
Training and Puzzle result cards show the better saved grade below it.
A miss breaks the streak. Slot byte $18 records
the last case in the streak, counting from 1. Zero means no previous case,
including older saves.
A repeat miss with no streak or a replay with no new record leaves
both save slots intact. A better grade or Daily best still saves.

On a puzzle result card, press UP for the last drop or LEFT for the
opening and final boards. In review, UP and DOWN
step through each placement just as in Training. LEFT returns to the
score. On both Puzzle and Training reviews, the bottom controls show
what A or START will do. NEXT advances, RETRY repeats a miss, and LIST
ends a completed Daily Dose, skill path or final lesson. SELECT always
replays the same board. B returns to the list.

For a missed attack, relay or beat, DOWN on the result card jumps to
the first drop that missed its target. This also works with the move
hint open. The coach can suggest an earlier move if you took a different
route before missing the target.

After a miss, press RIGHT on the result card to see one suggested move.
The coach follows a verified route up to the first different placement.
Columns count from the left and rows from the top, starting at 1. The
coordinates refer to the left half of a flat capsule or the bottom half
of an upright one. TUCK means the straight drop is blocked. A different
winning route earns the same grade. Press RIGHT again to put your lock
beside the coach’s suggestion on the board as it stood just before
that move. The case number sits between the two titles. The controls
appear below the bottles, with any earlier taps above them in place of
the move coordinates. COL and ROW show your coordinates on the left of each
arrow and the coach’s on the right. The outside arrows point to each landing row and the highlighted
digits below the bottles mark the corresponding columns. An arrow
replaces the row number if they coincide. In ordinary
review only the locked capsule has markers. Press RIGHT on the compared
drop to swap the second bottle between the suggested move and the
outcome of your own move. UP and DOWN resume the usual drop review. LEFT returns to
the score. Wave and line counts describe your own lock. Viewing a hint leaves your save alone.

For straight drops, follow the buttons and arrows above the move number.
Tap each button once at spawn, shift one column per arrow, then drop.
DROP alone means the starting column and orientation are already right.

Every TUCK hint shows the last group of taps needed to enter the gap.
If a shelf blocks the approach, read the row above it first. In case
58, `R13:R R15:L` means tap RIGHT at row 13 and LEFT at row 15.
Then follow `FROM 4 FLAT TAP B` on the floor. Count rows from the top
using the lower half of an upright capsule.
On doubles the coach accepts the same landing with either end leading.
In case 66, keep the second pair flat and tap RIGHT at the floor.
For `FROM 5 FLAT TAP LEFT`, line up in column 5 in the starting
orientation. Release DOWN as you reach the indicated row and tap LEFT.
For `FROM 3 A TAP RIGHT A`, rotate once with A on the way down,
reach the row in column 3, then tap RIGHT and A in order. Press each
button separately. On long sequences L and R stand for LEFT and RIGHT.
If the turn happens above the landing, the cue starts with the column
and row for those taps. For example, C4 R07 means start the taps in
column 4 on row 7, then drop to the destination on the MOVE line.
Run `python test/tuck_cues.py` to replay these
instructions against the capsule positions in the emulator.

For the complete route audit, build the game and run
`python test/order_audit.py` with a C++17 compiler available. This is
a long headless test. It enumerates legal locks from spawn, checks
the wave and line counts with the Python solver, counts permutations
of the coach placements, then plays every winning path through the
controller. Timed boards report late finishes separately. Puzzle IDs
are 1–252, Training 1001–1085 and Mirror 2001–2085. Pass `--offline`
to skip the controller replays. Use `--still` to replay every winning
Puzzle route with stationary controls. Each route starts before the first
drop with no saved grade. It must earn S, keep the NORMAL grade empty,
and match the expected clears on every drop. Both replay modes accept
`--jobs 1` through `--jobs 4` and use one emulator by default.

Run `python tools/gen_puzzles.py` to regenerate the case records and solutions.
The generator checks settled starts, rules out shorter solutions, excludes
straight-only clears for tuck cases and finds a timed route for each placement.
After rebuilding, `python test/puzzle_mode.py` plays all 252 cases with controller
input and checks the board after every lock. Six cases share one goal and one byte for
target, speed and capsule budget. Mixed groups point to six individual
entries. The index stores the combined byte length of each pair of
cases and a four-bit adjustment to its midpoint. The high bit of the
length marks a second case that shares the first route. The loader
reflects that route, cycles the queue colors and reads separate cues
and boards for each case.

Each independent route stores two rotation bits per move, low bits
first. Five-drop hints use a second byte. The queue packs two capsule
IDs per byte, low nibble first. Two-drop cases fit the rotations above
the last queue entry. The queue is followed by one position byte
per move with a high bit for obstructed drops. Each flagged move has
one cue byte after the positions, with a three-bit starting column and
a five-bit index into the tap instructions. A prefix in $F0–$FE gives
the earlier row for taps above the landing. When the starting pose
itself is obstructed, a second optional prefix in $A0–$EF selects
an approach. Each byte stores a button in the low two bits, a row
number above it and a high bit on the last tap. Routes can share
the same ending.

Board records use byte-pair compression. Codes $80–$FF expand into pairs
of earlier symbols. Values 0–47 encode single cells with three gap bits.
Values 48–119 encode linked pairs with two position bits selecting gaps
0, 1, 6 or a fourth option that depends on orientation. Horizontal pairs
use gap 2 and vertical pairs use gap 7. Values 120–125 place one of the six single cell types
two columns beyond the next floor. These values still denote positions
when read after an absolute skip. Each gap starts one cell past the previous tag’s anchor. The scan goes up each column from the floor,
starting on the left. Gaps zero through three are literal skips. Seven
rounds the cursor up to a column floor, five goes one cell above that
floor and four goes one column farther. Six introduces an absolute
index. The encoder chooses the shortest sequence of dictionary codes
for each board. Linked halves share a tag at the left
or bottom half. The second player's idle match mask holds the
expanded bytes while the solo board loads.

`python test/drop_review.py` checks every displayed cell in both directions
for seven-drop wins, a miss and three incoming junk volleys.
`python test/pulse.py` checks reordered wins, both floor slides, 192 stars and
recovery after corrupting the clock for lesson 64.
Run `python test/pulse_routes.py` to enumerate and replay every Pulse Check
all-clear in NORMAL and STILL. It checks setup moves, gravity, saved grades
and the twelve different ways to clear case 194. The exhaustive search
uses a C++17 compiler. Run `python test/goal_reasons.py` to check the
six secondary goals that can still fail after the last germ clears.
`python test/overtime.py` checks misses and late clears on every timed
Overtime board, then earns 216 stars on a 64-lesson save. The new clocks
start at slot offset `$300` and grades at `$380`.
`python test/zero_waste.py` checks all eight empty finishes and six
near misses with no surviving germs. It also checks the 240-star total
after reset and recovery from a corrupt final grade.
`python test/finals.py` checks premature clears, retries and winning routes
for all five Finals, then verifies all 255 stars and CRC recovery.

Run `python test/puzzle_lines.py` to check every cascade wave against a separate row and column scan.
Run `python test/coach_compare.py` to check both boards for first, second and fifth drop hints.
Run `python test/puzzle_draws.py` for seeded Random Case and Daily Dose checks. `python test/training_mode.py`
checks drills, grading and loading a nine-lesson save. Run
`python test/fellowship.py` to exercise the new objectives, 108-case save
compatibility, CRC fallback and recovery to 72 stars. Run `python test/chief_rounds.py`
for missed and successful routes, VS delivery and recovery to 96 stars.
Run `python test/link_lab.py` for bridge physics and the 144-star save.
Run `python test/endurance.py` for extended drills and the full 168-star profile.
Run `python test/study_board.py` to compare all previews with their drills
and check for shorter finishes. It searches the opening from the cartridge,
including volleys shown on the study card. For goals that count qualifying
drops, it checks that the target requires every capsule.
Run `python test/personal_best.py` for tie, pause, retry and timing checks.
Training uses one code per distinct glyph in `src/lessons.txt` and
`src/lesson_labels.txt`, plus zero for the end of a line. The remaining
codes stand for pairs of earlier symbols, including whole words and
phrases. Bank 2 trains a separate dictionary on Puzzle, Records
and graduation labels in `src/case_labels.txt`. Strings needed during
the selector refresh stay uncompressed for timing. Repeated endings include the end marker, so a single
byte can print the last few letters and finish a line. The maps compile during the build with the same
packing as puzzle boards. Each arrow points to the linked partner.
Bank 2 holds each lesson’s queue and board beside the loader. A length
table locates the records. In Bank 1 each shared goal starts with a rule
byte. Its low nibble selects the objective. Its high nibble gives the
target, with 15 meaning one success per capsule through par.

Run `python test/on_call.py` for the multi-volley drills and a 120-star save.
Run `python test/preset_status.py` to check live counters, timing and retries.

## Solo and versus

In solo play, BEST shows the highest score saved at the start of the stage.
It stays blank until you have a record. A zero-point loss leaves BEST visible.
After the first lock, the lower right shows DROPS. It updates as each
new pair arrives. On a clear or top-out, TIME replaces it with minutes and whole
seconds spent on this stage, including cascades. Pauses stop the clock.
The display caps at 99:59+ and resets on the next deal.
At the result, NEXT shows where START takes you. LV gives the next
level, GRAD marks graduation after level 20 and MENU follows a top-out.
The next stage deals a fresh queue.
Clearing every germ wins the stage. If no capsule halves remain either,
ALL CLEAR replaces CLEAR! without changing the points or grade.
A chain of two or more waves in one drop earns a line under the result.
It shows the longest chain that stage. Several lines disappearing at
once count as one wave.
After a solo clear or loss, the panel under SCORE shows your grade and
rank for a nonzero score. A dash means the score missed the top six.
If saving is disabled, the grade still appears with NO SAVE in the rank row.
The number with a plus sign shows the points earned in that stage. Look
below RANK on a clear or directly below SCORE on a scoring run that ends
in TOP OUT. SCORE keeps the running total.
DROPS counts capsules locked this stage, including the last one. The
counter keeps counting after the final speed increase and shows 999+
from the thousandth lock. The next stage starts at zero.
Beating the previous high score changes SCORE to NEW BEST during the
clear. The BEST target stays visible until the stage ends. A tie keeps
the ordinary heading. The game saves the run at stage clear or game over.
Records shows all six saved solo scores with level, speed and grade.
Each scoring run counts once. Clearing a stage or losing saves your current
score and level in the same entry. Separate runs can tie, with the earlier
run listed first. Existing records keep their places until beaten.
At 100 million points, SCORE and Records switch to whole thousands (K).
Rankings still use every hundred points up to the cap of 1,677,721,500.

In 1P, clearing germs in one line shows the germ count and the points
added to SCORE. For a single line of capsule halves, the panel shows
how many halves cleared and 0 PTS. Simultaneous lines show COMBO!
with the germ and line totals for that drop. If falling pieces clear
again, the panel shows the chain depth and updates both totals.
When a combo clears only capsule halves, CELLS shows the space freed
across all waves. A cell where two lines cross counts once.
They stay visible through the next throw.

Choose 1P, VS CPU, 2P or CPU vs CPU. Versus matches go to the first player
with three wins. Records shows VS CPU WINS for matches you won against
the computer, up to 255. The deciding round saves the win immediately.
After a match win, the total appears between the bottles. NO SAVE means
the game could not record that win.
Local two-player games and CPU exhibitions leave the count unchanged.
If both bottles finish clearing or both top out on the same tick,
TIE > 1P shows that the first player takes the round. A chain can still
be settling after the last germ disappears, so two zero counts alone
do not mean a tie.
At the result, JUNK TAKEN shows the number of loose halves that
entered each bottle this round, left and right. Blocked and pending
halves do not count. The panel stays hidden if both counts are zero
and shows 99+ from the hundredth half.
Both previews disappear when a VS round ends. On a top-out the
blocked pair flashes in the neck, alternating with the warning marks.
In VS, the banner above your bottle shows 1 LINE on the first single
clear, then updates the total after each wave. Incoming junk and
results take priority. A speed notice
resumes once the clear settles.
When you pause during a clear or junk delivery in solo or VS, the chart
shows live germ counts and the lines cleared so far. It waits for pieces
to settle before judging stack height or suggesting a move for that
bottle. The other bottle still gets its own analysis if it is ready.
For a matching pair, TUCK: STACK RED IN COL 5 means to stand the pair
upright and slide under the roof into column 5. TUCK: RED PAIR IN 5-6
means to slide the pair in flat across those two columns. The chart
checks for support under either half and favors an open clear when
one is available. The chart checks how many ticks remain before the
next automatic drop. It allows one shift followed by one turn per tick.
It estimates travel on one pad in two- and three-tick steps, allowing time to
release a button before repeating it. Longer moves can still depend on
tap timing. Solo play also accepts alternating taps on the two pads.
If both necks are crowded, the chart flags the blocked one first,
then the taller stack. When both players have incoming junk, the chart
reports the larger batch. Ties go to P1.
The VS footer shows FIRST TO 3 until one side can win the match.
It then names that side, including in CPU exhibitions.
At 2–2 it reads LAST ROUND. Between rounds, MATCH POINT shows
who can win on the next deal. At 2–2 both sides see FINAL ROUND.
Earlier rounds name the player who just won, even at a 1–1 tie.
In VS CPU and 2P, TIME between the bottles shows how long the round
took. It excludes pauses, caps at 99:59+ and resets with each deal.
The center names the match winner unless you beat the CPU, when
it shows your updated win count or the save warning.
These cues and the START prompts stay
visible with 16 scanlines cropped from the bottom of the picture.
At a result, START on either pad advances to the next
round or returns to the menu after the deciding win. CPU exhibitions
advance automatically. NEXT ROUND or NEXT MATCH counts down from
three between the bottles while START stays available to exit.
Each RANDOM slot gets a new draw after a match.
Mascots and their playing styles stay fixed between rounds of that match.
Press START on either controller during a CPU
round or match result to return to setup immediately. Each bottle shows who controls it, the starting level and
its speed above the germ and win counts. JUNK under WINS tells you how
many loose halves are waiting to fall into your bottle after this turn.
While they fall, 2 GOT IN means two halves entered the bottle. Blocked
columns can reduce the count. If every target is blocked, the banner reads
0 GOT IN and the pause chart reads JUNK BLOCKED until the landing check.
If the incoming halves complete a line, JUNK POP stays visible through
the resulting clears before any interrupted SPEED UP notice resumes.
A new queued attack takes priority.
Both players can use the built-in CPU. Each side with a
coprocessor window can use its own hardware planner.

After about 17 seconds on the title, two CPUs play a live preview. Each
side gets a different board at the same level. Ten previews cover every
mascot pairing. Save progress varies the opening matchup without writing to
either save slot. Press START on either pad to return to the title, then
press it again for the menu. Run `python test/attract_demo.py` and
`python test/democheck.py` to check the rotation and return paths.

Tests: `test/vs.py N workers modes latency` (frame-exact vs `ref/medsim.py` MedMatch), `test/shots_vs.py` (headless cynes screenshots).

## Options added (Oct 2026)
- **1P CHAR / 2P CHAR**: avatar per player. GRAD (grad-cap virus, default), MONITR, PILL, BANDGE, PETRI.
  1P: drawn upper right next to the NEXT preview. 2P: one beside each bottle neck.
- **RNG CLASSIC / FAIR**. CLASSIC (default) is the faithful 128-capsule looping buffer.
  FAIR is a 9-combo bag: refill ids 0..8, Fisher-Yates for i=8..1 with j = lfsr_s0 mod (i+1),
  dealt into the same 128-slot buffer (index 127 down to 0). It is deterministic per seed,
  so FIXED seeds replay. The buffer is shared, so both players get the same sequence.
  The sim mirrors it in `ref/medsim.py: fair_sequence`.
  Fixed seeds 0000 and 0001 use the 8988 opening for both CLASSIC and FAIR.
- **Held soft drop**: DOWN held from the previous capsule keeps working; the new capsule
  soft-drops as soon as its throw ends, including in the attract demo (Dec 2026).
- **NES frame order** (Dec 2026): each frame runs gravity, then left/right, then rotation; a capsule
  locks on the first drop that fails; a rotation that does not fit gets one left kick (horizontal
  results only) or is rejected. A single-tap tuck has exactly gravity+1 frames from the frame the
  capsule reaches the tuck row (`test/tuck_window.py`).
- **Human-style CPU tucks** (`k_sdt` bit0): when the row plan needs a tuck or sidestep further down,
  the CPU soft-drops to just above that row, releases DOWN, then taps the move. The soft-drop-to-just-above-the-tuck driver (`k_sdt` bit0) was re-tested under NES order rather than assumed: CPU vs CPU, same avatar both sides, paired seeds, 480 matches at copro latency 3 frames, soft drop on beat off with a match score of 58.9% (95% CI 54.9-62.7, bootstrapped over matches), +0.79 viruses/min, 22% fewer frames per placement, and the same tuck success (98.2%). It stays on for MEDIUM/HARD (`k_sdt` = 1); EASY keeps it off.
  `test/tuck_ai.py` A/B-plays `k_sdt` 0 vs 1 per side; `test/sdt_ai.py` is the regression.
- **Built-in CPU**: when a player has no copro window, VS CPU / CPU VS CPU use an on-6502
  evaluator. It scores one column per frame, then hands off to the row-plan driver.
  It skips equivalent rotations of a same-color pair unless the CPU style
  adds a separate random adjustment to each score.
  For each landing it checks whether the required shifts and turns can fit
  before gravity locks the pair. It also checks the time to cross each divider
  along the way. Each CPU records the first obstruction in each intervening
  column during the throw. The check stays active if gravity moves the
  capsule down during scoring. A higher ledge gives the CPU fewer taps.
  Its reaction delay and minimum time between presses still apply.
- **Copro build** `build/medschool_copro.nes` (`make copro`) uses the same
  PRG and CHR payload with mapper 100. The custom core must decode
  all four PRG bank bits, fix bank 15 at $C000 and support 8 KB of
  battery SRAM. A core that masks the bank number to two bits needs
  updating before use. The two copro ports are $5000 and $5200.
  On the DRDANGER/winner core only $5200 exists, so P2 (the VS CPU opponent) gets the full
  copro brain and P1 in CPU VS CPU uses the built-in CPU.
- **Copro latency (DRDANGER):** the real firmware answers about 50 frames after GO (p90 60, max 72, measured on the copro RTL).
  Med School now steers toward the live best while the search runs, waits for DONE before it soft-drops, and gets a
  24-frame capsule throw during which the copro is already searching.

## CPU personalities, difficulty, poses (Oct 2026)
Each avatar has a play style that applies only when a CPU is controlling it. When a human picks an avatar it is purely cosmetic, and the menu shows the CPU/style/difficulty row only for CPU players.

| Avatar | Style | How it plays |
|---|---|---|
| GRAD | METHODICAL | slower pace and reaction, few mistakes, row-height aware |
| MONITR | DEFENSIVE | heavy top-of-stack penalty, low stacks preferred |
| PILL | GREEDY | high germ/match weights, soft-drops live answers |
| BANDGE | CHAOTIC | noisy eval, 40/256 capsules use built-in CPU instead of copro, most mistakes |
| PETRI | AGGRESSIVE | fastest reaction and pace a human allows (see below), combo-weighted |

Difficulty is set per CPU (EASY/MEDIUM/HARD, default MEDIUM).
- EASY: about 25% mistakes, +30 frames reaction, +6 frames pace, no tucks, no soft drop, extra noise.
- HARD: no mistakes or extra delays (human limits only), tucks always allowed, half noise.

**Human input limits (Dec 2026).** The CPU gets the same inputs, reaction window and information as a human, only more precision. One cap for every style and difficulty (a difficulty can only add to it):
- the same button (LEFT/RIGHT count as one d-pad, A/B as one, DOWN) is pressed again at most every 4 frames (15 Hz, the top of fast NES tapping); any two new presses, whatever the buttons, are at least 4 frames (+k_pace) apart and at most one new button goes down per frame; holding (DAS 16/6, soft drop) is free, as for a person;
- no input for at least 12 frames after a capsule spawns, the throw included, plus the style's reaction delay and 0-3 frames of jitter from the CPU's own LFSR; MEDIUM/HARD are capped at 19 frames, the first move the copro's reach model assumes; EASY keeps its old wait (throw + 30);
- the copro is told the same tap period (4 + pace), so it only plans moves those taps can make;
- gravity is judged from what is on screen (frames since the capsule was last seen to drop), not the hidden gravity counter.
Test: `test/cpu_input_timing.py`.

The CPU's randomness comes from its own 8-bit LFSR, seeded from the match seed. It never touches the game RNG, so seeded games stay identical.

**Copro limits:** DRDANGER firmware is unchanged. With the copro, the personality only controls pace, reaction delay, soft-drop eagerness, tuck permission, mistakes (perturbing the copro answer), and the per-capsule built-in fallback (CHAOTIC). The eval weights affect only built-in CPU picks.

Win/lose: every avatar has a unique win pose (with bounce/flip) and lose pose (pale palette with sink/shiver).

Tests: `test/personality.py h2h|diff N LV,.. workers` (set `COPRO=lat` to use the copro). Results are in `test/results/personality_*.json`.

HARD also applies a per-avatar eval override (`hard_eval` in player.inc, tuned with `test/tune_hard.py`). GRAD gets a sharper germ/run-first eval and MONITR a deeper top-danger zone. BANDGE's noise is only halved, because tuning showed that removing the noise made it weaker.

### Difficulty table (final, built-in CPU)
Match win rate of each avatar against a GRAD MEDIUM reference. Each cell is 72 matches, 24 at each of L5, L11 and L15. Data: `test/results/personality_diff24_final.json` (gitignored, local only).

| avatar | EASY | MEDIUM | HARD |
|---|---|---|---|
| GRAD | 0.11 | 0.54 | 0.76 |
| MONITR | 0.08 | 0.33 | 0.50 |
| PILL | 0.08 | 0.46 | 0.89 |
| BANDGE | 0.07 | 0.74 | 0.85 |
| PETRI | 0.03 | 0.51 | 0.78 |

PILL HARD turns soft-drop off (`hard_soft`). Its always-soft-drop habit cost it at full speed: HARD went from 0.57 to 0.89.

## Music and gravity
- The MUSIC row offers RANDOM (default), ROUNDS, PULSE, VITALS, SWING, TRANCE, WEIRD and OFF.
  The selection lasts until power-off or soft reset. Jingles still play when OFF.
  RANDOM picks from all six tracks at the start of each round and avoids repeating the previous random pick.
  ROUNDS uses Code Blue for danger. PULSE and VITALS use Pulse Rx and Vitals Rx.
  Songs 8 and 9 reuse the data of 2 and 7 and play 1.2x faster (header tempo flag, added by music/fastvar.py).
  The internal IDs are 0 ROUNDS, 1 PULSE, 2 VITALS, 3 OFF, 4 RANDOM, 5 SWING, 6 TRANCE and 7 WEIRD.
- A high stack on either side switches to that track’s danger version at the next bar.
  If a pair locks just as the bar ends, the game waits for the clear check before speeding up.
  A pair that clears itself leaves the music alone. A high stack already on the other side still counts.
  While junk or loose pieces fall, only that bottle keeps its previous
  reading. The other side can still trigger danger or return to calm.
- Garbage and post-clear gravity: 16 frames per row (GRAV_FRAMES). Garbage waits 24 frames before its first row
  (GARB_DELAY), so a volley takes 264 - 16h frames, per the owner timing spec.
- SFX 7 is the falling-pieces sound (garbage and post-clear) and 8 is speed up.
  SPEED UP appears in solo and VS when a ten-lock step shortens the fall interval.
  The last increase reads MAX PACE. It comes after 450 drops on LOW
  and MED or 490 on HI. Later drops keep that same fall interval.
  Neighboring settings with the same interval stay quiet. The notice timer
  pauses during throws and clears, and the Silent build shows it too.
  A VS cascade shows its line total before SPEED UP.
  If a VS junk warning interrupts SPEED UP, the remaining time resumes
  once the junk settles and you regain control.

## Readability and top-out clarity (Dec 2026)
- Capsule halves have an outline, a shine streak and a seam groove, so same-coloured neighbours read as separate pieces. The font has no drop shadow.
- Top-out rule (unchanged): a player loses when the next capsule spawns while row 0, column 3 or 4 is occupied.
  The loss is decided at spawn, before the throw, so the next capsule never leaves the preview. One column reaching the
  top is enough, even if the rest of the bottle is empty. Solo results show TOP OUT! above GAME OVER. In versus, garbage that lands on a column filled to row 1
  can be the piece that blocks the spawn. The losing bottle shows TOP OUT! for a blocked spawn and LOSE when the other player clears first.
- New display (no rule change): a red "!" blinks over each neck column where the spawn cell or the cell directly below it is
  occupied. While incoming junk falls, the neck warning and mascot keep reflecting the existing stack.
  They update when the junk settles. After a top-out, the capsule that could not get in is shown stuck in the neck, alternating with the "!!".
  Sprites 8-11 (OAM $20-$2F) are used for this.
- The title plays its own looping Title Theme (song 3). The attract demo keeps it. In-game songs are unchanged.

## Cartridge layout

The NES 2.0 header declares 16 banks of 16 KiB PRG ROM, 8 KiB CHR ROM
and 8 KiB battery SRAM. MMC1 mode 3 maps banks 0 through 14 at $8000
and fixes bank 15 at $C000. Banks 3, 5 and 6 hold the original cases and two expansion pages. Each stages one record in the idle
second playfield for the picker and the live decoder. To
call code in an additional bank, put the bank number in Y and a byte
offset into `bank_targets` in X and call `bank_call_y`. It restores the
previous mapping before returning. The NMI stress cartridge checks a
distinct signature at the same address in each added bank.

The first 450 cases still use version 1. Both sets of Training clocks
and the records through case 684 retain their offsets. The mapped
directory locates the later cases and preserves both times per case. Bank 4 holds the save routines, CRC tables and drop review codec.
Each drop snapshot takes 64 bytes. Training keeps both boards for
the first three drops because they can trigger junk. Puzzle keeps
both for the first drop while preserving the movement planner.
Later locks replace the previous AFTER image. Review removes the
actual pair to recover that image, including when the upper half
clipped above the neck. Snapshots use idle planner and tile buffers,
unused queue entries and the idle second board. During results the
decoder writes into the first bottle’s tile buffer. Review counters
and hint positions occupy the second player’s unused state at $A7–$E5.
The split buffer uses 56 queue bytes and $0180–$0187. The hardware
stack has the remaining 120 bytes.

The first Wide Open attempt opts into version 2 by calling `sram_extend_target`
in bank 4 between begin and commit. This reserves $7900–$7AFF for slot A
and $7B00–$7CFF for slot B. The first write clears only the inactive
extension. Later saves copy the active extension along with the original
payload. The header length becomes $0DF0 and the CRC covers the header
prefix, original payload and 512 extra bytes in that order. The commit
marker still goes last. Reading a v1 save never promotes it. Back up
before downgrading since older builds cannot read version 2.

Run `python test/extended_sram.py` for promotion, power loss, generation
wrap, CRC recovery and review isolation. Add `--extended` to the Mesen
test below to exercise a full extension through controller saves.

Use the same
ROM basename to keep the frontend's save association. To check a local
Mesen libretro core with the last 64 KiB release and the new cartridge,
run `python test/libretro_saves.py CORE OLD_ROM NEW_ROM`. The test uses
temporary data, solves a STILL case on the older cartridge and a NORMAL
case on the new one, then reloads and checks both results and the CRC.
