# Shared layout constants for the v10 short (used by build.py and shots.py)
STREET_HALF = 5.0
FRONT = 12.0                 # house facades at |y| = 12 (front yards between y = 5 and 12)
MIA = (0.0, 12.0)            # her house: facade centre (x, y); facade faces -y, rooms inside y 12..21
MIA_W, MIA_D, MIA_H = 9.0, 9.0, 7.8
FLOOR2 = 3.9                 # upper floor level
WIN = (0.0, 12.0, 5.55)      # her bedroom window centre (in the facade)
WIN_W, WIN_H = 2.2, 1.7
YARD = {'snowman': (-2.3, 7.6), 'mia': (0.0, 7.6), 'theo': (2.3, 7.6)}
TREE = (-30.0, -16.0)        # town christmas tree (south side square)
HEAD = (0.0, 46.0, 24.0)     # giant head centre (default), face looks to -y
HS = 10.0                    # giant head size
LAMPS = [(-40, -6), (-20, 6), (-8, -6), (12, 6), (28, -6), (44, 6)]
ROOM_CAM = (2.6, 19.6, 6.3)  # camera spot at the back of her room
