"""按年度遮盖树号，前一年同样方为候选。树号只用于生成历史标签、核验与追溯。"""
from pathlib import Path
from hashlib import sha256
import openpyxl, numpy as np, scipy, sklearn, json
from scipy.optimize import linear_sum_assignment
from sklearn.ensemble import RandomForestClassifier
base=Path(__file__).resolve().parent
src=next((base.parents[1]/'杉木研究_首轮调查'/'01_杉木数据').glob('2007-2020*.xlsx'))
digest=sha256(src.read_bytes()).hexdigest()
assert digest=='a117bb5c8e9a8e0f6b4a4f7be7bcb27d04e3107a581bdff0e37b9da042e5e532'
w=openpyxl.load_workbook(src,read_only=True,data_only=True)
data={}
for line,r in enumerate(w.worksheets[0].iter_rows(min_row=2,values_only=True),2):
 y,q,i=int(r[1]),int(r[7]),str(r[8]).strip()
 d=data.setdefault((y,q),{})
 assert i not in d
 d[i]=(np.array([r[11],r[12]],dtype=float),line)
w.close()
def pairs(y,q,seed):
 prev=data[y-1,q]
 now=data[y,q]
 rng=np.random.default_rng(seed+q*10000+y*100)
 tags=rng.permutation(sorted(now))
 candidates=rng.permutation(sorted(prev))
 assert set(tags)<=set(candidates)
 a=np.array([now[i][0] for i in tags])
 b=np.array([prev[i][0] for i in candidates])
 dif=a[:,None,:]-b[None,:,:]
 label=tags[:,None]==candidates[None,:]
 features=np.concatenate([dif,np.abs(dif),np.broadcast_to(b,dif.shape)],axis=2)
 return tags,candidates,label,features
names=['逐行原单位最近','原单位一对一','标准化一对一','随机森林逐行','随机森林一对一']
result={'sha256':digest,'versions':[openpyxl.__version__,np.__version__,scipy.__version__,sklearn.__version__],
        'methods':names,'year':[]}
audit=[]
reviews=[]
missing=[]
history=[]
for year in range(2008,2021):
 for q in range(1,26):
  a,b,l,x=pairs(year,q,0)
  history.append((year,x.reshape(-1,6),l.flatten()))
 if year<2012:continue
 x=np.concatenate([z for y,z,_ in history if y<year])
 label=np.concatenate([z for y,_,z in history if y<year])
 scale=x[label,:2].std(0,ddof=1)
 mu=x[label,:2].mean(0)
 rf=RandomForestClassifier(n_estimators=120,min_samples_leaf=6,random_state=29,n_jobs=1).fit(x,label)
 grids=[pairs(year,q,0) for q in range(1,26)]
 pred=rf.predict_proba(np.concatenate([g[3].reshape(-1,6) for g in grids]))[:,1]
 runs=[]
 for seed in range(10):
  total=np.zeros(5,dtype=int); n=0;offset=0
  for q,(tags,candidates,test,features) in enumerate(grids,1):
   m=test.size
   proba=pred[offset:offset+m].reshape(test.shape);offset+=m
   simple=features[:,:,2:4].sum(2)
   standard=np.abs((features[:,:,:2]-mu)/scale).sum(2)
   # 打乱行列，避免同序造成平局偏差
   rng=np.random.default_rng(year*10000+q*100+seed)
   row=rng.permutation(len(tags));col=rng.permutation(len(candidates))
   choices=[]
   for j,cost in enumerate([simple,simple,standard,-proba,-proba]):
    sub=cost[row][:,col]
    perm=sub.argmin(1) if j in (0,3) else linear_sum_assignment(sub)[1]
    a=col[perm][row.argsort()]
    choices.append(a)
    total[j]+=int(test[np.arange(len(tags)),a].sum())
   n+=len(tags)
   # 删除一条上年真候选，加入一个空位，已知恰有一株无匹配。两种方法共用打乱次序
   for victim in (range(len(tags)) if seed==0 else []):
    drop=np.flatnonzero(test[victim])[0]
    keep=[c for c in col if c!=drop]
    miss=[year,q,seed,int(data[year,q][tags[victim]][1]),len(tags)]
    for cost in (standard,-proba):
     # 真实样方有退出个体，候选可更多。空位代价严格小于全部真实代价，强制恰用一次。
     aug=np.column_stack([cost[row][:,keep],np.full(len(row),cost.min()-1.)])
     pick=linear_sum_assignment(aug)[1]
     null_row=int(row[np.flatnonzero(pick==len(keep))[0]])
     ok=sum(int(test[u,keep[v]]) for u,v in zip(row,pick) if v!=len(keep))
     miss.extend([int(null_row==victim),ok,data[year,q][tags[null_row]][1]])
    missing.append(miss)
   if len(tags)>0:
    for t,tag in enumerate(tags):
     assigned=choices[2][t]
     if len(candidates)<2:continue
     chosenCost=standard[t,assigned]
     other=standard.copy()
     other[t,assigned]=np.inf
     alt=linear_sum_assignment(other)
     gap=other[alt].sum()-standard[np.arange(len(tags)),choices[2]].sum()
     reviews.append(dict(seed=seed,year=year,quadrat=q,current=data[year,q][tag][1],
        assigned=data[year-1,q][candidates[assigned]][1],reference=data[year-1,q][tag][1],
        wrong=int(not test[t,assigned]),distance=float(chosenCost),
        neg_gap=float(-round(gap,8)),ai=float(-proba[t,assigned]),
        disagreement=int(choices[4][t]!=assigned)))
   if seed==0:
    for t,tag in enumerate(tags):
     audit.append([year,q,data[year,q][tag][1],data[year-1,q][tag][1],
                   *[data[year-1,q][candidates[c[t]]][1] for c in choices]])
  runs.append(total.tolist())
 result['year'].append(dict(year=year,n=n,runs=runs))
 print(year,n,np.mean(runs,axis=0))
totals=np.sum([r['runs'] for r in result['year']],axis=0)
result['sum_by_seed']=totals.tolist()
result['mean_correct']=totals.mean(0).tolist()
result['N']=len(audit)
print('N',len(audit),'mean',totals.mean(0),'range',totals.min(0),totals.max(0))
result['audit_columns']=['year','quadrat','L1 current row','L1 previous reference row']+names
result['audit_previous_rows_seed0']=audit
(base/'遮号核验.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
primary=[d for d in reviews if d['seed']==0]
print('reviewable',len(primary),'wrong',sum(d['wrong'] for d in primary))
for yr in range(2012,2021):
 r=[d for d in primary if d['year']==yr]
 bad=np.array([d['wrong'] for d in r])
 ans=[]
 for key in ['distance','neg_gap','ai','disagreement']:
  s=np.array([d[key] for d in r])
  k=int(np.ceil(len(s)*.1))
  cut=np.sort(s)[-k]
  ans.append(float(bad[s>cut].sum()+bad[s==cut].mean()*(k-(s>cut).sum())))
 print(yr,len(r),bad.sum(),ans)
(base/'匹配回查.json').write_text(json.dumps(primary,ensure_ascii=False,indent=1,allow_nan=False),encoding='utf8')
checks={}
for f in [.05,.10,.20]:
 checks[str(f)]=[]
 for seed in range(10):
  acc=np.zeros(7)
  for yr in range(2012,2021):
   r=[d for d in reviews if d['year']==yr and d['seed']==seed]
   bad=np.array([d['wrong'] for d in r])
   k=int(np.ceil(len(r)*f))
   a=[k,bad.sum(),k*bad.mean()]
   for key in ['distance','neg_gap','ai','disagreement']:
    s=np.array([d[key] for d in r])
    cut=np.sort(s)[-k]
    a.append(float(bad[s>cut].sum()+bad[s==cut].mean()*(k-(s>cut).sum())))
   acc+=a
  checks[str(f)].append(acc.tolist())
 print(f,'budget, wrong, random, distance, gap, AI, disagree',np.mean(checks[str(f)],axis=0))
(base/'匹配敏感性.json').write_text(json.dumps(checks,allow_nan=False,indent=1),encoding='utf8')
print('missing: trials, correct null/paired simple, AI',len(missing),np.sum(missing,axis=0)[[5,6,8,9]])
(base/'缺候选压力测试.json').write_text(json.dumps(missing,allow_nan=False),encoding='utf8')
