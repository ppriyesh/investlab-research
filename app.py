import os,json,secrets,sqlite3,re
from pathlib import Path
import requests
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import HTMLResponse,JSONResponse,Response,RedirectResponse
from analysis import analyse
from research_analytics import install, eligible_records, is_demo
app=FastAPI(); ROOT=Path(__file__).parent

def local():return os.getenv('INVESTLAB_LOCAL')=='1' and not os.getenv('VERCEL')
def db(method, payload=None):
    if local():
        with sqlite3.connect(ROOT/'local.sqlite') as c:
            c.execute('create table if not exists responses (id text primary key, payload text)')
            if method=='POST':c.execute('insert or ignore into responses values (?,?)',(payload['respondent_id'],json.dumps(payload)));return
            return [json.loads(r[0]) for r in c.execute('select payload from responses')]
    url=os.environ['SUPABASE_URL'].rstrip('/')+'/rest/v1/investlab_responses';key=os.environ['SUPABASE_SECRET_KEY'];h={'apikey':key}
    if key.startswith('ey'):h['Authorization']='Bearer '+key
    if method=='POST':
        r=requests.post(url,headers={**h,'Prefer':'resolution=ignore-duplicates,return=minimal'},json={'respondent_id':payload['respondent_id'],'payload':payload},timeout=20);r.raise_for_status();return
    rows=[];offset=0
    while True:
        r=requests.get(url,headers=h,params={'select':'payload','order':'respondent_id','limit':500,'offset':offset},timeout=20);r.raise_for_status();batch=r.json();rows.extend(x['payload'] for x in batch)
        if not batch:break
        offset+=len(batch)
    return rows

def auth(req):
    expected=os.getenv('ADMIN_TOKEN','');actual=req.headers.get('Authorization','').removeprefix('Bearer ')
    if not expected or not secrets.compare_digest(expected,actual):raise HTTPException(401,'Invalid researcher token')

@app.get('/')
def survey():return HTMLResponse((ROOT/'survey.html').read_text())
@app.get('/research', include_in_schema=False)
@app.get('/research/analytics', include_in_schema=False)
def dashboard_redirect():return RedirectResponse('/research/analysis',status_code=308,headers={'Cache-Control':'no-store'})
@app.post('/api/submit')
async def submit(req:Request):
    raw=await req.body()
    if len(raw)>700000:raise HTTPException(413,'Response too large')
    try:
        p=json.loads(raw)
        if is_demo(p):raise ValueError('Test records are not accepted')
        assert p['schema_version']=='2.0' and p['completed'] is True and p['consented'] is True
        assert re.fullmatch(r'[a-zA-Z0-9-]{12,80}',p['respondent_id']);assert len(p['design'])==len(p['choices'])==10
        assert p['intervention']['group'] in ('generic','transparent') and 0<=p['intervention']['fund_b_pct']<=100
        assert all(c['choice'] in ('Fund A','Fund B','Neither') for c in p['choices'])
        from analysis import frames
        frames([p])
    except Exception:raise HTTPException(400,'Invalid survey response')
    try:db('POST',p)
    except Exception:raise HTTPException(503,'Database unavailable; retry')
    return {'saved':True}
@app.get('/api/results')
def results(req:Request):
    auth(req);rows,_,_=eligible_records(db('GET'));return JSONResponse(analyse(rows),headers={'Cache-Control':'no-store'})
@app.get('/api/export')
def export(req:Request):
    auth(req);rows,_,_=eligible_records(db('GET'));return Response(json.dumps(rows,ensure_ascii=False),media_type='application/json',headers={'Cache-Control':'no-store','Content-Disposition':'attachment; filename=research_responses.json'})


install(app, db, auth)
