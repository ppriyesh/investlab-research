import os,json,secrets,sqlite3,re
from pathlib import Path
import requests
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import HTMLResponse,JSONResponse,Response
from analysis import analyse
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
@app.get('/research')
def dashboard():return HTMLResponse((ROOT/'dashboard.html').read_text(),headers={'Cache-Control':'no-store'})
@app.post('/api/submit')
async def submit(req:Request):
    raw=await req.body()
    if len(raw)>700000:raise HTTPException(413,'Response too large')
    try:
        p=json.loads(raw); assert p['schema_version']=='2.0' and p['completed'] is True and p['consented'] is True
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
    auth(req);return JSONResponse(analyse(db('GET')),headers={'Cache-Control':'no-store'})
@app.get('/api/export')
def export(req:Request):
    auth(req);return Response(json.dumps(db('GET'),ensure_ascii=False),media_type='application/json',headers={'Cache-Control':'no-store','Content-Disposition':'attachment; filename=responses.json'})

from fastapi import Request, HTTPException
import os
import re
import json
import requests

@app.post("/api/import-test")
async def import_test(request: Request):
    # Verify researcher access
    auth = request.headers.get("Authorization", "")
    expected = os.environ.get("ADMIN_TOKEN", "")

    if not expected or auth != f"Bearer {expected}":
        raise HTTPException(status_code=401, detail="Unauthorized")

    # Fail closed unless explicitly configured for the test table
    table = os.getenv("SUPABASE_TABLE", "")
    if table != "investlab_test_responses":
        raise HTTPException(
            status_code=403,
            detail="Test import is not enabled for this database"
        )

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON request")

    records = body.get("records") if isinstance(body, dict) else None

    if not isinstance(records, list) or not records:
        raise HTTPException(status_code=400, detail="Provide a non-empty records array")

    if len(records) > 1500:
        raise HTTPException(status_code=400, detail="Maximum 1500 records per import")

    # Validate every record before writing anything
    for record in records:
        if not isinstance(record, dict):
            raise HTTPException(status_code=400, detail="Invalid record")

        respondent_id = record.get("respondent_id", "")

        if not isinstance(respondent_id, str) or not re.fullmatch(
            r"SYNTHETIC-[A-Za-z0-9-]+", respondent_id
        ):
            raise HTTPException(
                status_code=400,
                detail="Every respondent_id must start with SYNTHETIC-"
            )

        if record.get("synthetic") is not True:
            raise HTTPException(
                status_code=400,
                detail="Every record must contain synthetic: true"
            )

    # Reject duplicate IDs in the uploaded file
    ids = [r["respondent_id"] for r in records]
    if len(ids) != len(set(ids)):
        raise HTTPException(status_code=400, detail="Duplicate respondent IDs")

    url = (
        os.environ["SUPABASE_URL"].rstrip("/")
        + "/rest/v1/investlab_test_responses"
    )
    key = os.environ["SUPABASE_SECRET_KEY"]

    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=ignore-duplicates,return=minimal"
    }

    rows = [
        {
            "respondent_id": r["respondent_id"],
            "payload": r
        }
        for r in records
    ]

    try:
        response = requests.post(
            url,
            headers=headers,
            json=rows,
            params={"on_conflict": "respondent_id"},
            timeout=60
        )
        response.raise_for_status()
    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Supabase test-table import failed"
        )

    return {
        "success": True,
        "submitted": len(records),
        "destination": "investlab_test_responses",
        "synthetic": True
    }
    
@app.post("/api/import-offline")
async def import_offline(request: Request):
    # Researcher authentication
    auth(request)

    # Limit each request to 25 records
    raw = await request.body()
    if len(raw) > 700000:
        raise HTTPException(413, "Batch too large")

    try:
        body = json.loads(raw)
    except Exception:
        raise HTTPException(400, "Invalid JSON")

    records = body.get("records") if isinstance(body, dict) else None

    if not isinstance(records, list) or not records:
        raise HTTPException(400, "Provide a non-empty records array")

    if len(records) > 25:
        raise HTTPException(400, "Maximum 25 records per batch")

    # Validate all records before inserting
    try:
        from analysis import frames

        ids = []

        for p in records:
            assert isinstance(p, dict)
            assert p["schema_version"] == "2.0"
            assert p["completed"] is True
            assert p["consented"] is True
            assert re.fullmatch(
                r"[a-zA-Z0-9-]{12,80}", p["respondent_id"]
            )
            assert len(p["design"]) == 10
            assert len(p["choices"]) == 10
            assert p["intervention"]["group"] in (
                "generic", "transparent"
            )
            assert 0 <= p["intervention"]["fund_b_pct"] <= 100
            assert all(
                c["choice"] in ("Fund A", "Fund B", "Neither")
                for c in p["choices"]
            )

            # Run the existing analysis validation
            frames([p])
            ids.append(p["respondent_id"])

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate respondent IDs")

    except Exception as e:
        raise HTTPException(
            400, "Invalid offline response data: " + str(e)
        )

    # Always write genuine offline submissions to production table
    url = (
        os.environ["SUPABASE_URL"].rstrip("/")
        + "/rest/v1/investlab_responses"
    )
    key = os.environ["SUPABASE_SECRET_KEY"]

    headers = {
        "apikey": key,
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
        "Prefer": "resolution=ignore-duplicates,return=minimal"
    }

    rows = [
        {
            "respondent_id": p["respondent_id"],
            "payload": p
        }
        for p in records
    ]

    try:
        response = requests.post(
            url,
            headers=headers,
            json=rows,
            params={"on_conflict": "respondent_id"},
            timeout=60
        )
        response.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(
            502, "Production database import failed: " + str(e)
        )

    return {
        "success": True,
        "submitted": len(records),
        "destination": "investlab_responses"
    }

from research_analytics import install
install(app, db, auth)

