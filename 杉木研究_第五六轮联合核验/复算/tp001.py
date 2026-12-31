"""TP001 v13 file-level replication. Run with Python 3.10+ and directory of official CSV files and TP001_6.xml."""
from pathlib import Path
import sys, csv, hashlib, collections, xml.etree.ElementTree as et
src=Path(sys.argv[1])
def raw(n):
    file=src/f'TP0010{n}_v13.csv'
    root=et.parse(src/'TP001_6.xml')
    expected=next(t.findtext('authentication') for t in root.iter('physical') if t.findtext('objectName')==file.name)
    actual=hashlib.md5(file.read_bytes()).hexdigest()
    print(file.name, 'EML MD5',expected,'actual',actual)
    if actual!=expected: raise ValueError('Version mismatch')
    with file.open('r',encoding='utf-8-sig',newline='') as stream:
        for line,x in enumerate(csv.DictReader(stream),2):
            if None in x or None in x.values():
                print('isolated malformed row',n,line)
                continue
            yield line,x
master={}
for _,x in raw(1):
    assert x['TREEID'] not in master
    master[x['TREEID']]=(x['PLOTID'],x['SPECIES'],x['TAG_HISTORY'])
print('master,plots',len(master),len(set(x[0] for x in master.values())))
obs=collections.defaultdict(dict)
schedule=collections.defaultdict(set)
status=collections.Counter()
tags=collections.defaultdict(set)
for n,x in raw(2):
    t,y=x['TREEID'],int(x['YEAR'])
    status[x['TREE_STATUS'],x['DBH_CODE']]+=1
    if x['TAG'].strip():tags[t].add(x['TAG'].strip())
    if t not in master:
        print('excluded: no clean master',n)
        continue
    schedule[master[t][0]].add(y)
    if y in obs[t]:
        print('isolated duplicate year pair',obs[t][y][2],n)
        obs[t][y]=(False,'',n)
        continue
    obs[t][y]=(x['TREE_STATUS'] in ('1','2') and x['DBH_CODE']=='G' and float(x['DBH'] or '0')>0,x['TAG'].strip(),n)
print('rows,trees,raw TAG distinct>1',sum(status.values()),len(tags),sum(len(v)>1 for v in tags.values()))
print('status-code',status)
# Plot-year is inferred from rows of any status. Not a certified survey calendar.
prior={}
for plot,dates in schedule.items():
    ys=sorted(dates)
    for i,y in enumerate(ys):
        prior[plot,y]=ys[max(0,i-3):i][::-1]
c=collections.Counter()
trees=set()
examples=[]
by_plot=collections.defaultdict(list)
for t,r in obs.items():
    plot,sp,_=master[t]
    for y,(good,tag,n) in r.items():
        if good:by_plot[plot,sp,y].append(t)
ids=set()
history_ids=set()
multi_history_ids=set()
for t,r in obs.items():
    plot,sp,hist=master[t]
    for y,(good,tag,n) in r.items():
        if not good: continue
        c['eligible']+=1
        trees.add(t)
        prev=prior[plot,y]
        if not prev:continue
        c['targets']+=1
        candidates=by_plot.get((plot,sp,prev[0]),[])
        if not candidates:c['zero_candidates']+=1
        if prev[0] not in r:
            c['no_previous_row']+=1
            continue
        if not r[prev[0]][0]:
            c['previous_filtered']+=1
            continue
        c['paired']+=1
        ids.add(t)
        if len(candidates)>1:c['multiple_candidates']+=1
        for k in [2,3]:
            if len(prev)>=k and all(j in r and r[j][0] for j in prev[:k]):
                c['prior_increments_'+str(k-1)]+=1
                if k==3:
                    history_ids.add(t)
                    if len(candidates)>1:
                        c['two_increments_multiple_candidates']+=1
                        multi_history_ids.add(t)
                        if all(all(j in obs[u] and obs[u][j][0] for j in prev) for u in candidates):
                            c['all_candidates_two_increments_multi']+=1
        _,old,oldrow=r[prev[0]]
        if old and tag and old!=tag:
            c['paired_tag_changed']+=1
            if hist.strip(): c['paired_tag_changed_with_history']+=1
            if len(examples)<4:examples.append((oldrow,n,prev[0],y,old,tag,hist[:90]))
assert c['targets']==c['paired']+c['no_previous_row']+c['previous_filtered']
print('eligible_tree_ids',len(trees),c)
print('unique TREEID: paired, two prior increments, two prior increments plus multiple candidates',len(ids),len(history_ids),len(multi_history_ids))
print('illustrative CSV line pairs, years, tags and history',examples)
