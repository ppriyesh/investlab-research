"""Reproducible analysis of completed version 2 survey records."""
import json, sys, math
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm

ATTRS={'brand':lambda f: int(f['brand']=='Widely recognised'), 'aum':lambda f:math.log(f['aum']), 'history':lambda f:f['history']/10, 'rating':lambda f:f['rating'], 'return':lambda f:f['return'], 'fee':lambda f:f['fee'], 'style':lambda f:int(f['style']=='Adaptive / evidence-driven'), 'risk':lambda f:f['risk']}
FAV={'brand':lambda f:f['brand']=='Widely recognised','aum':lambda f:f['aum'],'history':lambda f:f['history'],'rating':lambda f:f['rating'],'return':lambda f:f['return'],'fee':lambda f:-f['fee'],'style':lambda f:f['style']=='Adaptive / evidence-driven','risk':lambda f:-f['risk']}

def frames(records):
    people=[]; tasks=[]
    for r in records:
        if r.get('synthetic') is True or str(r.get('respondent_id','')).upper().startswith('SYNTHETIC-'):continue
        if r.get('schema_version')!='2.0' or not r.get('completed') or not r.get('consented'):continue
        i=r['respondent_id']; p=r['profile']; t=r['intervention']; s=r['stated']
        people.append(dict(id=i,**p,group=t['group'],allocation=t['fund_b_pct'],confidence=t['confidence'],stress_group=r['stress']['group'],stress_decision=r['stress']['decision'],priority=s['priority'],trust=s['trust'],reason=s.get('reason',''),**r.get('reflections',{})))
        for d,c in zip(r['design'],r['choices']):
            a,b=d['funds']; row=dict(id=i,task=d['task'],varied=','.join(d['varied']),choice=c['choice'],fund_a_pct=c['fund_a_pct'],chart_months=c['chart_months'],y=1 if c['choice']=='Fund A' else 0 if c['choice']=='Fund B' else np.nan)
            for k,fn in ATTRS.items():row[k]=fn(a)-fn(b);row['A_'+k]=a[k];row['B_'+k]=b[k]
            for k,fn in FAV.items():row['fav_'+k]=None if fn(a)==fn(b) or c['choice']=='Neither' else int((fn(a)>fn(b))==(c['choice']=='Fund A'))
            tasks.append(row)
    return pd.DataFrame(people),pd.DataFrame(tasks)

def analyse(records):
    p,t=frames(records); out={'n':len(p),'tasks':len(t),'isolated':[],'transparency':None,'regression':[],'stress':[],'notes':[],'qualitative':[],'priority':{}}
    if p.empty:return out
    out['priority']=p.priority.value_counts().to_dict();out['neither']=int((t.choice=='Neither').sum())
    for k in ATTRS:
        x=t[t.varied==k]['fav_'+k].dropna().astype(int); n=len(x)
        if n:
            test=stats.binomtest(int(x.sum()),n); ci=test.proportion_ci()
            out['isolated'].append(dict(attribute=k,n=n,rate=float(x.mean()),p=float(test.pvalue),low=float(ci.low),high=float(ci.high)))
    a=p.loc[p.group=='generic','allocation'].astype(float);b=p.loc[p.group=='transparent','allocation'].astype(float)
    out['groups']={'generic':len(a),'transparent':len(b)}
    if len(a)>1 and len(b)>1:
        diff=b.mean()-a.mean(); va=a.var(ddof=1)/len(a);vb=b.var(ddof=1)/len(b);se=math.sqrt(va+vb)
        result=dict(control=float(a.mean()),treatment=float(b.mean()),difference=float(diff),p=None,low=None,high=None,n_control=len(a),n_treatment=len(b))
        if se>0:
            df=(va+vb)**2/(va**2/(len(a)-1)+vb**2/(len(b)-1)); q=stats.t.ppf(.975,df);result.update(p=float(stats.ttest_ind(b,a,equal_var=False).pvalue),low=float(diff-q*se),high=float(diff+q*se))
        out['transparency']=result
    tab=pd.crosstab(p.stress_group,p.stress_decision);out['stress']=[dict(group=str(i),**{str(k):int(v) for k,v in r.items()}) for i,r in tab.iterrows()]
    if tab.shape[0]==2 and tab.shape[1]>1:
        chi,pval,_,expected=stats.chi2_contingency(tab);out['stress_test']={'p':float(pval),'min_expected':float(expected.min())} if expected.min()>=5 else None
    # Binary conditional choice model: differences of attributes, intercept captures A-side bias.
    x=t.dropna(subset=['y']); cols=list(ATTRS)
    if len(p)>=30 and len(x)>len(cols)*5 and x.y.nunique()==2:
        try:
            X=sm.add_constant(x[cols]); model=sm.GLM(x.y,X,family=sm.families.Binomial()).fit(cov_type='cluster',cov_kwds={'groups':x.id});ci=model.conf_int()
            if not np.isfinite(np.asarray(model.params)).all() or not np.isfinite(np.asarray(ci)).all() or max(abs(model.params))>30:raise ValueError('Unstable coefficients')
            out['regression']=[dict(attribute=k,coef=float(model.params[k]),odds_ratio=float(np.exp(model.params[k])),p=float(model.pvalues[k]),low=float(ci.loc[k,0]),high=float(ci.loc[k,1])) for k in model.params.index]
        except Exception as e:out['notes'].append('Choice model unavailable: insufficient variation or unstable fit.')
    else:out['notes'].append('Choice regression held until at least 30 respondents and sufficient decisions; larger samples are recommended.')
    for _,r in p.iterrows():
        for k in ['reason','barrier','process','proof','stresswhy']:
            if isinstance(r.get(k),str) and r[k].strip():out['qualitative'].append({'id':r.id,'prompt':k,'text':r[k]})
    return out

if __name__=='__main__':
    records=json.load(open(sys.argv[1],encoding='utf8'));p,t=frames(records);p.to_csv('participants.csv',index=False);t.to_csv('choices.csv',index=False);json.dump(analyse(records),open('results.json','w'),indent=2,allow_nan=False);print('Wrote participants.csv, choices.csv, results.json')
