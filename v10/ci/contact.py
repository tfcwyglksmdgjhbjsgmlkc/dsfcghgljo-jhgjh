"""Contact sheet: one frame per second, 9 across. usage: python3 contact.py POST_DIR FPS OUT.jpg"""
import sys, glob
from PIL import Image
d, fps, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
fs = sorted(glob.glob(f'{d}/*.jpg')); pick = fs[::max(1, int(round(fps)))]
cols = 9; rows = (len(pick) + cols - 1) // cols; tw, th = 180, 320
sheet = Image.new('RGB', (cols * tw, rows * th), (20, 20, 20))
for i, f in enumerate(pick):
    sheet.paste(Image.open(f).convert('RGB').resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
sheet.save(out, quality=88); print('contact sheet', len(pick), 'frames')
