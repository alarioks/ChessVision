"""Auxiliary Pi replay2.py; outputs resized_scores.csv in the working directory.
Not used for the headline Step 5.10 results. See live_integration.md.
"""
from pathlib import Path
import csv,json,sys,cv2,numpy as np
from chessvision.board import detect_markers,compute_homography
from chessvision.squares import warp,all_squares
from chessvision.change import StillnessDetector,EdgeBand,fit_lighting,correct_lighting,lighting_ok,changed_squares,change_scores
cv2.setNumThreads(2)
p=Path.home()/'ChessVision/data/experiments'/'edge-band-20261224-194856'
rows=list(csv.DictReader(open(p/'frames.csv')))
first=cv2.imread(str(p/min(rows,key=lambda r:abs(float(r['seconds'])-2))['file']))
def markers2(im):
 return {k:(v+.5)/2-.5 for k,v in detect_markers(cv2.resize(im,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)).items()}
H0,_=compute_homography(markers2(first))
initial=all_squares(warp(first,H0))
empty=[]
for rank,line in enumerate('6k1/r1Nn1ppp/nq1B2b1/4p3/4P1P1/Q2P1N1P/5P2/2R3K1'.split('/')[::-1]):
 file=0
 for ch in line:
  n=int(ch) if ch.isdigit() else 1
  if ch.isdigit():empty.extend(range(8*rank+file,8*rank+file+n))
  file+=n
# Two policies expose whether marker visibility or the band supplies protection.
with open('resized_scores.csv','w',1) as out:
 w=csv.writer(out);w.writerow('seconds policy markers still motion band_score arm clear flags lighting_ok learned'.split())
 models={key:(StillnessDetector(),EdgeBand(H0,first)) for key in ['resized_markers']}
 def stream():
  import time
  with (p/'frames.csv').open() as fp:
   reader=csv.DictReader(fp)
   while True:
    r=next(reader,None)
    if r:yield r
    elif (p/'STOP').exists():break
    else:time.sleep(.1)
 for i,r in enumerate(stream()):
  frame=cv2.imread(str(p/r['file']));markers=markers2(frame);t=max(0,float(r['seconds']))
  for key,(motion,band) in models.items():
   ok=len(markers)==4 or key=='locked'
   h=compute_homography(markers)[0] if key=='resized_markers' and ok else H0
   board=warp(frame,h) if ok else None
   m=motion.update(board,t)
   flags=None;light=None
   if m.still:
    sq=all_squares(board);a,b,e=fit_lighting(initial,sq,empty);s=change_scores(initial,correct_lighting(sq,a,b),'whole')
    light=lighting_ok(e,s,empty);flags=len(changed_squares(s,empty))
   prev=band.reference
   sample=band.update(frame,t,still=m.still,square_changed=(flags>0) if light else None)
   w.writerow([t,key,len(markers),int(m.still),m.motion,sample.score,int(sample.arm_present),int(sample.clear),flags,light,int(prev is not band.reference)])

