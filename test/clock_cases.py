"""Save compatibility fixtures, independent of the ROM clock allocator.

Zero-based lesson mapped to name, winning route and absolute regular
clock offset in a slot. Mirror uses the same offsets plus $400.
Keep existing addresses stable when revising another board.
"""

REVISED = {
    1: (b"ROTATION & TUCKS", [(3,2,4)], 0x32A),
    2: (b"COLOR PAIRS", [(2,0),(2,2)], 0x32C),
    3: (b"HORIZONTAL CLEAR", [(3,2)], 0x32E),
    8: (b"NECK RESCUE", [(2,0)], 0x330),
    5: (b"JUNK CAPSULE PARK", [(0,0),(0,0)], 0x332),
    12: (b"UNDER THE LIP", [(3,0,4,13)], 0x334),
    13: (b"FAST RETURN", [(4,3,3)], 0x336),
    14: (b"CRITICAL NECK", [(2,2),(7,1)], 0x338),
    4: (b"VERTICAL DRILL", [(6,1)], 0x33A),
    6: (b"2X CHAIN REACTION", [(0,2)], 0x33C),
    80: (b"LEVEL FIRST", [(0,1),(0,0)], 0x33E),
    82: (b"SAVE THE GAP", [(2,1),(3,3),(5,3),(4,1)], 0x340),
    66: (b"DOUBLE DIVE", [(2,3,3,13),(4,0,3)], 0x342),
    33: (b"TWIN CROSSES", [(1,3),(4,0,3)], 0x344),
    83: (b"DELAYED FALL", [(1,1),(0,1)], 0x346),
    45: (b"LOW RELEASE", [(4,2,5)], 0x348),
    81: (b"DOUBLE BRIDGE", [(1,3,2),(2,1)], 0x34A),
    20: (b"TWIN TUCKS", [(3,3,4),(4,0,3,14)], 0x34C),
    32: (b"CROSS CUT", [(3,2,4,14)], 0x34E),
    42: (b"BUILD A BRIDGE", [(3,2),(0,1)], 0x350),
    48: (b"FIVE BEATS", [(0,1),(1,1),(5,0),(6,1),(0,2)], 0x352),
    49: (b"MIXED WARD", [(0,1),(1,2),(3,2),(4,2),(3,1)], 0x354),
    10: (b"BURIED RED", [(6,1),(6,1)], 0x356),
    16: (b"CLEAN SWEEP", [(3,2),(2,0)], 0x358),
    17: (b"DOUBLE SEND", [(4,0),(5,0)], 0x35A),
    21: (b"CHAIN RELAY", [(1,2),(5,2)], 0x35C),
    25: (b"TRIPLE OFFENSE", [(0,2),(3,2),(6,2)], 0x35E),
    18: (b"BEAT THE CLOCK", [(0,1),(7,1)], 0x360),
    26: (b"AFTERSHOCKS", [(0,0),(2,0),(6,0)], 0x362),
    9: (b"READ THE NEXT", [(1,0),(3,0)], 0x364),
    11: (b"VOLLEY CLEANUP", [(2,2),(2,0)], 0x366),
    15: (b"NIGHT SHIFT", [(0,1),(5,0),(1,0),(6,1)], 0x368),
    7: (b"BUILD A 3X COMBO", [(1,0),(5,0),(1,1)], 0x36A),
    40: (b"BREAK THE LINK", [(0,1)], 0x36C),
    41: (b"BRIDGE DROP", [(0,1)], 0x36E),
    44: (b"TWIN LEVERS", [(1,1),(6,3)], 0x370),
}
