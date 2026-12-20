cd "$(dirname "$0")" && python3 - <<'P'
h=open('build_head.txt').read(); m=open('build_mats.txt').read(); t=open('build_town.txt').read(); g=open('build_giant.txt').read()
open('build.py','w').write(h.replace('#@@MATERIALS@@', m)+'\n'+t+'\n'+g)
P
