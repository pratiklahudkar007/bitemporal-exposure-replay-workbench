"""Synthetic risk-decision replay: effective date and system-knowledge date are different."""
import sqlite3,random,json
from dataclasses import dataclass,asdict
from functools import lru_cache
from collections import Counter
from contextlib import closing
from datetime import date,timedelta
START=date(2026,1,1)
FINAL=100
KINDS=('EXPOSURE','LIMIT')
SEED=5229

@dataclass(frozen=True)
class Revision:
    id:str
    account:str
    kind:str
    effective:int
    recorded:int
    sequence:int
    value:int
    reason:str

def fixture(seed=SEED,n=180):
    r=random.Random(seed);rows=[];accounts=[]
    for i in range(n):
        acc=f'AC-{i+1:03}';accounts.append(dict(id=acc,desk=['Trade','Corporate','Retail'][i%3]))
        limit=r.randint(70,220)*1000;exposure=int(limit*r.uniform(.58,1.24))
        for kind,base in [('EXPOSURE',exposure),('LIMIT',limit)]:
            for j,e in enumerate([0,20,40,60,80]):
                value=max(0,base+int(base*r.uniform(-.26,.26))) if j else base
                # Some first versions arrive late; initial coverage is not assumed.
                arrival=e+r.choices([0,1,3,9,17],[.45,.20,.18,.12,.05])[0]
                rows.append(Revision(f'{acc}-{kind}-{e:02}-01',acc,kind,e,arrival,1,value,'FIRST_OBSERVATION'))
                if r.random()<.28:
                    later=arrival+r.randint(2,18)
                    corrected=max(0,value+int(base*r.uniform(-.25,.25)))
                    rows.append(Revision(f'{acc}-{kind}-{e:02}-02',acc,kind,e,later,2,corrected,'LATE_SOURCE_CORRECTION'))
    return accounts,rows

def connection(revisions):
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.executescript('''CREATE TABLE revisions(id TEXT PRIMARY KEY,account TEXT NOT NULL,kind TEXT NOT NULL CHECK(kind IN ('EXPOSURE','LIMIT')),
      effective INTEGER NOT NULL,recorded INTEGER NOT NULL,sequence INTEGER NOT NULL,value INTEGER NOT NULL CHECK(value>=0),
      reason TEXT NOT NULL,UNIQUE(account,kind,effective,recorded,sequence));
      CREATE INDEX by_time ON revisions(account,kind,effective DESC,recorded DESC,sequence DESC);''')
    c.executemany('INSERT INTO revisions VALUES(?,?,?,?,?,?,?,?)',[(r.id,r.account,r.kind,r.effective,r.recorded,r.sequence,r.value,r.reason) for r in revisions])
    return c

def selected(c,effective,knowledge):
    """Latest known revision of latest eligible effective state for each pair."""
    return { (r['account'],r['kind']):dict(r) for r in c.execute('''
       WITH eligible AS (
         SELECT *,ROW_NUMBER() OVER(PARTITION BY account,kind ORDER BY effective DESC,recorded DESC,sequence DESC) AS rank
         FROM revisions WHERE effective<=? AND recorded<=?
       ) SELECT id,account,kind,effective,recorded,sequence,value,reason FROM eligible WHERE rank=1
       ''',(effective,knowledge))}

def python_oracle(revisions,effective,knowledge):
    found={}
    for r in revisions:
        if r.effective>effective or r.recorded>knowledge:continue
        key=(r.account,r.kind)
        prev=found.get(key)
        if prev is None or (r.effective,r.recorded,r.sequence)>(prev.effective,prev.recorded,prev.sequence):found[key]=r
    return {k:asdict(v) for k,v in found.items()}

def decision(exposure,limit):
    if exposure is None or limit is None:return 'INCOMPLETE'
    return 'REVIEW_BREACH' if exposure['value']>limit['value'] else 'WITHIN_LIMIT'

def state(index,account):
    e=index.get((account,'EXPOSURE'));l=index.get((account,'LIMIT'))
    status=decision(e,l)
    return dict(exposure=e,limit=l,status=status,headroom=l['value']-e['value'] if e is not None and l is not None else None)

def compare(accounts,revisions,effective,knowledge,restated=FINAL):
    if not 0<=effective<=knowledge<=restated<=FINAL:raise ValueError('Require 0 <= effective <= knowledge <= restated <= 100')
    with closing(connection(revisions)) as c:
        as_known=selected(c,effective,knowledge)
        corrected=selected(c,effective,restated)
        # Comparator intentionally wrong for history: uses latest effective date too.
        latest=selected(c,restated,restated)
    output=[]
    for a in accounts:
        k=a['id'];original=state(as_known,k);after=state(corrected,k);overwrite=state(latest,k)
        changed=original['status']!=after['status']
        future_as_known=sum(bool(after[t] and after[t]['recorded']>knowledge) for t in ('exposure','limit'))
        latest_future_effective=sum(bool(overwrite[t] and overwrite[t]['effective']>effective) for t in ('exposure','limit'))
        delta=None if original['headroom'] is None or after['headroom'] is None else after['headroom']-original['headroom']
        output.append(dict(**a,effective=effective,knowledge=knowledge,restated=restated,
           original=original,restated_state=after,overwrite=overwrite,
           state_changed=changed,restated_future_records=future_as_known,overwrite_future_effective=latest_future_effective,
           headroom_delta=delta))
    return output

def stats(rows):
    a=Counter(r['original']['status'] for r in rows);b=Counter(r['restated_state']['status'] for r in rows);c=Counter(r['overwrite']['status'] for r in rows)
    transitions=Counter((r['original']['status'],r['restated_state']['status']) for r in rows)
    deltas=[r['headroom_delta'] for r in rows if r['headroom_delta'] is not None]
    return dict(accounts=len(rows),as_known=dict(a),restated=dict(b),latest_overwrite=dict(c),
      restated_status_changes=sum(r['state_changed'] for r in rows),
      overwrite_status_changes=sum(r['original']['status']!=r['overwrite']['status'] for r in rows),
      restated_future_record_accounts=sum(r['restated_future_records']>0 for r in rows),
      overwrite_future_effective_accounts=sum(r['overwrite_future_effective']>0 for r in rows),
      state_transitions=[dict(before=k[0],after=k[1],count=v) for k,v in sorted(transitions.items())],
      complete_both=len(deltas),headroom_change_accounts=sum(x!=0 for x in deltas),
      signed_headroom_change=sum(deltas),absolute_headroom_change=sum(abs(x) for x in deltas))

ACCOUNTS,REVISIONS=fixture()
@lru_cache(maxsize=128)
def snapshot(effective,knowledge,restated=FINAL):
    return compare(ACCOUNTS,REVISIONS,effective,knowledge,restated)

def benchmark():
    dates=[10,25,45,65,85]
    by_day=[]
    for day in dates:
        s=stats(snapshot(day,day));by_day.append(dict(day=day,**s))
    return dict(seed=SEED,accounts=len(ACCOUNTS),revisions=len(REVISIONS),default_day=45,final=FINAL,default=stats(snapshot(45,45)),by_day=by_day)
def display_day(day):return (START+timedelta(days=day)).isoformat()
if __name__=='__main__':print(json.dumps(benchmark(),indent=2))
