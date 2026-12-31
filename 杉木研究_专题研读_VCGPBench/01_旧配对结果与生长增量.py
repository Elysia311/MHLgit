"""仅读取原始观测和历史输出，核对每个已配对树次的增量偏差。"""
from pathlib import Path
from hashlib import sha256
from decimal import Decimal
from datetime import date
import json
import openpyxl

root = Path(__file__).resolve().parents[1]
f = next((root/'杉木研究_首轮调查'/'01_杉木数据').glob('2007*.xlsx'))
b = root/'杉木研究_第二轮文献与技术验证'/'05_对照实验'/'遮号核验.json'
log = json.loads(b.read_text(encoding='utf8'))
assert sha256(f.read_bytes()).hexdigest() == log['sha256']
wb = openpyxl.load_workbook(f,read_only=True,data_only=True)
rows = [None]+list(wb.worksheets[0].values)
wb.close()
records = log['audit_previous_rows_seed0']
assert len(records)==len({r[2] for r in records})==log['N']
def day(row):
    return date(*map(int,row[1:4]))
def change(now,prev,j):
    return Decimal(str(now[j]))-Decimal(str(prev[j]))
print('输入 SHA256', log['sha256'], sha256(b.read_bytes()).hexdigest())
print('总树次', len(records))
gaps=set()
for k in range(4,9):
    wrong=0
    err=[[],[]]
    for r in records:
        y,q,t,ref=r[:4]
        now,true,pick=[rows[i] for i in (t,ref,r[k])]
        assert day(now).year==y and day(true).year==day(pick).year==y-1
        assert all(int(a[7])==q and a[4]==now[4] for a in (now,true,pick))
        assert now[8]==true[8] and (now[8]==pick[8])==(r[k]==ref)
        gaps.add((day(now)-day(true)).days)
        wrong+=int(r[k]!=ref)
        for j in (11,12):
            err[j-11].append(abs(change(now,pick,j)-change(now,true,j)))
    assert len(records)-wrong == log['sum_by_seed'][0][k-4]
    print(log['audit_columns'][k], '错认树次',wrong)
    for tag,e in zip(('胸径cm','树高m'),err):
        print(tag,'增量不同树次',sum(x!=0 for x in e),'最大绝对差',max(e),'绝对差之和',sum(e))
print('相邻期表载间隔天数',sorted(gaps))
for i in (1039,1041):
    r=next(r for r in records if r[2]==i)
    print('行号与参考/标准化/随机森林联合分配',i,r[3],r[6],r[8])
    for prev in (r[3],r[6]):
        print('胸径与树高增量',*(change(rows[i],rows[prev],j) for j in (11,12)))

# 质控表仅作事后解释，以同一树号与年份跨表定位，不用行序连接。
wb = openpyxl.load_workbook(f,read_only=True,data_only=True)
raw=rows[1995]
for sheet in wb.worksheets[:2]:
    print(sheet.title)
    for i,r in enumerate(sheet.values,1):
        if i>1 and r[4]==raw[4] and int(r[7])==int(raw[7]) and r[8]==raw[8] and 2015<=int(r[1])<=2017:
            print(i,r[1],r[11],r[12])
wb.close()
r=next(r for r in records if r[2]==2200)
print('当期、原编号参照与逐行最近上期行号',r[2:5])
for prev in (r[3],r[4]):
    print(prev,'胸径和树高',rows[prev][11:13],'树高增量',change(rows[r[2]],rows[prev],12))

