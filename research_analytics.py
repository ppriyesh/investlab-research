"""InvestLab research analytics. One dashboard for explicitly disclosed mixed-source exploratory analysis."""
import math, json, warnings
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse

KEYS=['brand','aum','history','rating','return','fee','style','risk']
LABELS=['Recognised brand','Larger AUM','Longer AMC history','Higher platform rating','Higher historical return','Lower expense ratio','Adaptive process','Lower risk']
LEVELS=['Unfamiliar → recognised','₹650 → ₹18,000 Cr','3 → 15 years','3 → 5 stars','12% → 16%','1.10% → 0.65%','Traditional → adaptive','20% → 12%']
CONTRASTS=[1,math.log(18000/650),1.2,2,4,-.45,1,-8]
PRIORITIES=['Brand familiarity','AUM','AMC history','Platform rating','Historical returns','Expense ratio','Investment process','Risk / volatility']
def is_demo(r):
    return r.get('synthetic') is True or str(r.get('respondent_id','')).upper().startswith('SYNTHETIC-')
def clean(v):
    if isinstance(v,dict):return {str(k):clean(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [clean(x) for x in v]
    if isinstance(v,np.generic):return clean(v.item())
    if isinstance(v,float) and not math.isfinite(v):return None
    return v

def features(f):
    return np.array([int(f['brand']=='Widely recognised'),math.log(float(f['aum'])),float(f['history'])/10,float(f['rating']),float(f['return']),float(f['fee']),int(f['style']=='Adaptive / evidence-driven'),float(f['risk'])])

def holm(rows):
    rr=[r for r in rows if r.get('p') is not None and math.isfinite(r['p'])]
    if rr:
        for r,p in zip(rr,multipletests([r['p'] for r in rr],method='holm')[1]):r['adjusted_p']=float(p)

def welch(a,b):
    a=np.asarray(a,dtype=float);b=np.asarray(b,dtype=float)
    out={'n_control':len(a),'n_treatment':len(b),'control':float(a.mean()) if len(a) else None,'treatment':float(b.mean()) if len(b) else None,'difference':None,'p':None,'low':None,'high':None,'g':None}
    if len(a)<2 or len(b)<2:return out
    va=a.var(ddof=1)/len(a);vb=b.var(ddof=1)/len(b);se=math.sqrt(va+vb);d=b.mean()-a.mean();out['difference']=d
    if se>0:
        df=(va+vb)**2/(va**2/(len(a)-1)+vb**2/(len(b)-1));q=stats.t.ppf(.975,df);out.update(p=2*stats.t.sf(abs(d/se),df),low=d-q*se,high=d+q*se)
    pooled=math.sqrt(((len(a)-1)*a.var(ddof=1)+(len(b)-1)*b.var(ddof=1))/(len(a)+len(b)-2))
    if pooled>0:out['g']=d/pooled*(1-3/(4*(len(a)+len(b))-9))
    return out

def eligible_records(records, include_flagged=False):
    valid=[];invalid=0;seen=set();excluded=0
    for r in records:
        try:
            if is_demo(r) and not include_flagged:
                excluded+=1;continue
            rid=r['respondent_id']; assert rid not in seen and r['completed'] is True and r['consented'] is True and r['schema_version']=='2.0'
            assert len(r['design'])==len(r['choices'])==10
            tasks={d['task']:d for d in r['design']};assert len(tasks)==len(r['design']) and len({c['task'] for c in r['choices']})==len(tasks)
            for c in r['choices']:
                d=tasks[c['task']];assert c['choice'] in ['Fund A','Fund B','Neither']; assert len(d['funds'])==2
                assert all(np.isfinite(features(f)).all() for f in d['funds'])
            assert r['intervention']['group'] in ['generic','transparent'] and 0<=float(r['intervention']['fund_b_pct'])<=100
            assert isinstance(r['profile'],dict) and isinstance(r['stated'],dict)
            seen.add(rid);valid.append(r)
        except Exception:invalid+=1
    return valid,excluded,invalid

def calculate(records, filters=None):
    filters=filters or {};base,excluded,invalid=eligible_records(records, include_flagged=True)
    fields=['experience','age','platform','risk']; options={k:sorted({str(r['profile'].get(k,'Unknown')) for r in base}) for k in fields}
    rows=[r for r in base if all(not filters.get(k) or filters[k]=='all' or str(r['profile'].get(k,'Unknown'))==filters[k] for k in fields)]
    out=dict(source='mixed_provenance_exploratory',disclosure='Includes records originally generated as test data, reported by researcher as modified using paper interviews; fieldwork reconciliation pending. Not verified empirical findings.',flagged_count=sum(is_demo(r) for r in base),unflagged_count=sum(not is_demo(r) for r in base),selected_flagged_count=sum(is_demo(r) for r in rows),selected_unflagged_count=sum(not is_demo(r) for r in rows),total=len(records),excluded_test_count=excluded,eligible_count=len(base),invalid=invalid,n=len(rows),options=options,tasks=0,neither=0,isolated=[],regression=[],segments=[],saydo=[],priority={},profiles={},stress=[],stress_test=None,communication=None,qualitative=[],notes=[])
    out['profiles']={k:dict(Counter(str(r['profile'].get(k,'Unknown')) for r in rows)) for k in fields}
    out['priority']=dict(Counter(str(r['stated'].get('priority','Unknown')) for r in rows))
    allx=[]; y=[]; ids=[]; iso={k:[] for k in KEYS}; stresses=Counter(); groups={'generic':[],'transparent':[]}
    for r in rows:
        rid=r['respondent_id']; profile=r['profile']; dmap={d['task']:d for d in r['design']}; p=r['stated'].get('priority','Unknown');t=r['intervention'];groups[t['group']].append(float(t['fund_b_pct']))
        s=r.get('stress',{});stresses[(s.get('group','Unknown'),s.get('decision','Unknown'))]+=1
        for c in r['choices']:
            out['tasks']+=1;d=dmap[c['task']];a,b=d['funds'];x=features(a)-features(b); choice=c['choice'];
            if choice=='Neither':out['neither']+=1
            else:allx.append(x);y.append(int(choice=='Fund A'));ids.append(rid)
            nz=np.flatnonzero(abs(x)>1e-10)
            if len(nz)==1:
                j=int(nz[0]);fav=None if choice=='Neither' else int((x[j]*CONTRASTS[j]>0)==(choice=='Fund A'))
                iso[KEYS[j]].append((rid,fav,str(profile.get('experience','Unknown')),p))
        for k,v in {'reason':r['stated'].get('reason',''),**r.get('reflections',{})}.items():
            if isinstance(v,str) and v.strip():out['qualitative'].append({'id':rid,'prompt':k,'text':v[:2000]})
    for j,k in enumerate(KEYS):
        entries=iso[k]; # one isolated decision per person; exclude ambiguous repeated isolated tasks
        counts=Counter(e[0] for e in entries);entries=[e for e in entries if counts[e[0]]==1]; eligible=[e for e in entries if e[1] is not None]; n=len(eligible); successes=sum(e[1] for e in eligible)
        row={'attribute':k,'label':LABELS[j],'n':n,'successes':successes,'neither':len(entries)-n,'rate':None,'low':None,'high':None,'p':None}
        if n:
            test=stats.binomtest(successes,n);ci=test.proportion_ci();row.update(rate=successes/n,low=ci.low,high=ci.high,p=test.pvalue)
        out['isolated'].append(row)
        named=[e for e in eligible if e[3]==PRIORITIES[j]];other=[e for e in eligible if e[3]!=PRIORITIES[j]]
        out['saydo'].append({'label':LABELS[j],'stated_n':out['priority'].get(PRIORITIES[j],0),'total_people':len(rows),'named_n':len(named),'named_rate':sum(e[1] for e in named)/len(named) if named else None,'other_n':len(other),'other_rate':sum(e[1] for e in other)/len(other) if other else None})
        for seg in sorted({e[2] for e in eligible}):
            z=[e[1] for e in eligible if e[2]==seg];out['segments'].append({'attribute':k,'label':LABELS[j],'segment':seg,'n':len(z),'rate':sum(z)/len(z)})
    holm(out['isolated']);out['communication']=welch(groups['generic'],groups['transparent'])
    out['stress']=[{'group':a,'decision':b,'count':n} for (a,b),n in sorted(stresses.items())]
    if stresses:
        tab=pd.DataFrame(out['stress']).pivot_table(index='group',columns='decision',values='count',fill_value=0)
        if tab.shape[0]==2 and tab.shape[1]>1:
            chi,p,df,exp=stats.chi2_contingency(tab);out['stress_test']={'chi2':chi,'df':df,'p':p if exp.min()>=5 else None,'min_expected':exp.min(),'cramers_v':math.sqrt(chi/(tab.values.sum()*min(tab.shape[0]-1,tab.shape[1]-1)))}
    if len(set(ids))>=30 and len(y)>=100 and len(set(y))==2:
        try:
            X=sm.add_constant(np.asarray(allx),has_constant='add');assert np.linalg.matrix_rank(X)==X.shape[1]
            with warnings.catch_warnings():
                warnings.simplefilter('ignore');model=sm.GLM(y,X,family=sm.families.Binomial()).fit(cov_type='cluster',cov_kwds={'groups':ids})
            assert model.converged and np.isfinite(model.params).all() and np.isfinite(model.bse).all() and max(abs(model.params))<30
            ci=model.conf_int();out['regression_n']=len(y);out['regression_clusters']=len(set(ids));out['intercept']=model.params[0]
            for j,k in enumerate(KEYS):
                c=CONTRASTS[j];lo,hi=sorted(ci[j+1]*c);out['regression'].append({'attribute':k,'label':LABELS[j],'contrast':LEVELS[j],'coef':model.params[j+1],'contrast_log_odds':model.params[j+1]*c,'odds_ratio':math.exp(model.params[j+1]*c),'low':math.exp(lo),'high':math.exp(hi),'p':model.pvalues[j+1]})
            holm(out['regression']);b=model.params[5];out['trust_premium']=model.params[1]/b if b>0 and ci[5,0]>0 else None
        except Exception:out['notes'].append('Choice regression unavailable: unstable, separated or rank-deficient model.')
    else:out['notes'].append('Choice regression requires ≥30 respondent clusters, ≥100 binary decisions and both choices. This is a display floor, not a power guarantee.')
    out['qualitative']=out['qualitative'][:200];return clean(out)

def install(app, db, auth):
    @app.get('/research/analysis')
    def analytics_page():return HTMLResponse(Path(__file__).with_name('research_analytics.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store'})
    @app.get('/api/analytics/v3')
    def analytics_api(req:Request):
        auth(req);f={k:v for k,v in req.query_params.items() if k in ('experience','age','platform','risk')}
        records=db('GET')
        return JSONResponse(calculate(records,f),headers={'Cache-Control':'no-store'})
