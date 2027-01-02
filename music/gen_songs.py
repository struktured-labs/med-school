#!/usr/bin/env python3
"""Generates med_school.txt and med_school_sfx.txt (FamiStudio text format).
All melodies are original compositions for "Med School"."""
NAMES=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
FL={'Db':'C#','Eb':'D#','Gb':'F#','Ab':'G#','Bb':'A#'}
def midi(n):
    p=n[:-1]; o=int(n[-1]); p=FL.get(p,p); return NAMES.index(p)+12*(o+1)
def name(m): return NAMES[m%12]+str(m//12-1)
def tr(n,s): return name(midi(n)+s)
Q={'maj':[0,4,7],'min':[0,3,7],'7':[0,4,7,10],'m7':[0,3,7,10],'M7':[0,4,7,11],
   'm7b5':[0,3,6,10],'m6':[0,3,7,9],'m9':[0,3,7,10,14]}
STAB={'maj':'StabMaj','min':'StabMin','7':'StabDom7','m7':'StabMin7','M7':'StabMaj7','m7b5':'StabHalfDim','m6':'StabMin','m9':'StabMin7'}
def env(t,vals,loop=None,rel=None,extra=''):
    s=f'\t\tEnvelope Type="{t}" Length="{len(vals)}"'
    if loop is not None: s+=f' Loop="{loop}"'
    if rel is not None: s+=f' Release="{rel}"'
    return s+extra+f' Values="{",".join(map(str,vals))}"'
def inst(n,*envs): return [f'\tInstrument Name="{n}"']+list(envs)
INSTR=[]
INSTR+=inst('LeadStac',env('Volume',[13,11,9,7,5,3,2,1,0]),env('DutyCycle',[2]))
INSTR+=inst('LeadHold',env('Volume',[13,11,10,9,9,8,8,7,7,6,6,5,5,4,4,3]),env('DutyCycle',[2]))
for nm,arp in [('StabMaj',[0,4,7]),('StabMin',[0,3,7]),('StabDom7',[0,4,7,10]),('StabMin7',[0,3,7,10]),('StabMaj7',[0,4,7,11]),('StabHalfDim',[0,3,6,10])]:
    INSTR+=inst(nm,env('Volume',[8,7,5,3,1,0]),env('DutyCycle',[1]),env('Arpeggio',arp,loop=0))
INSTR+=inst('Bass',env('Volume',[15]))
INSTR+=inst('Hat',env('Volume',[5,3,1,0]))
INSTR+=inst('HatOpen',env('Volume',[6,5,4,3,2,1,0]))
INSTR+=inst('Snare',env('Volume',[13,10,8,6,4,3,2,1,0]),env('Arpeggio',[2,0,0],))
INSTR+=inst('Kick',env('Volume',[12,8,4,0]),env('Arpeggio',[0,-3,-6,-6]))
INSTR+=inst('Brush',env('Volume',[3,3,2,2,2,1,1,1,0]))
INSTR+=inst('BrushAcc',env('Volume',[5,4,4,3,3,2,2,1,1,0]))
INSTR+=inst('FastArp',env('Volume',[6,4,3,1,0]),env('DutyCycle',[0]))
INSTR+=inst('Fanfare',env('Volume',[14,12,11,10,10,9,9,9,8,8,8,7,7,7,6,6,6,5,5,4,4,3,3,2,2,1]),env('DutyCycle',[2]))
INSTR+=inst('Harm',env('Volume',[9,8,7,7,6,6,5,5,4,4,3,3,2,2,1]),env('DutyCycle',[1]))
INSTR+=inst('DriveLead',env('Volume',[13,12,11,10,9,9,8,8,7,6,5,4,3,2,1,0]),env('DutyCycle',[2,2,2,1],loop=3))
INSTR+=inst('BounceLead',env('Volume',[14,12,10,9,8,7,6,5,4,3,2,1,0]),env('DutyCycle',[2,2,1]))
INSTR+=inst('Pluck',env('Volume',[7,5,4,3,2,1,0]),env('DutyCycle',[0]))
INSTR=[l for l in INSTR if l.strip()]
INSTR=[l.split('\n')[0] for l in INSTR]
HATN,HATON,SNN,KICKN,BRN='C#5','C5','F#3','A#2','D5'  # noise "notes" (pitch index = note&15)

def parse(bar):
    toks=bar.split(); assert len(toks)==16,(bar,len(toks))
    out=[];cur=None
    for i,t in enumerate(toks):
        if t=='-': cur[2]+=1
        else:
            if cur: out.append(cur); cur=None
            if t!='.': cur=[i,t,1]
    if cur: out.append(cur)
    return out
class Song:
    def __init__(s,name,nl,groove=None,loop=0):
        s.name=name;s.nl=nl;s.groove=groove;s.loop=loop;s.ch={c:[] for c in ['Square1','Square2','Triangle','Noise','DPCM']}
    def bar(s,c,notes):  # notes: (row,val,durRows,instr[,vol])
        s.ch[c].append(notes)
    def t(s,r):
        base=int(round(r*s.nl))
        if not s.groove: return base
        sw={'7-7-5-5':(0,2,3,1),'6-6-4-4':(0,1,2,1)}[s.groove]
        return base+sw[int(r)%4]
    def nbars(s): return max(len(v) for v in s.ch.values())
    def text(s,pre):
        n=s.nbars(); g=f' Groove="{s.nl}" GroovePaddingMode="Middle"'
        L=[f'\tSong Name="{s.name}" Length="{n}" LoopPoint="{s.loop}" PatternLength="16" BeatLength="4" NoteLength="{s.nl}"{g}']
        for c,bars in s.ch.items():
            L.append(f'\t\tChannel Type="{c}"')
            pats={}
            for i,b in enumerate(bars):
                if not b: continue
                key=repr(b)
                if key not in pats:
                    pn=f'{pre}{c[0]}{c[-1]}{len(pats):02d}'; pats[key]=pn
                    L.append(f'\t\t\tPattern Name="{pn}"')
                    for nt in b:
                        r,v,d,ins=nt[:4]
                        dd=max(1,int(round(d*s.nl)))
                        extra=f' Volume="{nt[4]}"' if len(nt)>4 else ''
                        L.append(f'\t\t\t\tNote Time="{s.t(r)}" Value="{v}" Duration="{dd}" Instrument="{ins}"{extra}')
            for i,b in enumerate(bars):
                if b: L.append(f'\t\t\tPatternInstance Time="{i}" Pattern="{pats[repr(b)]}"')
        return L
def lead(bars,ins,sh=0,hold_ins=None):
    res=[]
    for b in bars:
        res.append([(r,tr(v,sh),d,(hold_ins if (hold_ins and d>=2) else ins)) for r,v,d in parse(b)])
    return res
def chord(sym):
    r,q=sym.split(':'); return r,q
# ---------------- ROUNDS ----------------
R_MEL=[
"C5 . F5 . A5 . F5 . G5 - A5 . . . . .",
". . D6 . C6 . A5 . . . F5 . D5 . . .",
"A#4 . D5 . F5 . D5 . E5 - F5 . . . . .",
". . C6 . A#5 . G5 . E5 . C5 . . . . .",
"C5 . F5 . A5 . F5 . G5 - A5 . . . . .",
". . E6 . C#6 . A5 . . . G5 . E5 . . .",
"D5 . F5 . A5 . D6 . C6 - A5 . F5 . . .",
"G5 . . E5 . . C5 . D5 - E5 . . . . .",
"D5 . F5 . A#5 . F5 . C6 - D6 . . . . .",
". . C#6 . C6 . A#5 . . . F5 . C#5 . . .",
"C5 . F5 . A5 . C6 . F6 - . . E6 . D6 .",
"C6 . A5 . F#5 . D5 . . . F#5 . A5 . C6 .",
"A#5 - - . A5 . G5 . F5 . . D5 . . F5 .",
"E5 - - . G5 . A#5 . C6 . . . A#5 . G5 .",
"A5 . . . F5 . . . C5 . F5 . A5 . C6 .",
"A#5 . G5 . E5 . C5 . D5 . E5 . G5 . . .",
# bridge (D minor)
"D5 - - - . . F5 . E5 - D5 . C5 . A4 .",
"A#4 - - - . . D5 . C5 - A#4 . A4 . G4 .",
"A4 - C#5 . E5 - G5 . . . F5 . E5 . C#5 .",
"D5 - - - - - . . A5 . . . D6 . . .",
"D6 - C6 . A#5 - A5 . A#5 . F5 . D5 . F5 .",
"G5 - F5 . E5 - D5 . E5 . A#4 . G4 . A#4 .",
"C5 . E5 . G5 . A#5 . C6 . A#5 . G5 . E5 .",
"G5 . . . . . . . C5 . D5 . E5 . G5 .",
]
R_CH=['F:maj','D:min','G:m7','C:7','F:maj','A:7','D:min','C:7','A#:maj','A#:min','F:maj','D:7','G:m7','C:7','F:maj','C:7',
      'D:min','G:min','A:7','D:min','A#:maj','G:m6','C:7','C:7']
def root_midi(r,lo=40):  # bass root in E2..D#3 range
    m=NAMES.index(r)+12*3
    while m<lo: m+=12
    while m>=lo+12: m-=12
    return m
def walk(chs,sh=0,dur=3):
    bars=[]
    for i,c in enumerate(chs):
        r,q=chord(c); nr,_=chord(chs[(i+1)%len(chs)])
        m=root_midi(r)+sh; iv=Q[q]; nxt=root_midi(nr)+sh
        approach = nxt-1 if (nxt-1)!=m+iv[2] else nxt+1
        seq=[m,m+iv[1],m+iv[2],approach] if i%2==0 else [m,m+iv[2],m+12,approach]
        bars.append([(k*4,name(x),dur,'Bass') for k,x in enumerate(seq)])
    return bars
def stabs(chs,sh=0):
    out=[]
    for c in chs:
        r,q=chord(c); m=root_midi(r,52)+sh  # E3..
        out.append([(row,name(m),2,STAB[q]) for row in (2,6,10,14)])
    return out
def drums_rounds(i,fill=False):
    b=[]
    for row in range(0,16,2):
        if row in (4,12): b.append((row,SNN,2,'Snare'))
        elif row in (0,10): b.append((row,KICKN,2,'Kick'))
        else: b.append((row,HATN if row!=14 else HATON,2,'Hat' if row!=14 else 'HatOpen'))
    if fill: b=b[:6]+[(12,SNN,1,'Snare'),(13,SNN,1,'Snare'),(14,SNN,1,'Snare'),(15,SNN,1,'Snare')]
    return b
rounds=Song('Rounds',6,'7-7-5-5')
for b in lead(R_MEL,'LeadStac',hold_ins='LeadHold'): rounds.bar('Square1',b)
for b in stabs(R_CH): rounds.bar('Square2',b)
for b in walk(R_CH): rounds.bar('Triangle',b)
for i in range(24): rounds.bar('Noise',drums_rounds(i,fill=i in (15,23)))
# ---------------- CODE BLUE (Rounds +2 semitones, same 24-bar layout) ----------------
cb=Song('Code Blue',5,'6-6-4-4')
for b in lead(R_MEL,'LeadStac',sh=2,hold_ins='LeadHold'): cb.bar('Square1',b)
for c in R_CH:
    r,q=chord(c); m=root_midi(r,57)+2; iv=Q[q]
    pat=(iv+[12])[:4] if len(iv)>=4 else iv+[12]
    seq=[pat[k%len(pat)] for k in range(16)] if True else None
    cb.bar('Square2',[(k,name(m+seq[k]),1,'FastArp') for k in range(16)])
for c in R_CH:
    r,q=chord(c); m=root_midi(r)+2
    cb.bar('Triangle',[(k*2,name(m+(12 if k%2 else 0)),1,'Bass') for k in range(8)])
for i in range(24):
    b=[(k,HATN,1,'Hat') for k in range(16) if k not in (0,4,8,12)]
    b+= [(0,KICKN,1,'Kick'),(8,KICKN,1,'Kick'),(4,SNN,2,'Snare'),(12,SNN,2,'Snare')]
    cb.bar('Noise',sorted(b))
# ---------------- PULSE (driving minor-key chiptune, A minor) ----------------
# Original composition for Med School: a repeated two-bar hook over pumping
# octave bass, sustained harmony on pulse 2 and a four-on-the-floor-ish beat.
P_CH=['A:min','F:maj','G:maj','E:min','A:min','F:maj','G:maj','E:maj',
      'D:min','A:min','F:maj','G:maj','D:min','A:min','E:7','E:7']
P_MEL=[
"E5 . E5 . A5 . E5 . G5 - E5 . D5 . C5 .",
"C5 . . . A4 . C5 . D5 . . . . . . .",
"D5 . D5 . G5 . D5 . F5 - D5 . C5 . B4 .",
"B4 . . . G4 . B4 . E5 . . . . . . .",
"E5 . E5 . A5 . E5 . G5 - E5 . D5 . C5 .",
"C5 . . . A4 . C5 . F5 . E5 . D5 . C5 .",
"D5 . . . B4 . D5 . G5 . F5 . E5 . D5 .",
"E5 - - - - - . . G#4 . B4 . D5 . E5 .",
"F5 . . F5 . . A5 . F5 . D5 . . . A4 .",
"E5 . . E5 . . A5 . E5 . C5 . . . A4 .",
"A5 . G5 . F5 . E5 . F5 . G5 . A5 . C6 .",
"B5 - - . . . G5 . D5 . . . G5 . B5 .",
"D6 . . C6 . . A5 . F5 . . . D5 . F5 .",
"E5 . . . A5 . C6 . E6 - - . . . . .",
"D6 . . B5 . . G#5 . E5 . . . D5 . B4 .",
"G#4 . . . B4 . . . E5 . . . . . . .",
]
pulse=Song('Pulse',6)
for b in lead(P_MEL,'DriveLead',hold_ins='LeadHold'): pulse.bar('Square1',b)
for c in P_CH:
    r,q=chord(c); m=root_midi(r,52); iv=Q[q]
    pulse.bar('Square2',[(0,name(m+iv[1]),7,'Harm'),(8,name(m+iv[2]),7,'Harm')])
for c in P_CH:
    r,q=chord(c); m=root_midi(r,38)
    pulse.bar('Triangle',[(k*2,name(m+[0,0,12,0,0,12,0,12][k]),1,'Bass') for k in range(8)])
for i in range(16):
    d={k:(HATN,1,'Hat') for k in range(0,16,2)}
    d.update({0:(KICKN,2,'Kick'),6:(KICKN,1,'Kick'),8:(KICKN,2,'Kick'),4:(SNN,2,'Snare'),12:(SNN,2,'Snare'),15:(HATN,1,'Hat')})
    if i in (7,15): d.update({13:(SNN,1,'Snare'),14:(SNN,1,'Snare'),15:(SNN,1,'Snare')})
    pulse.bar('Noise',[(k,)+d[k] for k in sorted(d)])
# ---------------- VITALS (bright/bouncy, D major) ----------------
# Original composition for Med School: hopping major-key lead, rolling broken
# chords on pulse 2, octave-bouncing bass, straight (unswung) 8ths.
V_CH=['D:maj','B:min','G:maj','A:maj','D:maj','F#:min','G:maj','A:7',
      'G:maj','A:maj','F#:min','B:min','E:min','A:maj','D:maj','A:7']
V_MEL=[
"A4 . D5 . F#5 . A5 . . . F#5 . A5 . B5 .",
"A5 . . . F#5 . D5 . B4 . D5 . F#5 . . .",
"G5 . B5 . D6 . B5 . G5 . . . B5 . D6 .",
"C#6 . . . A5 . E5 . A5 - - . . . . .",
"A4 . D5 . F#5 . A5 . . . D6 . C#6 . B5 .",
"A5 . . . C#6 . A5 . F#5 . . . E5 . F#5 .",
"G5 . F#5 . E5 . D5 . E5 . G5 . B5 . . .",
"A5 . . . G5 . E5 . C#5 . E5 . A4 . . .",
"B5 . . B5 . . D6 . B5 . G5 . D5 . . .",
"C#6 . . C#6 . . E6 . C#6 . A5 . E5 . . .",
"A5 . . A5 . . C#6 . A5 . F#5 . C#5 . . .",
"D5 . F#5 . B5 . D6 . F#6 - - . . . . .",
"E6 . D6 . B5 . G5 . E5 . G5 . B5 . . .",
"A5 . G5 . E5 . C#5 . A4 . C#5 . E5 . G5 .",
"F#5 . A5 . D6 . F#6 . A6 - - . F#6 . D6 .",
"E6 . . . C#6 . A5 . . . . . . . . .",
]
def vitals_song(nm,nl,sh):
    s=Song(nm,nl)
    for b in lead(V_MEL,'BounceLead',sh=sh,hold_ins='LeadHold'): s.bar('Square1',b)
    for c in V_CH:
        r,q=chord(c); m=root_midi(r,50)+sh; iv=Q[q]; tones=[iv[0],iv[1],iv[2],12]
        s.bar('Square2',[(k*2,name(m+tones[o]),1,'Pluck') for k,o in enumerate([0,1,2,3,2,1,2,3])])
    for c in V_CH:
        r,q=chord(c); m=root_midi(r,38)+sh; iv=Q[q]
        s.bar('Triangle',[(k*2,name(m+[0,12,iv[2],12][k%4]),1,'Bass') for k in range(8)])
    for i in range(16):
        d={0:(KICKN,2,'Kick'),2:(HATN,1,'Hat'),4:(SNN,2,'Snare'),6:(HATN,1,'Hat'),8:(KICKN,1,'Kick'),
           10:(KICKN,1,'Kick'),12:(SNN,2,'Snare'),14:(HATON,2,'HatOpen')}
        if i in (7,15): d.update({12:(SNN,1,'Snare'),13:(SNN,1,'Snare'),14:(SNN,1,'Snare'),15:(SNN,1,'Snare')})
        s.bar('Noise',[(k,)+d[k] for k in sorted(d)])
    return s
vitals=vitals_song('Vitals',5,0)
# ---------------- JINGLES ----------------
# ---------------- TITLE THEME (Eb major, own material, loops) ----------------
# Original composition for Med School (Dec 2026). It replaces the old title fanfare, which reused
# the first three bars of the Rounds melody, chords, bass and drums and then went silent, so the
# title sounded like the in-game song. This is a stately 8-bar processional in a key no in-game
# song uses (Eb major, straight 8ths at 7 frames/row): long-note lead, Alberti-style broken
# chords on pulse 2, half-note triangle bass, soft kick/brush/hat. It loops from bar 1.
T_CH=['D#:maj','C:min','G#:maj','A#:maj','G:min','G#:maj','F:m7','A#:7']
T_MEL=[
"G4 - - . Bb4 . Eb5 - - - . . D5 . Eb5 .",
"F5 - - - G5 . Eb5 . . . C5 . . . . .",
"Ab4 . C5 . Eb5 . Ab5 - - . G5 . F5 . Eb5 .",
"F5 - - - - - . . D5 . Bb4 . C5 . D5 .",
"Eb5 - - . G5 . Bb5 - - - . . C6 . Bb5 .",
"Ab5 - - - G5 . F5 . . . Eb5 . . . C5 .",
"Eb5 . F5 . Ab5 . C6 - - . Bb5 . Ab5 . F5 .",
"G5 - - - F5 - - - D5 . . . Bb4 . . .",
]
title=Song('Title Theme',7)
for b in lead(T_MEL,'LeadStac',hold_ins='Fanfare'): title.bar('Square1',b)
for c in T_CH:
    r,q=chord(c); m=root_midi(r,55); iv=Q[q]; tones=[iv[0],iv[1],iv[2],12]
    title.bar('Square2',[(k*2,name(m+tones[o]),1,'Pluck') for k,o in enumerate([0,2,1,2,3,2,1,2])])
for c in T_CH:
    r,q=chord(c); m=root_midi(r,38); iv=Q[q]
    title.bar('Triangle',[(0,name(m),7,'Bass'),(8,name(m+iv[2]),7,'Bass')])
for i in range(8):
    d={0:(KICKN,2,'Kick'),2:(HATN,1,'Hat'),4:(BRN,1,'BrushAcc'),6:(HATN,1,'Hat'),8:(KICKN,2,'Kick'),
       10:(HATN,1,'Hat'),12:(BRN,1,'BrushAcc'),14:(HATN,1,'Hat')}
    if i==7: d.update({12:(SNN,1,'Snare'),13:(SNN,1,'Snare'),14:(SNN,1,'Snare'),15:(SNN,1,'Snare')})
    title.bar('Noise',[(k,)+d[k] for k in sorted(d)])
clear=Song('Stage Clear',5,loop=2)
clear.bar('Square1',[(k,v,1 if k<12 else 16-k,'Fanfare') for k,v in zip(range(0,16,2),['F4','A4','C5','F5','A5','C6','F6','F6'])][:7])
clear.bar('Square1',[(0,'F6',2,'LeadStac'),(4,'G6',2,'LeadStac'),(8,'A6',8,'Fanfare')])
clear.bar('Square2',[(k+1,v,1,'Harm') for k,v in zip(range(0,14,2),['C4','F4','A4','C5','F5','A5','C6'])])
clear.bar('Square2',[(0,'C6',2,'Harm'),(4,'E6',2,'Harm'),(8,'F6',8,'Harm')])
clear.bar('Triangle',[(0,'F2',4,'Bass'),(4,'A2',4,'Bass'),(8,'C3',4,'Bass'),(12,'E3',4,'Bass')])
clear.bar('Triangle',[(0,'F3',2,'Bass'),(4,'C3',2,'Bass'),(8,'F2',8,'Bass')])
clear.bar('Noise',[(k,HATN,1,'Hat') for k in range(0,16,2)]); clear.bar('Noise',[(0,SNN,2,'Snare'),(4,SNN,2,'Snare'),(8,KICKN,2,'Kick'),(8,HATON,8,'HatOpen')][::1][:4])
clear.ch['Noise'][-1]=[(0,SNN,2,'Snare'),(4,SNN,2,'Snare'),(8,HATON,8,'HatOpen')]
for c in ['Square1','Square2','Triangle','Noise']: clear.bar(c,[])
over=Song('Game Over',9,loop=2)
over.bar('Square1',[(0,'A5',3,'LeadHold'),(4,'F5',3,'LeadHold'),(8,'D5',3,'LeadHold'),(12,'A4',3,'LeadHold')])
over.bar('Square1',[(0,'A#4',3,'LeadHold'),(4,'G4',3,'LeadHold'),(8,'E4',2,'LeadHold'),(10,'C#4',2,'LeadHold'),(12,'D4',4,'Fanfare')])
over.bar('Square2',[(0,'F5',3,'Harm'),(4,'D5',3,'Harm'),(8,'A4',3,'Harm'),(12,'F4',3,'Harm')])
over.bar('Square2',[(0,'G4',3,'Harm'),(4,'E4',3,'Harm'),(8,'C#4',2,'Harm'),(10,'A3',2,'Harm'),(12,'F3',4,'Harm')])
over.bar('Triangle',[(0,'D3',7,'Bass'),(8,'A#2',7,'Bass')])
over.bar('Triangle',[(0,'G2',4,'Bass'),(4,'A2',6,'Bass'),(12,'D2',4,'Bass')])
over.bar('Noise',[(0,BRN,1,'BrushAcc'),(8,BRN,1,'BrushAcc')]); over.bar('Noise',[(12,SNN,2,'Snare')])
for c in ['Square1','Square2','Triangle','Noise']: over.bar(c,[])
LS_CH=['A#:maj','F:maj','G:m7','C:7']
ls=Song('Level Select',6,'7-7-5-5')
ls_mel=["F5 . . D5 . . A#4 . C5 . D5 . F5 . . .","A5 . . F5 . . C5 . D5 . C5 . A4 . . .","A#4 . D5 . G5 . F5 . D5 - C5 . A#4 . . .","G4 . A4 . A#4 . C5 . E5 . G5 . A#5 . . ."]
for b in lead(ls_mel,'LeadStac'): ls.bar('Square1',b)
for b in stabs(LS_CH): ls.bar('Square2',b)
for b in walk(LS_CH): ls.bar('Triangle',b)
for i in range(4): ls.bar('Noise',[(r,n,d,ins) for r,n,d,ins in drums_rounds(i) if ins!='Kick' or r==0])
# Pulse 2 carries the tune. A short duty change gives way to the body,
# and pitch modulation only enters after the first twelve NTSC frames.
for voice, duty in [('Reed', 1), ('Round', 2), ('RoundEven', 2)]:
    INSTR += inst(voice, env('Volume', [15,15,15,15,14,14,14,14,14,13,13,13,14]),
                  env('DutyCycle', [2] if voice == 'RoundEven' else [1,2,duty]),
                  env('Pitch', [0]*12+[0,1,1,1,0,0,-1,-1,-1,0], loop=12))
INSTR += inst('Tip', env('Volume', [15,15,15,14,14,13,11,8,4,0]), env('DutyCycle', [2]))
INSTR += inst('Answer', env('Volume', [10,9,8,7,7,6,6,5,4,3,2,0]), env('DutyCycle', [0]))
INSTR += inst('Delay', env('Volume', [6,6,5,5,4,4,3,3,2,1,0]), env('DutyCycle', [1]))
INSTR += inst('Thump', env('Volume', [13,11,9,7,5,3,2,1,0]),
              env('Arpeggio', [5,3,1,0,-1,-1,-1]))
INSTR += inst('Rim', env('Volume', [8,5,4,2,1,0]))
INSTR += inst('Tick', env('Volume', [4,2,1,0]))
for quality, third, top in [('M',4,7),('m',3,7),('D',4,10),('o',3,6)]:
    INSTR += inst('Shell'+quality, env('Volume',[9,9,8,8,7,6,5,4,3,2,1,0]),
                  env('DutyCycle',[1]), env('Arpeggio',[0,0,third,third,top,top],loop=0))

# Rows use hexadecimal sixteenths. Each pitch is MIDI, with optional gate
# in rows after a slash. Pulse periods in this export sound one octave
# above name(midi), while the triangle already divides by two.
def phrase(song, line, voice):
    notes = []
    tokens = line.split()
    for j, token in enumerate(tokens):
        row = int(token[0],16)
        pitch, _, gate = token[1:].partition('/')
        end = int(tokens[j+1][0],16) if j+1 < len(tokens) else 16
        stop = min(end, row+int(gate)) if gate else end
        assert 0 <= row < stop <= 16
        frames = song.t(stop) - song.t(row)
        ins = 'Tip' if frames <= 8 else voice
        # Round opens at 25% for one frame before reaching 50%. At these
        # sounding pitches the narrow attack whistles. Keep the body duty
        # from frame one, with the same volume, pitch envelope and gate.
        if ins == 'Round' and int(pitch) in (69, 70, 87):
            ins = 'RoundEven'
        notes.append((row,name(int(pitch)-12),(frames-(frames > 13))/song.nl,ins))
    return notes

KIT = {'K':('C#1','Thump'),'S':('A1','Snare'),'h':('C#2','Tick'),
       'O':('C2','HatOpen'),'r':('B1','Rim'),'b':(BRN,'Brush')}
def kit(song, pattern):
    assert len(pattern)==16
    song.bar('Noise', [(i,KIT[x][0],2,KIT[x][1]) for i,x in enumerate(pattern) if x!='.'])

def echo(notes):
    return [(r+1,p,min(d,1.5),'Delay') for r,p,d,_ in notes if r<15]

def swing_chart(a,reply,bridge,turn):
    song = Song('Swing Rx',5,'6-6-4-4')
    for section, head in enumerate([a,reply,bridge,a,turn]):
        for j,(line,walkline,chords) in enumerate(head):
            notes = phrase(song,line,'Round' if section in (0,2,3,4) else 'Reed')
            song.bar('Square2',notes)
            bass = [(k*4,name(x),1.0,'Bass') for k,x in enumerate(walkline)]
            song.bar('Triangle',bass)
            comp = []
            if section == 2 and j in (0,1,4,5):
                comp = echo(notes)
            else:
                for r in ([0,6,12] if j%2==0 else [2,8,14]):
                    sym = chords[min(r//8,len(chords)-1)]
                    comp.append((r,name(int(sym[:-1])-12),2,'Shell'+sym[-1]))
            song.bar('Square1',comp)
            rhythm = 'K.h.S.h.K.h.S.h.' if j%2==0 else 'K.h.S.O.h.h.S.h.'
            if j==7: rhythm='K.h.S.h.K.r.Srrh'
            if section==2 and j<2: rhythm='b...r...b...r...'
            kit(song,rhythm.replace('S','r') if j%4 in (0,2) else rhythm)
    return song

def dance(title, sections, odd=False):
    song = Song(title,6)
    for section,bars in enumerate(sections):
        for j,(line,root,shape) in enumerate(bars):
            notes = phrase(song,line,'Reed' if section==1 else 'Round')
            song.bar('Square2',notes)
            tones = {'m':(0,3,7,12),'M':(0,4,7,12),'D':(0,4,7,10),
                     'o':(0,3,6,9),'s':(0,5,7,12)}[shape]
            low = root + (12 if root<33 else 0)
            base = low + (0 if low>=42 else 12)
            if section==2 and j in (0,1,4,5):
                comp = echo(notes)
            elif odd:
                rows = (2,6,9,13) if j%2==0 else (0,3,7,11,14)
                comp = [(r,name(base+tones[k]),1.5,'Answer')
                        for r,k in zip(rows,(2,1,0,1,2))]
            else:
                order = (0,2,1,2,3,2,1,2) if section!=3 else (3,2,0,1,2,1,0,2)
                comp = [(r,name(base+tones[order[r%8]]),1,'Answer')
                        for r in range(16) if section in (1,3) or r%2]
            song.bar('Square1',comp)
            if odd:
                bass = [(0,low),(4,low),(8,low),(11,low+2),(14,low-1)]
                if j%2: bass = [(0,low),(3,low+7),(6,low),(10,low+1),(13,low)]
                pattern = 'K.hhS.h.K..K.hrh' if j%2==0 else 'K..hS.Kh..K.S.h.'
            else:
                bass = [(2,low),(6,low),(10,low),(14,low+7)]
                pattern = 'K.O.K.h.K.O.K.h.'
            if section==2 and j<4:
                bass = [(0,low),(6,low+7),(10,low+12)]
                pattern = 'K...h...S...h.h.'
            if j==7:
                pattern='K.h.S.h.K.r.SrrS'
            song.bar('Triangle',[(r,name(p),(5 if odd else 7)/6,'Bass') for r,p in bass])
            kit(song,pattern)
    return song


# The head falls D–Db–C–Bb. A stop-time reply opens the middle eight.
def jazz(lines, changes):
    return [(line,walk,ch.split()) for line,(walk,ch) in zip(lines,changes,strict=True)]

head_changes = [
    ((34,38,41,45),'58M'), ((45,39,38,42),'57o 62D'),
    ((43,41,38,37),'55m'), ((41,36,34,38),'53D 58M'),
    ((39,43,46,39),'63M'), ((38,37,36,35),'62m 55D'),
    ((36,39,43,40),'60m'), ((41,43,44,45),'53D')]
middle_changes = [
    ((39,46),'63M'), ((39,41),'63M 53D'),
    ((38,41,45,42),'62m'), ((43,46,38,35),'55D'),
    ((36,43,48,38),'60m'), ((39,40,41,42),'63M 60D'),
    ((41,36,39,40),'53D'), ((41,43,44,45),'53D')]
head = jazz([
    '074 272/2 670 874 a73 b72 d70 e67',
    '270 472 670 874 a75 c72 e74',
    '070/2 674 874 a73 b72 d70 e72',
    '268 474 670 772 a70/3 e67',
    '267 472 670 767 873 972 a70/3 e77',
    '270 472 673/3 a71 c72 e70',
    '074 274/2 674 875 a79/3 e77',
    '077/3 475 677 870 a77 c74 e70'],head_changes)
reply = jazz([
    '074 272/2 669 874 a73 b72 d70 e72',
    '270 472 674 875 a74 c74 e78',
    '081 279 481 679 881 a79/3 e74',
    '277/3 674/3 a74 c72 d70 e67',
    '070/3 467 669 873 a72 c70 e74',
    '277 477 680/3 977 a71/3 e69',
    '070 272 473 677 879/3 c81 e82',
    '078 278 374 478 574 678 878/2 a77/4'],head_changes)
middle = jazz([
    '077 274/2 670 874 a70 c74 e70',
    '072 269 372/2 672/2 a70/2 e72',
    '272/2 669 872 a69 c72 e69',
    '071 274 371/2 674/2 a74/3',
    '075/3 672/3 c78/3',
    '279/4 879/3 c76 e79',
    '077/10 c75 e72',
    '069 272 475/2 877/2 b74 c72 e70'],middle_changes)
swing = swing_chart(head,reply,middle,reply[:6]+jazz([
    '075 277 479/3 877 a75 c72 e69',
    '070/5 665 867 a69 c70/2 e72'],head_changes[6:]))


# D minor. A small upper-neighbour turn opens into a held high A.
spark = [
    ('062 165 269 374 477 576 677 777/6 e72',38,'m'),
    ('074 277 376 577 876 c72',34,'M'),
    ('072 277 379 584 681 884 a79 b82 e81',41,'M'),
    ('079 677 774 877 a77 c76',36,'M'),
    ('077/2 376 477 677 774 979 a74 c69 d74 e72 f74',38,'m'),
    ('274 376 474 677 870 967 a70 c69 d70 e74',34,'M'),
    ('072 272 374 472 576 772 977 b76 c72 e69',36,'M'),
    ('076 272 374 576 879 976 a79 b72 c76',33,'D')]
soar = [
    ('074 274/3 679/1 874 b77/2 e81',38,'m'),
    ('079 384 682 881 a79 c77 e76',34,'M'),
    ('074 374 577 681/3 a77 b74 e74',41,'M'),
    ('077 279 481 682 879/7',36,'M'),
    ('074 269 370 474 570 669 972 a70 b72 c76 d72 e70 f72',34,'M'),
    ('079 173 272 373 479 573 672 877 a76 b74 c74 e72',33,'D'),
    ('074/3 481/3 886/3 c81 e86',34,'M'),
    ('084 282/3 681 879/5 e76',36,'M')]
release = [
    ('081 281/3 681 881 a81 c81/3',38,'m'),
    ('077 384 682 881 a84 c79 e77',34,'M'),
    ('076 272 579 679 879 b84',36,'M'),
    ('082 681 779 881 b76',41,'M'),
    ('074/2 377/2 681/3 a77 c79/3',38,'m'),
    ('084 382 581 681 881 c79 e77',41,'M'),
    ('074 270 374 681 879 a79 b77 e76',34,'M'),
    ('074 374 874 b74 d69 f65',33,'D')]
trance = dance('Trance',[spark,soar,release,spark[:4]+soar[:4]])


# Chromatic two-note seesaw from the keys, then the synth takes the reply.
tease = [
    ('076/1 271 470 671 870 a71 b70/2 e71',40,'m'),
    ('069 271 370/2 671 870 972 a71 c66 e66',35,'D'),
    ('271 470 671 870 a71 b70/2 e71',40,'m'),
    ('067/3 470 670/4 c69',36,'M'),
    ('071/1 271 470 671 870 a71 b70/2 e71',40,'m'),
    ('071/3 476 679 876 983 a84 c81 e84',43,'M'),
    ('283 483 679 879 a76 c79 e72',36,'M'),
    ('275 371 471 578 678 775/4 e71',35,'D')]
jab = [
    ('071 271 471 576 671 a72 c66 e69',40,'m'),
    ('071 271 471 567 671 969',43,'M'),
    ('271 471 671/3 a72 b69 c72 e71',45,'m'),
    ('271 467 571 671 972 a69/4',35,'D'),
    ('076 276 483 683/3 a84 c83 e83',40,'m'),
    ('082 279 483 679 878 a81 c81 e75',36,'M'),
    ('071 276 476 679 876 a79 c76 e79',36,'M'),
    ('478 875 c75',35,'D')]
trick = [
    ('272 476 676 a75 c72 e72',45,'m'),
    ('271 476 676 871 a71 c68/3',40,'M'),
    ('076 272 472/5 c75 e78',45,'m'),
    ('279 476 678 881 a79 c83 e83',40,'m'),
    ('281 484 681 872 a75 b78 c75 e81',45,'m'),
    ('279 483 687 883 a86 c83 e74',40,'m'),
    ('273 476 678 876 a82 c85 e85',42,'D'),
    ('078 278 483 684 883/4 e75',35,'D')]
wonky = dance('Weird Rx',[tease,jab,trick,tease[:4]+jab[4:]],odd=True)


# ---------------- write music project ----------------
SONGS=[rounds,cb,pulse,title,clear,over,ls,vitals,swing,trance,wonky]   # 7 = Vitals; fastvar.py adds 8 Pulse Rx, 9 Vitals Rx, 13..15 danger variants of 10..12
def project(name,songs,instr):
    L=[f'Project Version="4.5.3" TempoMode="FamiStudio" Name="{name}" Author="Carmelo Piccione" Copyright="2026 Carmelo Piccione"']+instr
    for k,s in enumerate(songs): L+=s.text(f'S{k}')
    return '\n'.join(L)+'\n'
open('med_school.txt','w').write(project('Med School',SONGS,INSTR))
# The legacy SFX generator below predates the four menu effects.
import sys
if "--music-only" in sys.argv:
    sys.exit(0)
# ---------------- SFX ----------------
SI=[]
SI+=inst('SfxRotate',env('Volume',[12,10,7,4,2,0]),env('DutyCycle',[1]),env('Arpeggio',[0,7,12,12]),env('Pitch',[0,-2,-4,-6,-8],extra=' Relative="True"'))   # rotate: rising two-step blip
SI+=inst('SfxCombo1',env('Volume',[13,11,9,7,5,3,1,0]),env('DutyCycle',[0]))   # P1 combo: thin bright lead
SI+=inst('SfxCombo2',env('Volume',[12,11,10,8,6,4,2,0]),env('DutyCycle',[2]),env('Pitch',[0,0,1,2,1,0,-1,-2],loop=2,extra=' Relative="True"'))   # P2 combo: rounder, wobbly
SI+=inst('SfxFallT',env('Volume',[15]),env('Pitch',[0,3,6,9,12,15],extra=' Relative="True"'))   # falling pieces: sliding triangle drop
SI+=inst('SfxFallN',env('Volume',[5,3,2,1,0]))
SI+=inst('SfxSpeed',env('Volume',[11,11,10,9,8,6,4,2,0]),env('DutyCycle',[1,1,2,2],loop=0),env('Pitch',[0,-3,-6,-9,-12,-15,-18,-21,-24],extra=' Relative="True"'))   # speed-up: rising whoop
SI+=inst('SfxMove',env('Volume',[10,5,2,0]))   # lateral move: 3-frame noise tick
SI+=inst('SfxLand',env('Volume',[12,8,5,2,0]),env('Arpeggio',[0,-2,-4]))
SI+=inst('SfxLandT',env('Volume',[15]),env('Pitch',[0,6,12,18],extra=' Relative="True"'))
SI+=inst('SfxClear',env('Volume',[12,11,10,9,8,7,6,5,4,3,2,1,0]),env('DutyCycle',[1]),env('Arpeggio',[0,4,7,12],loop=0))
SI+=inst('SfxVirus',env('Volume',[13,12,11,10,9,8,7,6,5,4,3,2,1,0]),env('DutyCycle',[2,2,1,1,0,0],loop=0),env('Pitch',[-6]*1,loop=0,extra=' Relative="True"'))
SI+=inst('SfxNoise',env('Volume',[8,6,4,2,1,0]))
def sfx(nm,chs):
    s=Song(nm,1)
    for c in ['Square1','Square2','Triangle','Noise']: s.bar(c,chs.get(c,[]))
    return s
SFX=[sfx('Rotate',{'Square1':[(0,'A5',2,'SfxRotate')]}),
     sfx('Land',{'Noise':[(0,'A#2',5,'SfxLand')],'Triangle':[(0,'A2',4,'SfxLandT')]}),
     sfx('Clear',{'Square1':[(0,'C5',4,'SfxClear'),(4,'E5',4,'SfxClear'),(8,'G5',8,'SfxClear')],'Noise':[(0,'D5',6,'SfxNoise')]}),
     sfx('Virus Clear',{'Square1':[(0,'G5',3,'SfxVirus'),(3,'C6',3,'SfxVirus'),(6,'E6',3,'SfxVirus'),(9,'G6',7,'SfxVirus')],'Noise':[(0,'C5',8,'SfxNoise'),(9,'C#5',6,'SfxNoise')]}),
     sfx('Move',{'Noise':[(0,'D#6',2,'SfxMove')]}),
     # combo ditties (original): P1 climbs a bright G-major figure and hops up; P2 sits a
     # fifth lower, bounces in a minor shape and lands on the low root
     sfx('Combo P1',{'Square2':[(0,'G5',2,'SfxCombo1'),(2,'D6',2,'SfxCombo1'),(4,'B5',2,'SfxCombo1'),(6,'G6',2,'SfxCombo1'),(8,'A6',2,'SfxCombo1'),(10,'D7',4,'SfxCombo1')],'Noise':[(0,'D#6',2,'SfxMove'),(10,'D#6',2,'SfxMove')]}),
     sfx('Combo P2',{'Square2':[(0,'C5',2,'SfxCombo2'),(2,'D#5',2,'SfxCombo2'),(4,'G4',2,'SfxCombo2'),(6,'A#4',2,'SfxCombo2'),(8,'G4',2,'SfxCombo2'),(10,'C4',4,'SfxCombo2')],'Noise':[(0,'A5',2,'SfxMove'),(10,'A5',2,'SfxMove')]}),
     # falling pieces (after clears/combos, and garbage landing in the bottle): three quick
     # sliding triangle steps down with a soft noise patter
     sfx('Fall',{'Triangle':[(0,'G4',1,'SfxFallT'),(1,'D4',1,'SfxFallT'),(2,'A3',2,'SfxFallT')],'Noise':[(0,'C5',1,'SfxFallN'),(1,'A#4',1,'SfxFallN'),(2,'G#4',2,'SfxFallN')]}),
     # drop speed increases: two rising pulse whoops, the second higher
     sfx('Speed Up',{'Square2':[(0,'C5',3,'SfxSpeed'),(3,'G5',4,'SfxSpeed')]})]
for s in SFX: s.nl=3
open('med_school_sfx.txt','w').write(project('Med School SFX',SFX,SI))
print('ok')
