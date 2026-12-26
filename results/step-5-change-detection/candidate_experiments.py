"""Run on Pi with the four input CSVs and a guided.json path argument."""
import csv,json,sys,math,statistics
from pathlib import Path
import chess

def read(name):
    return list(csv.DictReader(open(name)))
def save(name,rows):
    with open(name,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
guide=json.load(open(sys.argv[1]))
ranked=[]
for r in read('change_moves_scores.csv'):
    if r['region']!='whole':continue
    i=int(r['ply']); step=guide['steps'][i-1]
    board=chess.Board(step['before'])
    scores=[float(r[chess.square_name(k)]) for k in range(64)]
    candidates=[]
    for move in board.legal_moves:
        nxt=board.copy();nxt.push(move)
        changed=[k for k in range(64) if board.piece_at(k)!=nxt.piece_at(k)]
        # Cosine similarity to a binary expected-change vector.
        evidence=sum(scores[k] for k in changed)/math.sqrt(len(changed))
        candidates.append((evidence,move.uci()))
    candidates.sort(reverse=True)
    expected=step['uci']
    rank=next(j+1 for j,c in enumerate(candidates) if c[1]==expected)
    ranked.append(dict(ply=i,fit=r['fit'],rebuild=i==15,expected=expected,
                       predicted=candidates[0][1],rank=rank,
                       margin=candidates[0][0]-candidates[1][0],legal_count=len(candidates)))
save('legal_ranking.csv',ranked)
for fit in ['before','stable']:
    z=[r for r in ranked if r['fit']==fit and not r['rebuild']]
    print(fit,'correct',sum(r['rank']==1 for r in z),'/',len(z),
          'errors',[(r['ply'],r['expected'],r['predicted'],r['rank']) for r in z if r['rank']!=1],
          'rebuild',[(r['predicted'],r['rank']) for r in ranked if r['fit']==fit and r['rebuild']])
moves=[r for r in read('change_moves.csv') if r['fit']=='before' and r['region']=='whole' and r['ply']!='15']
visibility=read('readability_scores.csv')
edge=[r for r in read('edge_band_scores.csv') if r['policy']=='locked']
assert len(visibility)==len(edge)
hands=[e for v,e in zip(visibility,edge) if v['label']=='obstructed' and e['still']=='1']
readable=[e for v,e in zip(visibility,edge) if v['label']=='readable' and e['still']=='1']
sweep=[]
for limit in [4,8,12,16,20,24,32]:
    row=dict(limit=limit,moves_deferred=sum(int(r['nflags'])>limit for r in moves),
             move_total=len(moves),hands_deferred=sum(int(r['flags'])>limit for r in hands),
             hand_total=len(hands),readable_deferred=sum(int(r['flags'])>limit for r in readable),
             readable_total=len(readable))
    sweep.append(row);print(row)
save('flag_count_sweep.csv',sweep)
workload=[]
for name,group,key in [('all_move_endpoints',moves,'nflags'),
                        ('accepted_move_endpoints',[r for r in moves if r['accepted']=='True'],'nflags'),
                        ('still_obstructed_frames',hands,'flags'),('still_readable_frames',readable,'flags')]:
    counts=sorted(int(r[key]) for r in group)
    row=dict(group=name,observations=len(counts),candidate_crops=sum(counts),
             full_board_crops=64*len(counts),median=statistics.median(counts),maximum=max(counts),
             reduction_percent=100*(1-sum(counts)/(64*len(counts))))
    workload.append(row);print(row)
save('candidate_workload.csv',workload)
