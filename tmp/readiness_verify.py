import json, time
from pathlib import Path
import httpx
from invaria.engine import analyze, redact

out=Path('tmp/readiness'); out.mkdir(parents=True,exist_ok=True)
result={}
base="import express from 'express'; const app=express(); app.patch('/payments/:id/refund',authenticate,async(req,res)=>{%s return Payment.update({where:{id:req.params.id,userId:req.user.id},data:{amount:req.body.amount}});});"
cases=[]
for name,extra,controls in [('baseline','',None),('empty_controls','',[]),('string_only',"const label='assertRefundAllowed';",['assertRefundAllowed'])]:
    files={'app.ts':base % extra}
    if controls is not None:
        files['.invaria/invariants.json']=json.dumps({'version':1,'invariants':[{'id':'refund','route':'PATCH /payments/:id/refund','fields':['amount'],'controls':controls}]})
    cases.append({'case':name,'rules':[f.rule_id for f in analyze(files)['findings']]})
result['policy_reproductions']=cases
result['redaction']={name:redact(value) for name,value in [('assignment',"password='examplelongsecret'"),('short',"password='short'"),('url',"const connection='postgres://demo:examplelongsecret@db/app';")]}
c=httpx.Client(base_url='http://127.0.0.1:3001',timeout=30,trust_env=False)
result['health']=c.get('/api/health').json(); result['models']=c.get('/api/models').json()
result['fixtures']=[]
for family in ['bola','injection','secrets']:
    for variant in ['vulnerable','fixed']:
        r=c.post('/api/scans',json={'source':'fixture','repository':f'{family}-{variant}','use_model':False});r.raise_for_status(); sid=r.json()['id']
        for _ in range(120):
            scan=c.get(f'/api/scans/{sid}').json()
            if scan['status'] in ['completed','failed']:break
            time.sleep(.5)
        result['fixtures'].append({'case':f'{family}-{variant}','id':sid,'status':scan['status'],'summary':scan.get('summary'),'semgrep':scan.get('semgrep'),'retrieval_modes':scan.get('retrieval_modes')})
        print(result['fixtures'][-1],flush=True)
out.joinpath('verification.json').write_text(json.dumps(result,indent=2))
# A fresh optional inference check, recorded separately from tag availability.
try:
    r=c.post('/api/scans',json={'source':'fixture','repository':'bola-vulnerable','use_model':True});r.raise_for_status(); sid=r.json()['id']
    deadline=time.monotonic()+240
    while time.monotonic()<deadline:
        scan=c.get(f'/api/scans/{sid}').json()
        if scan['status'] in ['completed','failed']:break
        time.sleep(2)
    result['live_model']={'id':sid,'status':scan['status'],'model_status':scan.get('model_status'),'llm_runs':scan.get('llm_runs'),'retrieval_modes':scan.get('retrieval_modes'),'warnings':scan.get('warnings')}
except Exception as exc:result['live_model']={'error':type(exc).__name__}
out.joinpath('verification.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result['live_model']),flush=True)
