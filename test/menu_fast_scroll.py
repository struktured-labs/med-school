#!/usr/bin/env python3
"""Headless Mesen test for menu Left/Right hold-to-repeat and fast scrolling.
Usage: test/menu_fast_scroll.py [rom [labels]]
Set MESEN to override the Mesen 2 executable.
"""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)

LUA = r"""
local M = emu.memType.nesMemory
local function rd(a) return emu.read(a, M) end
local function wr(a,v) emu.write(a,v,M) end
local f = 0
local input = {}
local events = {}
local sounds = {}
local out = io.open(OUT, "w")
local function log(s) out:write(s .. "\n"); out:flush() end

local function finish(ok, msg)
  log((ok and "PASS " or "FAIL ") .. msg)
  out:close()
  emu.stop(ok and 0 or 1)
end
local function check(cond, msg)
  if not cond then error(msg, 2) end
end

emu.addEventCallback(function()
  emu.setInput(input, 0)
end, emu.eventType.inputPolled)

local function watch(addr)
  emu.addMemoryCallback(function(a, v)
    if rd(MODE) == 1 or rd(MODE) == 3 then
      events[#events+1] = {f=f, a=a, old=rd(a), v=v}
    end
  end, emu.callbackType.write, addr)
end
watch(0x0300)
watch(0x0306)
watch(0x7816)

-- A long case label could delay the rendering restart until
-- the pre-render line, which Mesen reports as scanline -1.
local redraws, late, latest = 0, nil, 0
local updates, finishing, last, outside = 0, false, 0, nil
emu.addMemoryCallback(function()
  local mode=rd(NMI_READY)
  if mode==4 or mode==5 then finishing=mode end
end, emu.callbackType.write, 0x2007)
-- Time the final control write after the scroll reset in both modes.
emu.addMemoryCallback(function()
  if not finishing then return end
  local training=finishing==5
  finishing=false
  local s=emu.getState()
  local line,dot=s["ppu.scanline"],s["ppu.cycle"]
  if training then
    updates=updates+1
    if line<241 or line>260 then outside="lesson "..(rd(0x7812)+1).." line "..line.." dot "..dot end
    last=math.max(last,line*341+dot)
    return
  end
  redraws=redraws+1
  if line < 241 or line > 260 then late = line.." dot "..dot.." case "..(rd(0x7815)+1) end
  latest = math.max(latest, line*341 + dot)
end, emu.callbackType.write, 0x2000)

emu.addMemoryCallback(function()
  local s = emu.getState()
  local id = s["cpu.a"]
  if id == 10 or id == 12 then sounds[#sounds+1] = {f=f, id=id} end
end, emu.callbackType.exec, AUDIO_SFX)

local function buttons(spec)
  local t = {}
  if spec then
    for k in string.gmatch(spec, "[^+]+") do t[k] = true end
  end
  return t
end
local function run(n, spec)
  input = buttons(spec)
  for i=1,n do coroutine.yield() end
end
local function idle(n) run(n or 4, nil) end
local function tap(k, hold)
  run(hold or 1, k)
  idle(4)
end
local function changes(addr)
  local t = {}
  for _,e in ipairs(events) do
    if e.a == addr and e.old ~= e.v then t[#t+1] = e end
  end
  return t
end
local function clear() events = {}; sounds = {} end

-- Hold a direction on a clamped level, resetting the level between frames when
-- it reaches an endpoint so the entire hold can be measured without clamping.
local function hold_level(n, dir, player)
  local addr = player == 2 and 0x0306 or 0x0300
  clear()
  local start = f
  local steps = {}
  for i=1,n do
    if dir == "right" and rd(addr) >= 20 then wr(addr, 0) end
    if dir == "left" and rd(addr) <= 0 then wr(addr, 20) end
    local before = rd(addr)
    run(1, dir)
    local after = rd(addr)
    if after ~= before then
      check(math.abs(after-before) == 1, "level changed by more than one step")
      steps[#steps+1] = i-1
    end
  end
  return steps
end

local function str(t)
  local a={}
  for i,v in ipairs(t) do a[#a+1]=tostring(v) end
  return table.concat(a, ",")
end

local function verify_schedule(steps, n, name)
  local expected={}
  for t=0,n-1 do
    if t == 0 or (t >= 18 and t < 90 and (t-18)%8 == 0) or (t >= 90 and (t-90)%3 == 0) then
      expected[#expected+1]=t
    end
  end
  check(str(steps)==str(expected), name .. ": got [" .. str(steps) .. "] expected [" .. str(expected) .. "]")
end

local function main()
  idle(60)
  tap("start", 2)
  idle(10)
  check(rd(MODE)==1, "did not reach main menu")
  tap("down")
  check(rd(MENU_ROW)==1, "did not reach LEVEL")

  wr(0x0300, 10)
  for _,hold in ipairs({1,2,5,12}) do
    local before=rd(0x0300)
    tap("right",hold)
    check(rd(0x0300)==before+1, "short Right tap ("..hold.." frames) did not move exactly +1")
    tap("left",hold)
    check(rd(0x0300)==before, "short Left tap ("..hold.." frames) did not move exactly -1")
  end
  log("OK short Left/Right taps move exactly one step")

  wr(0x0300,0)
  local medium=hold_level(40,"right")
  idle()
  check(#medium>=4 and #medium<=5, "40-frame hold: unexpected step count "..#medium)
  verify_schedule(medium,40,"40-frame Right hold")
  log("OK 40-frame Right hold: "..#medium.." steps at "..str(medium))

  wr(0x0300,0)
  local long=hold_level(160,"right")
  local first,second=0,0
  for _,t in ipairs(long) do
    if t<80 then first=first+1 else second=second+1 end
  end
  check(second >= first*2, "second half did not accelerate: "..first.." vs "..second)
  verify_schedule(long,160,"160-frame Right hold")
  local fast_sounds=0
  log("OK 160-frame Right hold: first 80 frames="..first.." steps, second 80="..second.." steps")
  for _,s in ipairs(sounds) do fast_sounds=fast_sounds+1 end
  check(fast_sounds > 0 and fast_sounds < #long, "fast-scroll sound was not throttled: "..fast_sounds.." sounds / "..#long.." steps")
  log("OK sound throttling: "..fast_sounds.." sounds for "..#long.." steps")

  idle(1)
  check(rd(TIMER)==0, "release did not reset hold timer")
  idle(4)
  wr(0x0300,10)
  tap("right")
  check(rd(0x0300)==11, "Right tap after release did not move exactly +1")
  tap("left")
  check(rd(0x0300)==10, "Left tap after release did not move exactly -1")
  local again=hold_level(18,"right")
  check(#again==1, "new hold did not restart the initial delay")
  idle()
  log("OK release resets to single-step behavior")

  wr(0x0300,20)
  local left=hold_level(320,"left")
  verify_schedule(left,320,"long Left hold")
  idle()
  log("OK Left hold repeats and accelerates, including timer wrap")

  -- Reverse directly without a neutral frame.
  wr(0x0300,0)
  run(100,"right")
  wr(0x0300,10)
  run(1,"left")
  check(rd(0x0300)==9, "direction reversal did not step immediately")
  run(17,"left")
  check(rd(0x0300)==9, "direction reversal retained fast repeat")
  run(1,"left")
  check(rd(0x0300)==8, "reversed direction did not start normal repeat")
  idle()
  log("OK direction reversal restarts the initial delay")

  -- Changing rows cancels the current hold until a fresh press.
  wr(0x0300,0)
  run(100,"right")
  run(1,"right+down")
  check(rd(MENU_ROW)==2, "Down did not change menu row")
  check(rd(TIMER)==0, "row change did not reset hold timer")
  local speed=rd(0x0301)
  run(30,"right")
  check(rd(0x0301)==speed, "held direction continued after changing rows")
  idle()
  tap("up")
  check(rd(MENU_ROW)==1, "Up did not return to LEVEL")
  log("OK changing rows cancels repeat")

  -- Boundaries clamp and a fresh press still reports a bump.
  wr(0x0300,20)
  run(120,"right")
  check(rd(0x0300)==20, "Right hold exceeded maximum level")
  idle()
  wr(0x0300,0)
  run(120,"left")
  check(rd(0x0300)==0, "Left hold went below minimum level")
  idle()
  log("OK level limits clamp")

  -- Player 2 level. menu_cursor.py tests the two physical ports.
  wr(0x0305,2)
  for _=1,6 do
    if rd(MENU_ROW)==5 then break end
    tap("down")
  end
  check(rd(MENU_ROW)==5, "did not reach second player LEVEL")
  wr(0x0306,0)
  local p2=hold_level(100,"right",2)
  verify_schedule(p2,100,"player 2 level hold")
  idle()
  log("OK player 2 LEVEL")

  -- Leave the menu while holding Right.
  local initial=(rd(0x7801)==1 and 0x6C00 or 0x6000)+0xC0
  for i=0,5 do wr(initial+i,0) end
  wr(0x0305,5)
  run(30,"right")
  run(1,"right+start")
  for _=1,30 do
    if rd(MODE)==3 then break end
    run(1,"right")
  end
  check(rd(MODE)==3 and rd(0x7811)==4, "did not enter puzzle picker")
  run(30,"right")
  check(rd(0x7813)==0, "held direction carried into puzzle picker")
  idle(10)

  tap("down"); idle(4)
  tap("down"); idle(4)
  check(rd(0x7825)==2, "did not reach puzzle CASE row")
  wr(0x7816,0)
  tap("right")
  check(rd(0x7816)==1, "puzzle Right tap did not move exactly +1")
  tap("left")
  check(rd(0x7816)==0, "puzzle Left tap did not move exactly -1")

  for _,dir in ipairs({"right","left"}) do
    local steps={}
    for i=1,160 do
      local before=rd(0x7816)
      run(1,dir)
      local after=rd(0x7816)
      if after~=before then
        local want=(before+(dir=="right" and 1 or 5))%6
        check(after==want,"puzzle selection moved incorrectly")
        steps[#steps+1]=i-1
      end
    end
    verify_schedule(steps,160,"puzzle "..dir.." hold")
    idle(4)
    check(rd(TIMER)==0,"puzzle release did not reset timer")
  end
  log("OK puzzle CASE picker repeats and accelerates in both directions")

  -- Verify the partial redraw matches the selected puzzle.
  idle(4)
  local function ppu(a) return emu.read(a,emu.memType.nesPpuMemory) end
  local function rowtext(row)
    local s=""
    for c=3,29 do
      local v=ppu(0x2000+row*32+c)
      if v==0xf4 then v=83 end
      if v>=32 and v<127 then s=s..string.char(v) else s=s.."?" end
    end
    return s
  end
  local function check_grades(expected,sel)
    check(rowtext(16):find("GRADES:",1,true),rowtext(16))
    for i=1,6 do
      local pos=0x2000+16*32+14+2*i
      check(ppu(pos)==(expected:sub(i,i)=="S" and 0xf4 or string.byte(expected,i)),"grade "..i.." "..rowtext(16))
      check(ppu(pos-1)==(sel==i and 0x82 or 32),"grade cursor "..rowtext(16))
    end
  end
  check_grades("------",rd(0x7816)+1)
  local want=string.format("CASE:     %d/6 #%02d",rd(0x7816)+1,rd(0x7815)+1)
  check(string.find(rowtext(14),want,1,true)~=nil,"puzzle display mismatch: "..rowtext(14).." wanted "..want)

  -- On an empty profile SELECT cycles through every case and back.
  -- Exercise all display widths and objective tags under the timing check.
  local rules={"CLEAR ALL GERMS","X: WAVES IN 1 DROP","L: LINES IN 1 DROP",
    "KEEP THE NECK OPEN","EMPTY THE BOTTLE","2+ LINES EACH DROP","DRAW ONE CASE",
    "2+ WAVES EACH DROP","5 CATEGORIES","L: MIN TOTAL LINES","NO EARLY CLEARS"}
  local function checkPlan(pills)
    local at=0x2000+23*32+5
    local want=pills and "PLAN " or ""
    if pills then
      for i=1,#pills do
        local pill=tonumber(pills:sub(i,i))
        if i>1 then want=want.." " end
        want=want..string.char(0xE5+math.floor(pill/3),0xE9+pill%3)
      end
    end
    want=want..string.rep(" ",19-#want)
    for i=1,19 do
      check(ppu(at+i-1)==string.byte(want,i),"case "..(rd(0x7815)+1).." plan tile "..i)
    end
  end
  local function rule(goal)
    if goal==6 or goal==8 then checkPlan(nil) else checkPlan(PLANS[rd(0x7815)+1]) end
    check(rowtext(6):sub(1,6)=="GOAL: ",rowtext(6))
    local line=rowtext(6):sub(7)
    check(line:match("^%s*(.-)%s*$")==rules[1+goal],line.." goal "..goal)
  end
  rule(OBJECTIVES[rd(0x7815)+1])
  local firstCase, prior=rd(0x7815), redraws
  for n=1,252 do
    tap("select")
    local id=(firstCase+n)%252
    check(rd(0x7815)==id,"skipped case "..(id+1))
    check(rowtext(8):find(" CATEGORY: ",1,true),rowtext(8))
    check(rowtext(11):find(" DIFF: ",1,true),rowtext(11))
    rule(OBJECTIVES[id+1])
    local case=string.format(" CASE:     %d/6 #%02d (-)",id%6+1,id+1)
    check(rowtext(14):sub(2)==case..string.rep(" ",26-#case),rowtext(14))
    check_grades("------",id%6+1)
  end

  run(100,"right")
  run(1,"right+up")
  check(rd(0x7825)==1,"puzzle row did not change")
  check(rd(TIMER)==0,"puzzle row change did not reset timer")
  local diff=rd(0x7814)
  run(30,"right")
  check(rd(0x7814)==diff,"puzzle repeat continued after changing rows")
  idle(4)

  -- Category changes update all selector rows, including variable-length text.
  tap("up"); idle(4)
  check(rd(0x7825)==0,"did not reach puzzle category")
  tap("right"); idle(3); tap("right"); idle(3)
  tap("down"); idle(4)
  while rd(0x7814)~=2 do tap("right"); idle(4) end
  check(rowtext(11):find("HARD PAR 3 3X",1,true),rowtext(11))
  tap("up"); idle(4)
  for _=1,3 do tap("right"); idle(3) end
  check(rowtext(8):find("DEEP DIG",1,true),rowtext(8))
  check(rowtext(11):find("HARD PAR 4",1,true),rowtext(11))
  check(rowtext(14):find("#"..(rd(0x7816)+103),1,true),rowtext(14))
  -- Deep Dig changes goals within one difficulty. Check all six
  -- selector refreshes, including removal of the preceding suffix.
  tap("down"); idle(4); tap("down"); idle(4)
  local suffix={"  ","  ","3X","3X","2L","2L"}
  for _=1,6 do
    tap("right"); idle(4)
    check(rowtext(11):find("HARD PAR 4 "..suffix[rd(0x7816)+1],1,true),rowtext(11))
  end
  tap("up"); idle(4); tap("up"); idle(4)
  tap("right"); idle(3)
  check(rowtext(8):find("CASCADE LAB",1,true),rowtext(8))
  check(rowtext(11):find("HARD PAR 4 5X",1,true),rowtext(11))
  tap("right"); idle(3)
  check(rowtext(8):find("CROSS FIRE",1,true),rowtext(8))
  check(rowtext(11):find("HARD PAR 4 2L+",1,true),rowtext(11))
  tap("right"); idle(3)
  check(rowtext(8):find("LINK BREAK",1,true),rowtext(8))
  check(rowtext(11):find("HARD PAR 4 2X",1,true),rowtext(11))
  tap("right"); idle(3)
  check(rowtext(8):find("CHAIN RELAY",1,true),rowtext(8))
  check(rowtext(11):find("HARD PAR 5 2X+",1,true),rowtext(11))
  tap("right"); idle(3)
  check(rowtext(8):find("PULSE CHECK",1,true),rowtext(8))
  check(rowtext(11):find("HARD PAR 5 7L",1,true),rowtext(11))
  tap("right"); idle(3)
  check(rowtext(8):find("CLEAN SWEEP",1,true),rowtext(8))
  check(rowtext(11):find("HARD PAR 5",1,true),rowtext(11))
  tap("right"); idle(3)
  check(rowtext(8):find("TRIPLE PLAY",1,true),rowtext(8))
  check(rowtext(11):find("HARD PAR 4 3L",1,true),rowtext(11))
  tap("right"); idle(3)
  check(rowtext(8):find("HOLD FIRE",1,true),rowtext(8))
  check(rowtext(11):find("HARD PAR 4 END",1,true),rowtext(11))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="FAULT LINES ",rowtext(8))
  check(rowtext(11):find("HARD PAR 4",1,true),rowtext(11))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="LATE BLOOM  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="PINCH POINT ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="FORKED PATH ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="SPLIT SHIFT ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="HIGH WIRE   ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="SIDE DOOR   ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="DOUBLE ECHO ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="LONG FUSE   ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="ANCHOR POINT",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="CROSS TALK  ",rowtext(8))
  do
    local base=0x6000
    local old={}
    for j=0,16 do
      local addr=base+(j<16 and 0x80 or 0x180)+4*j
      for k=1,3 do old[addr+k]=rd(addr+k) end
      wr(addr+1,8)
      wr(addr+2,0)
      wr(addr+3,12)
    end
    old[base+0x917]=rd(base+0x917)
    wr(base+0x917,0x68)
    for _,start in ipairs({0x3d4,0xabc,0xc0,0xc0+90,0xc0+180,0xc0+198,0xc0+216,0xc0+234}) do
      for j=0,17 do
        local addr=base+start+j
        old[addr]=rd(addr)
        wr(addr, start>=0x3d4 and 0xed or 0x68)
      end
    end
    local start=0x7900
    old[0x7805]=rd(0x7805)
    wr(0x7805,12)
    local directory=(rd(0x7801)==1 and 0x7208 or 0x6c10)+900
    -- Exercise both sides with a non-contiguous directory and 10.2 shared files.
    for file=0,19 do
      local physical=(file*7+3)%20
      old[directory+file]=rd(directory+file)
      wr(directory+file,physical)
    end
    for file=1,19 do
      local physical=rd(directory+file-1)
      local first=(physical>=10 and 0x7208 or 0x6c10)+90*(physical%10)
      for addr=first,first+17 do old[addr]=rd(addr); wr(addr,5) end
    end
    local shared={0x7b00,0x7b5a,0x7bb4,0x7c0e,0x7c68,0x7e00,0x7e5a,0x7f80}
    for file=1,EXPANSION_SETS-43 do
      local first=shared[file]
      for addr=first,first+17 do old[addr]=rd(addr); wr(addr,5) end
    end
    local sweep=rd(0x7801)==1 and 0x78a8 or 0x7850
    for j=0,17 do old[sweep+j]=rd(sweep+j); wr(sweep+j,5) end
    local triage=0x7d00
    for j=0,17 do old[triage+j]=rd(triage+j); wr(triage+j,5) end
    local turn=0x7d40
    for j=0,17 do old[turn+j]=rd(turn+j); wr(turn+j,5) end
    local span=0x7da0
    for j=0,17 do old[span+j]=rd(span+j); wr(span+j,5) end
    local more=0x7f00
    for j=90,125 do old[more+j]=rd(more+j); wr(more+j,13) end
    for j=0,17 do old[more+j]=rd(more+j); wr(more+j,13) end
    for _,j in ipairs({0x58,0x59,0x5a,0x5b,0x5c,0x5d,0x76,0x77}) do
      old[base+j]=rd(base+j)
      wr(base+j,j==0x76 and 84 or j==0x77 and 54 or 13)
    end
    for j=0,101 do old[start+j]=rd(start+j); wr(start+j,13) end
    local before=redraws
    tap("select"); idle(4)
    check(rowtext(16):find("ALL SOLVED",1,true),rowtext(16))
    tap("down+select"); idle(4)
    check(rowtext(16):find("NONE D-A",1,true),rowtext(16))
    check(redraws==before+2 and not late,"expansion refresh "..tostring(late))
    for addr,v in pairs(old) do wr(addr,v) end
    log("OK 846 expansion grades searched on both shortcuts")
  end
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="WIDE OPEN   ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="TRADE PLACES",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="CHANGE PACE ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="NEW ANGLES  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="FALSE LEADS ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="TWO FINISHES",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="HIGH AND LOW",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="THREE WAYS  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="COLOR FLIP  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="LONG REACH  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="LATE TURN   ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="TRIAGE      ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="BIG FINISH  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="SPARE PARTS ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="LAST COLOR  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="RIGHT ANGLE ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="SECOND WAVE ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="CHAIN TIMING",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="TWIN FINISH ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="DEEP CHOICE ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="EITHER HALF ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="SAME LANDING",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="SPLIT LEVELS",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="ONE OR BOTH ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="PEAK SHIFT  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="SWAP SIDES  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="LONG LINES  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="CUT LOOSE   ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="FIRST FLASH ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="TWO AT ONCE ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="LAST FLASH  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="COLOR SWEEP ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="DIG OR SKIM ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="MAKE ROOM   ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="HANG TIME   ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(8):sub(13,24)=="BACK AGAIN  ",rowtext(8))
  tap("right"); idle(3)
  check(rowtext(16):find("SOLVED E:00 M:00 H:00",1,true),rowtext(16))
  check(rd(0x7813)==14,"did not reach random puzzle category")
  rule(6)
  tap("right"); idle(3)
  rule(8)
  check(rowtext(14):sub(13)=="5-CASE GAUNTLET",rowtext(14))
  tap("left"); idle(3)
  rule(6)
  check(string.find(rowtext(14),"RANDOM / 252",1,true)~=nil,"random category display: "..rowtext(14))
  check(string.find(rowtext(11),"MIXED",1,true)~=nil,"random difficulty display: "..rowtext(11))
  tap("down"); idle(4)
  for _,name in ipairs({"HARD","MED","EASY","MIXED"}) do
    tap("left"); idle(4)
    check(rowtext(11):find(name,1,true) and not rowtext(11):find("PAR",1,true),rowtext(11))
    local total = name=="MIXED" and "252" or "84"
    -- Check the entire suffix after switching from the longer Daily line.
    check(rowtext(14):sub(13)==string.format("%-15s","RANDOM / "..total),rowtext(14))
    check(rowtext(11):sub(13)==string.format("%-15s",name),rowtext(11))
  end
  tap("up"); idle(4)
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="BACK AGAIN  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="HANG TIME   ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="MAKE ROOM   ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="DIG OR SKIM ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="COLOR SWEEP ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="LAST FLASH  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="TWO AT ONCE ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="FIRST FLASH ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="CUT LOOSE   ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="LONG LINES  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="SWAP SIDES  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="PEAK SHIFT  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="ONE OR BOTH ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="SPLIT LEVELS",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="SAME LANDING",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="EITHER HALF ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="DEEP CHOICE ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="TWIN FINISH ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="CHAIN TIMING",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="SECOND WAVE ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="RIGHT ANGLE ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="LAST COLOR  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="SPARE PARTS ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="BIG FINISH  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="TRIAGE      ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="LATE TURN   ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="LONG REACH  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="COLOR FLIP  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="THREE WAYS  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="HIGH AND LOW",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="TWO FINISHES",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="FALSE LEADS ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="NEW ANGLES  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="CHANGE PACE ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="TRADE PLACES",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="WIDE OPEN   ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="CROSS TALK  ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="ANCHOR POINT",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="LONG FUSE   ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="DOUBLE ECHO ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="SIDE DOOR   ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="HIGH WIRE   ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="SPLIT SHIFT ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="FORKED PATH ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="PINCH POINT ",rowtext(8))
  tap("left"); idle(4)
  check(rowtext(8):sub(13,24)=="LATE BLOOM  ",rowtext(8))
  tap("left"); idle(4)
  check(rd(0x7813)==16,"expected Fault Lines before Random")
  tap("left"); idle(4)
  check(rd(0x7813)==13,"did not return from random category")
  check(string.find(rowtext(11),"MIXED",1,true)==nil,"stale difficulty text: "..rowtext(11))
  check(string.find(rowtext(14),"RANDOM",1,true)==nil,"stale case text: "..rowtext(14))

  -- Start in RANDOM with an almost complete file. The first open case
  -- is beyond the SRAM page boundary. The second is the last record.
  for i=1,EXPANSION_SETS+1 do tap("right"); idle(4) end
  check(rd(0x7813)==14,"grade jump must start on Random")
  local grades=(rd(0x7801)==1 and 0x6C00 or 0x6000)+0xC0
  for id=0,251 do wr(grades+id,0x85) end
  wr(grades+61,0x84)
  wr(grades+64,0)
  wr(grades+251,0)
  tap("select"); idle(5)
  check_grades("SASS-S",5)
  check(rd(0x7815)==64 and rd(0x7825)==2,"SELECT missed first ungraded case")
  check(rowtext(8):find("TUCK & SLIDE",1,true),rowtext(8))
  check(rowtext(11):find("MED",1,true),rowtext(11))
  check(rowtext(14):find("5/6 #65 (-)",1,true),rowtext(14))
  tap("select"); idle(5)
  check_grades("SSSSS-",6)
  check(rd(0x7815)==251 and rowtext(14):find("6/6 #252 (-)",1,true),rowtext(14))
  check(rowtext(8):find("HOLD FIRE",1,true),rowtext(8))
  check(rowtext(11):find("HARD PAR 4 END",1,true),rowtext(11))
  tap("select"); idle(5)
  check(rd(0x7815)==64,"SELECT did not wrap to case 65")
  wr(grades+64,0x84)
  wr(grades+251,0x84)
  tap("select"); idle(5)
  check(rd(0x7815)==64 and rd(0x7825)==2,"complete file changed selection")
  tap("left"); idle(5)
  check(rd(0x7815)==63 and rowtext(14):find("#64 (S)",1,true),rowtext(14))
  log("OK next unsolved crosses pages, wraps and stops on a complete file")

  run(30,"right")
  run(2,"right+b")
  idle(40)
  check(rd(MODE)==1,"did not return to main menu")
  check(rd(TIMER)==0,"leaving puzzle picker did not reset timer")
  check(redraws >= prior + 252, "missing puzzle refreshes")
  check(not late, "puzzle redraw outside VBlank at line "..tostring(late))
  -- Keep two scanlines in reserve for the final scroll and mask writes.
  check(latest < 259*341, "puzzle picker ran out of redraw margin at dot "..latest)
  log("OK "..redraws.." puzzle updates, latest line "..math.floor(latest/341).." dot "..latest%341)
  log("OK puzzle display updates and leaving the picker resets repeat")

  -- Exercise the full display width, including the saturated streak.
  local base = rd(0x7801)==1 and 0x6C00 or 0x6000
  wr(base+0x11,252)
  wr(base+0x12,199)
  wr(base+0x13,255)
  wr(base+0x15,85)
  wr(base+0x16,255)
  for i=0,20 do wr(base+0x381+i*4, i%2==0 and 5 or 4) end
  for i=0,47 do wr(base+0x1C1+i*4, i%2==0 and 5 or 4) end
  wr(MENU_ROW,0)
  wr(0x0305,6)
  tap("start",2); idle(15)
  check(rowtext(12)=="CLEAR: 85/85 STARS: 255/255",rowtext(12))
  check(rowtext(15):find("17-24 S A S A S A S A",1,true),rowtext(15))
  check(rowtext(16):find("25-32 S A S A S A S A",1,true),rowtext(16))
  check(rowtext(17):find("33-40 S A S A S A S A",1,true),rowtext(17))
  check(rowtext(18):find("41-48 S A S A S A S A",1,true),rowtext(18))
  check(rowtext(19):find("49-56 S A S A S A S A",1,true),rowtext(19))
  check(rowtext(20):find("57-64 S A S A S A S A",1,true),rowtext(20))
  check(rowtext(21):find("65-72 S A S A S A S A",1,true),rowtext(21))
  check(rowtext(22):find("73-80 S A S A S A S A",1,true),rowtext(22))
  check(rowtext(23):find("81-85 S A S A S",1,true),rowtext(23))
  check(rowtext(24)=="SOLVED 252/1098 STREAK 199 ",rowtext(24))
  check(rowtext(25):find("BEST: 255",1,true),rowtext(25))
  tap("b",2); idle(45)
  check(rd(MODE)==1,"did not exit records")

  -- A complete S file has no shortcut targets.
  for i=0,20 do wr(base+0x381+i*4,5) end
  for i=0,15 do wr(base+0x81+i*4,5) end
  for i=0,47 do wr(base+0x1C1+i*4,5) end
  wr(MENU_ROW,0)
  wr(0x0305,4)
  tap("start",2); idle(12)
  check(rd(MODE)==3 and rd(0x7811)==1,"did not enter training picker")
  check(rowtext(15):find("10. READ THE NEXT",1,true),rowtext(15))
  check(rowtext(21):find("16. NIGHT SHIFT",1,true),rowtext(21))
  local lesson=rd(0x7812)
  run(100,"right"); idle()
  check(rd(0x7812)==lesson,"RIGHT moved on a complete file")
  check(rowtext(24)=="NO OTHER UNGRADED LESSONS  ",rowtext(24))
  tap("left"); idle(8)
  check(rd(0x7812)==lesson,"LEFT moved on an all-S file")
  check(rowtext(24)=="NO OTHER GRADES TO RAISE   ",rowtext(24))
  check(rowtext(26):find("L:IMPROVE  R:NEW",1,true),rowtext(26))
  -- Fast in-page moves must clear the prior arrow, notice and longer role.
  tap("down"); tap("down")
  check(rd(0x7812)==2 and rowtext(24)=="01/10    UP+SEL: PREV      ",rowtext(24))
  check(rowtext(22)==" COACH: PILL   - TRIAGE    ",rowtext(22))
  for i=0,15 do
    check(ppu(0x2003+32*(6+i))==(i==2 and 0x82 or 32),"stale arrow at "..i)
  end
  tap("up"); tap("up")
  check(rd(0x7812)==lesson and rowtext(22):find("GRAD   - DIRECTOR",1,true),rowtext(22))
  -- Ordinary and revised clocks use different records. A blank between
  -- them must clear the previous time, including across a page boundary.
  wr(base+0x280,61)
  wr(base+0x281,0)
  wr(base+0x32A,0)
  wr(base+0x32B,0)
  wr(base+0x358,255)
  wr(base+0x359,2)
  local oldUpdates=updates
  for i=1,85 do
    tap("down"); idle(8)
    check(rd(0x7812)==i%85,"lesson skipped at "..i)
    local want = i==85 and "BEST 01.02S" or i==16 and "BEST 12.78S" or "           "
    local idx=i%85
    if idx<16 then
      local entry=INTRO[idx+1]
      check(rowtext(4)=="PAR: "..entry[1].." "..want.." SPD: "..entry[2],"lesson "..(idx+1).." "..rowtext(4))
    else
      check(rowtext(4)==string.rep(" ",7)..want..string.rep(" ",9),rowtext(4))
    end
    check(rowtext(4):sub(8,18)==want,"best at "..i..": "..rowtext(4))
  end
  check(updates-oldUpdates==75,"expected 75 in-page updates across ten lists")
  -- Exercise the longest redraw too, restoring a displaced page hint
  -- along with objective, speed, clock, arrows and instructor.
  tap("select"); idle(10)
  tap("right")
  check(rowtext(24):find("NO OTHER UNGRADED",1,true),rowtext(24))
  tap("down")
  check(rowtext(24):find("02/10",1,true) and rd(0x7812)==17,rowtext(24))
  tap("select+up"); idle(10)
  check(rd(0x7812)==0,"page restore lost lesson")
  log("Training refreshes "..(updates-oldUpdates)..", latest line "..math.floor(last/341).." dot "..last%341)
  check(not outside, outside or "")
  -- Two missing lessons, both beyond the second SRAM page boundary.
  wr(base+0x200+1,0)
  wr(base+0x27C+1,0)
  wr(base+0xBC+1,4)
  wr(base+0x1C4+1,4)
  run(100,"right"); idle(8)
  check(rd(0x7812)==32 and rowtext(6):find("33. CROSS CUT",1,true),rowtext(6))
  check(rowtext(24)=="04/10    UP+SEL: PREV      ",rowtext(24))
  tap("right"); idle(8)
  check(rd(0x7812)==63 and rowtext(13):find("64. FINAL PULSE",1,true),rowtext(13))
  tap("right"); idle(8)
  check(rd(0x7812)==32,"RIGHT failed to wrap past the final grade")
  tap("left"); idle(8)
  check(rd(0x7812)==15 and rowtext(21):find("(A)",1,true),rowtext(21))
  tap("left"); idle(8)
  check(rd(0x7812)==17 and rowtext(7):find("(A)",1,true),rowtext(7))
  wr(base+0x81,0)
  tap("right"); idle(8)
  tap("right"); idle(8)
  tap("right"); idle(8)
  check(rd(0x7812)==0,"grade search could not reach Orientation")
  for i=0,47 do wr(base+0x1C1+i*4, i%2==0 and 5 or 4) end
  tap("down")
  check(rd(0x7812)==(lesson+1)%85,"training Down stopped working")
  tap("select"); idle(10)
  check(rd(0x7812)==16,"SELECT did not switch to Fellowship, lesson "..rd(0x7812).." screen "..rd(0x7811))
  check(rowtext(6):find("17. CLEAN SWEEP",1,true) and rowtext(6):find("(S)",1,true),rowtext(6))
  check(rowtext(13):find("24. GRAND ROUNDS",1,true) and rowtext(13):find("(A)",1,true),rowtext(13))
  check(rowtext(16):find("EMPTY THE BOTTLE",1,true),rowtext(16))
  tap("select"); idle(10)
  check(rd(0x7812)==24 and rowtext(6):find("25. NO DEAD DROPS",1,true),rowtext(6))
  check(rowtext(13):find("32. FINAL CONSULT",1,true) and rowtext(13):find("(A)",1,true),rowtext(13))
  tap("select"); idle(10)
  check(rd(0x7812)==32 and rowtext(6):find("33. CROSS CUT",1,true),rowtext(6))
  check(rowtext(13):find("40. NIGHT WATCH",1,true) and rowtext(13):find("(A)",1,true),rowtext(13))
  tap("select"); idle(10)
  check(rd(0x7812)==40 and rowtext(6):find("41. BREAK THE LINK",1,true),rowtext(6))
  check(rowtext(13):find("48. LAST LINK",1,true) and rowtext(13):find("(A)",1,true),rowtext(13))
  tap("select"); idle(10)
  check(rd(0x7812)==48 and rowtext(6):find("49. FIVE BEATS",1,true),rowtext(6))
  check(rowtext(13):find("56. FINAL SHIFT",1,true) and rowtext(13):find("(A)",1,true),rowtext(13))
  tap("select"); idle(10)
  check(rd(0x7812)==56 and rowtext(6):find("57. FIND THE BEAT",1,true),rowtext(6))
  check(rowtext(13):find("64. FINAL PULSE",1,true) and rowtext(13):find("(A)",1,true),rowtext(13))
  tap("select"); idle(10)
  check(rd(0x7812)==64 and rowtext(6):find("65. QUICK TURN",1,true),rowtext(6))
  check(rowtext(13):find("72. LAST SECOND",1,true) and rowtext(13):find("(S)",1,true),rowtext(13))
  tap("select"); idle(10)
  check(rd(0x7812)==72 and rowtext(6):find("73. NO SCRAPS",1,true),rowtext(6))
  check(rowtext(13):find("80. FINAL SWEEP",1,true) and rowtext(13):find("(S)",1,true),rowtext(13))
  tap("select"); idle(10)
  check(rd(0x7812)==80 and rowtext(6):find("81. LEVEL FIRST",1,true),rowtext(6))
  check(rowtext(10):find("85. LAST WORD",1,true) and rowtext(10):find("(S)",1,true),rowtext(10))
  check(not rowtext(11):find("86.",1,true) and rowtext(16):find("NO EARLY CLEARS",1,true),rowtext(16))
  tap("select"); idle(10)
  check(rd(0x7812)==0 and rowtext(6):find("01. ORIENTATION",1,true),rowtext(6))
  for _=1,46 do tap("up"); idle(8) end
  check(rd(0x7812)==39 and rowtext(16):find("2+ LINES EACH DROP",1,true),rowtext(16))
  tap("a"); idle(10)
  check(rowtext(5):find("NIGHT WATCH",1,true),rowtext(5))
  check(rowtext(22):find("PAR: 4  SPEED: HI   A 0/3",1,true),rowtext(22))
  tap("right"); idle(12)
  local function tile(x,y,t)
    check(ppu(0x2000+y*32+x)==t,"study tile at "..x..","..y)
  end
  -- Check the artwork too. Menu highlights share the gameplay tile IDs.
  -- Five unused color-zero slots hold the rulers and S. Check both planes
  -- of each row number and keep the original blank gameplay tiles.
  local rulers = {
    [4]={10,10,10,14,2,2,2}, [8]={14,10,10,14,10,10,14},
    [12]={78,194,66,78,72,72,238}, [16]={78,200,72,78,74,74,238}
  }
  for i=0,24*16-1 do
    local tick=rulers[math.floor(i/16)]
    local expected=ppu(0x800+i)
    if math.floor(i/16)==20 then
      check(expected==0,"blank gameplay germ "..i)
      local gold={62,99,96,62,3,99,62,0}
      expected=gold[i%16-7] or 0
    elseif tick then
      check(expected==0,"gameplay blank "..i)
      expected=tick[i%16+1] or 0
    end
    check(ppu(0x1E00+i)==expected,"study pattern "..i)
  end
  for row in pairs(rulers) do tile(2,5+row,0xE0+row) end
  tile(4,21,0xF5); tile(5,21,0xE1); tile(6,21,0xE1); tile(7,21,0xE0)
  for y=18,20 do tile(7,y,0xF5) end
  tile(24,6,0xE6); tile(25,6,0xEB)
  tile(24,10,0xE7); tile(25,10,0xE9)
  -- NEXT is blue/red. A lifts blue and B lifts red.
  tile(27,10,0xEF); tile(29,10,0xED)
  tile(27,11,0xF1); tile(29,11,0xF3)
  tile(27,12,0x41); tile(29,12,0x42)
  for n,pattern in ipairs({"00300030","02000200","00100030"}) do
    for x=1,8 do tile(17+x,15+2*n,0xE0+tonumber(pattern:sub(x,x))) end
  end
  tap("left"); idle(12)
  check(rowtext(5):find("NIGHT WATCH",1,true),rowtext(5))
  tap("b"); idle(10)
  for _=1,8 do tap("select"); idle(8) end
  tap("down"); idle(8); tap("down"); idle(8)
  tap("a"); idle(10)
  check(rowtext(5):find("BEAT THE CLOCK",1,true),rowtext(5))
  tap("right"); idle(12)
  local frozen=rd(GFRAME)+256*rd(GFRAME+1)
  idle(250)
  check(rd(GFRAME)+256*rd(GFRAME+1)==frozen,"clock ran on study page")
  tap("a"); idle(20)
  local function panel(row, n, first)
    first=first or 2
    local s=""
    for x=first,first+n-1 do s=s..string.char(ppu(0x2000+row*32+x)) end
    return s
  end
  check(panel(4,5)=="DRILL",panel(4,5))
  check(panel(16,5)=="PAR 2",panel(16,5))
  check(panel(18,8)=="4S LIMIT",panel(18,8))
  check(panel(20,9,1)=="LEFT    2",panel(20,9,1))
  check(panel(22,9,1):find("TIME 3.",1,true),panel(22,9,1))
  -- Capture the live preset before either capsule lands. The review
  -- must reconstruct these tiles even after the second lock.
  local opening={}
  for i=0,127 do opening[i]=rd(0x400+i) end
  -- Let the first capsule lock at natural speed, over the four-second budget.
  for _=1,500 do
    if rd(0x7811)==3 then break end
    idle(1)
  end
  idle(10)
  check(rd(0x7811)==3 and rd(0x781E)==2,"timer did not fail a slow lock")
  local frames=rd(GFRAME)+256*rd(GFRAME+1)
  check(frames>240,"timer failed early")
  local stamp=string.format("OVER BY %05.2fS",(frames-240)/60)
  local elapsed=string.format("TIME %05.2fS",frames/60)
  check(rowtext(8):find(elapsed,1,true),rowtext(8))
  check(rowtext(21):find(stamp,1,true),rowtext(21).." expected "..stamp)
  check(rowtext(5):find("L:TIPS R:BOARD UP:LAST",1,true),rowtext(5))
  local function review_tile(c)
    local color=c%4
    if color==0 then return 0xE0 end
    if c<4 then return 0xE0+color end
    if c<8 then return 0xF4+color end
    return ({0xF0,0xEC,0xE8,0xE4})[math.floor(c/16)]+color
  end
  local changed=0
  tap("right"); idle(12)
  check(rowtext(4):find("BEFORE",1,true) and rowtext(4):find("AFTER",1,true),rowtext(4))
  for i=0,127 do
    local start=opening[i]
    local finish=rd(0x400+i)
    if start~=finish then changed=changed+1 end
    tile(4+i%8,6+math.floor(i/8),review_tile(start))
    tile(20+i%8,6+math.floor(i/8),review_tile(finish))
  end
  check(changed>0,"no change after a natural lock")
  tap("left"); idle(12)
  check(rowtext(21):find(stamp,1,true),"review lost result time")
  tap("right"); idle(12)
  log("OK Training paging, grade rows, coach cards, timed feedback and review")
  tap("b"); idle(12); tap("b"); idle(45)
  check(rd(MODE)==1,"did not leave training")
  wr(MENU_ROW,0)
  wr(0x0305,5)
  wr(0x7813,7); wr(0x7814,2); wr(0x7816,5)
  tap("start",2); idle(15)
  check(rowtext(14):find("#144",1,true),rowtext(14))
  tap("a",2); idle(30)
  check(rd(MODE)==2 and rd(0x7815)==143,"case 144 never launched")
  check(panel(4,4)=="CASE" and panel(5,3)=="144",panel(4,4).." "..panel(5,3))
  check(panel(16,5)=="PAR 4",panel(16,5))
  check(panel(18,7)=="2L/DROP",panel(18,8))
  check(panel(20,9,1)=="LEFT    4",panel(20,9,1))
  check(panel(22,9,1)=="SENDS 0/4",panel(22,9,1))
  for _=1,500 do
    if rd(0x7811)==5 then break end
    run(1,"down")
  end
  idle(12)
  check(rd(0x7811)==5 and rd(0x781E)==2,"straight drops should miss case 144")
  check(rowtext(7):find("#144",1,true),rowtext(7))
  check(rowtext(11):find("2L+ DROPS:    00/04",1,true),rowtext(11))
  check(rowtext(21):find("RIGHT: SHOW MOVE HINT",1,true),rowtext(21))
  local gen=rd(0x7802)+rd(0x7803)*256
  tap("right"); idle(12)
  check(rowtext(21):find("MOVE 1 COL 3 ROW 10",1,true),rowtext(21))
  check(rowtext(22):find("YELLOW LEFT OF RED",1,true),rowtext(22))
  check(rd(0x7802)+rd(0x7803)*256==gen,"hint rewrote the save")
  tap("select"); idle(26)
  check(rd(MODE)==2 and rd(0x7815)==143 and rd(0x784D)==0,"hint retry did not reset")
  log("OK case 144 HUD, capsule budget and missed attack feedback")

  -- Puzzle never leaves the visible board. Move to Training for
  -- the palette checks because its chart still swaps nametables.
  tap("start"); idle(8)
  check(rd(0xff)==0 and panel(20,9,1)=="  PAUSE  ","Puzzle pause hid the bottle")
  tap("b"); idle(16)
  check(rd(0x7811)==4,"pause exit missed the picker")
  tap("b"); idle(45)
  wr(MENU_ROW,0)
  wr(0x0305,4)
  tap("start",2); idle(15)
  tap("a",2); idle(15)
  tap("a",2); idle(30)
  check(rd(MODE)==2 and rd(0x7810)==1,"did not launch Training")

  -- Exercise every backdrop with the longest stage-selection loop.
  -- SELECT restores the board from the chart and START resumes from it.
  local restoring, restored, latestRestore, badRestore = false, 0, 0, nil
  emu.addMemoryCallback(function()
    restoring=true
  end,emu.callbackType.exec,RESTORE_PLAY)
  emu.addMemoryCallback(function(a,v)
    if restoring and v>=128 then
      restoring=false
      local s=emu.getState()
      local line,dot=s["ppu.scanline"],s["ppu.cycle"]
      restored=restored+1
      if line<241 or line>260 then badRestore=line.." dot "..dot end
      latestRestore=math.max(latestRestore,line*341+dot)
    end
  end,emu.callbackType.write,0x2000)
  for i=0,4 do
    wr(ROUND_NO,255-rd(0x300)-i)
    tap("start"); idle(8)
    check(rd(0xff)==1,"chart missing")
    tap("select")
    check(rd(0xff)==3,"paused board missing")
    tap("select")
    tap("start")
    check(rd(0xff)==0,"resume failed")
  end
  log("Completed controller script at frame "..f)
  check(restored==10,"expected ten play palette uploads, got "..restored)
  check(not badRestore,"late palette restore "..tostring(badRestore))
  log("OK pause restores through line "..math.floor(latestRestore/341).." dot "..latestRestore%341)
end

-- Beyond the original four expansion sets, each new category adds
-- three explicit 5-frame taps and 3 + 4 + 4 idle frames to this script.
local catalogFrames = (EXPANSION_SETS-4)*(5+3 + 5+4 + 5+4)
local co=coroutine.create(main)
emu.addEventCallback(function()
  f=f+1
  local ok,err=coroutine.resume(co)
  if not ok then
    finish(false,tostring(err))
  elseif coroutine.status(co)=="dead" then
    finish(true,"menu fast scroll")
  elseif f>5000 + 252*5 + 85*13 + 200 + catalogFrames + 18 then  -- puzzle taps and one full lesson sweep
    finish(false,"test timed out at frame "..f)
  end
end,emu.eventType.endFrame)
"""

def find_mesen():
    home = Path.home()
    candidates = [
        os.environ.get("MESEN"),
        shutil.which("Mesen"),
        shutil.which("mesen"),
        str(home / "mesen2-vsrules" / "Mesen"),
        str(home / "tools" / "mesen2-rcr" / "Mesen-src"),
    ]
    for c in candidates:
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return c
    raise SystemExit("Mesen 2 not found; set MESEN to its executable")

def main():
    rom = Path(sys.argv[1] if len(sys.argv) > 1 else "build/medschool.nes").resolve()
    lab = Path(sys.argv[2] if len(sys.argv) > 2 else rom.with_suffix(".labels")).resolve()
    labels = {}
    for line in lab.read_text().splitlines():
        m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
        if m:
            labels.setdefault(m.group(2), int(m.group(1), 16))
    src = (ROOT / "src" / "menu_repeat.inc").read_text()
    timer = int(re.search(r"^msr_timer\s*=\s*\$([0-9A-Fa-f]+)", src, re.M).group(1), 16)
    mesen = find_mesen()

    with tempfile.TemporaryDirectory(prefix="menu-fast-scroll-") as td:
        tmp = Path(td)
        cfg = tmp / ".config" / "Mesen2"
        cfg.mkdir(parents=True)
        (cfg / "settings.json").write_text(json.dumps({
            "Preferences": {"PauseWhenInBackground": False, "PauseWhenInMenusAndConfig": False},
            "ScriptWindow": {"AllowIoOsAccess": True},
            "Debug": {"ScriptWindow": {"AllowIoOsAccess": True}},
            "Emulation": {"EmulationSpeed": 0},
        }))
        result = tmp / "result.txt"
        # Read par and speed from the authoring rows, independently of
        # the packed budget table. Exclude the extra NEXT and instructor.
        rows = [line.split() for line in Path("src/lessons.txt").read_text().splitlines()
                if line.startswith("OBJ_")]
        speeds = ("LOW","MED","HI ")
        intro = ",".join('{%d,"%s"}' % (len(row)-5, speeds[int(row[2])]) for row in rows[:16])
        solutions = json.loads(Path("test/puzzle_solutions.json").read_text())
        objectives = ",".join(str(case["obj_type"]) for case in solutions)
        plans = ["".join(map(str,case["queue"][:case["par"]]))
                 for case in solutions]
        header = (
            f"local EXPANSION_SETS={len(Path('src/field_frames.txt').read_text().splitlines())//18}\n"
            f"local INTRO={{{intro}}}\n"
            f"local PLANS={{{','.join(map(json.dumps,plans))}}}\n"
            f"local OBJECTIVES={{{objectives}}}\n"
            f"local OUT={json.dumps(str(result))}\n"
            f"local GFRAME={labels['gframe']}\n"
            f"local MODE={labels['mode']}\n"
            f"local MENU_ROW={labels['menu_row']}\n"
            f"local TIMER={timer}\n"
            f"local NMI_READY={labels['nmi_ready']}\n"
            f"local ROUND_NO={labels['round_no']}\n"
            f"local RESTORE_PLAY={labels['restore_play_palette']}\n"
            f"local AUDIO_SFX={labels['audio_sfx']}\n"
        )
        script = tmp / "test.lua"
        script.write_text(header + LUA)
        env = dict(os.environ)
        env.pop("WAYLAND_DISPLAY", None)
        env.pop("DISPLAY", None)
        env["HOME"] = str(tmp)
        env["XDG_CONFIG_HOME"] = str(tmp / ".config")
        env["XDG_DATA_HOME"] = str(tmp / "data")
        env["XDG_CACHE_HOME"] = str(tmp / "cache")
        private_rom = tmp / (tmp.name + ".nes")
        private_rom.write_bytes(rom.read_bytes())
        # Allow a busy headless host to finish. The Lua script enforces
        # frame, scanline and redraw limits independently of wall time.
        cmd = ["xvfb-run", "-a", mesen, "--testrunner", str(private_rom), str(script), "--timeout=180"]
        try:
            p = subprocess.run(cmd, env=env, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=210)
        except subprocess.TimeoutExpired:
            if result.exists():
                print(result.read_text(), end="")
            raise SystemExit("FAIL Mesen timed out")
        text = result.read_text() if result.exists() else ""
        print(f"== {rom.name} ==")
        print(text, end="")
        if p.returncode != 0 or "PASS menu fast scroll" not in text:
            print(p.stdout)
            return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
