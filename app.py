import csv,io,json
from pathlib import Path
from typing import Literal
from dataclasses import asdict
from fastapi import FastAPI,Query,HTTPException
from fastapi.responses import FileResponse,StreamingResponse
from replay import snapshot,stats,REVISIONS,ACCOUNTS,display_day
ROOT=Path(__file__).resolve().parent
app=FastAPI(title='Bitemporal Exposure Replay Workbench')
@app.get('/')
def home():return FileResponse(ROOT/'index.html')
@app.get('/style.css')
def css():return FileResponse(ROOT/'style.css',media_type='text/css')
@app.get('/ui.js')
def js():return FileResponse(ROOT/'ui.js',media_type='text/javascript')
def safe(day,known,restated):
    try:return snapshot(day,known,restated)
    except ValueError as e:raise HTTPException(422,str(e))
@app.get('/api/summary')
def summary(day:int=45,known:int=45,restated:int=100):
    return dict(**stats(safe(day,known,restated)),dates={'effective':display_day(day),'knowledge':display_day(known),'restated':display_day(restated)})
Filter=Literal['ALL','CHANGED','FUTURE_KNOWLEDGE','INCOMPLETE']
def filter_rows(day,known,restated,filter,desk):
    rows=safe(day,known,restated)
    return [r for r in rows if (not desk or r['desk']==desk) and (filter=='ALL' or filter=='CHANGED' and r['state_changed'] or filter=='FUTURE_KNOWLEDGE' and r['restated_future_records']>0 or filter=='INCOMPLETE' and r['original']['status']=='INCOMPLETE')]
@app.get('/api/queue')
def queue(day:int=45,known:int=45,restated:int=100,filter:Filter='ALL',desk:str=Query('',max_length=20),offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=100)):
    rows=filter_rows(day,known,restated,filter,desk);return {'total':len(rows),'rows':rows[offset:offset+limit]}
@app.get('/api/account/{id}')
def detail(id:str,day:int=45,known:int=45,restated:int=100):
    r=next((r for r in safe(day,known,restated) if r['id']==id),None)
    if r is None:raise HTTPException(404,'Unknown fictional account')
    # Historical and later timeline up to restatement cutoff; later recorded events
    # beyond cutoff are not leaked into the selected evidence view.
    hist=[dict(**asdict(v),effective_date=display_day(v.effective),recorded_date=display_day(v.recorded),visible_as_known=v.effective<=day and v.recorded<=known,eligible_restated=v.effective<=day and v.recorded<=restated) for v in REVISIONS if v.account==id and v.recorded<=restated]
    return dict(row=r,history=sorted(hist,key=lambda v:(v['kind'],v['effective'],v['recorded'],v['sequence'])))
@app.get('/api/export')
def export(day:int=45,known:int=45,restated:int=100,filter:Filter='ALL',desk:str=Query('',max_length=20)):
    rows=filter_rows(day,known,restated,filter,desk);s=io.StringIO();w=csv.writer(s)
    w.writerow(['account','desk','effective_day','knowledge_day','restatement_day','as_known_status','restated_status','latest_overwrite_status','as_known_headroom','restated_headroom','delta','as_known_exposure_id','as_known_limit_id','restated_exposure_id','restated_limit_id'])
    for r in rows:
        a,b,c=r['original'],r['restated_state'],r['overwrite']
        w.writerow([r['id'],r['desk'],day,known,restated,a['status'],b['status'],c['status'],a['headroom'],b['headroom'],r['headroom_delta'],*[x[k]['id'] if x[k] else '' for x in (a,b) for k in ('exposure','limit')]])
    return StreamingResponse(iter([s.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=synthetic-risk-replay.csv'})
@app.get('/api/benchmark')
def bench():return json.loads((ROOT/'benchmark_results.json').read_text())
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8024)
