import argparse
import json
import time
from pathlib import Path

import httpx

parser = argparse.ArgumentParser()
parser.add_argument('--base', required=True)
parser.add_argument('--output', required=True)
parser.add_argument('--github', action='store_true')
args = parser.parse_args()
client = httpx.Client(base_url=args.base, timeout=90, trust_env=False)


def request(method, path, **kwargs):
    response = client.request(method, path, **kwargs)
    response.raise_for_status()
    return response.json()


def wait(path, field='status', done=('completed', 'failed'), timeout=480):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = request('GET', path)
        if value.get(field) in done:
            assert value[field] == done[0], value
            return value
        time.sleep(1)
    raise AssertionError(f'Timed out waiting for {path}')


results = {'base': args.base, 'scans': {}}
assert request('GET', '/api/health')['status'] == 'ok'
for fixture in ['bola-vulnerable', 'bola-fixed', 'injection-vulnerable', 'injection-fixed', 'secrets-vulnerable', 'secrets-fixed', 'business-vulnerable', 'business-fixed', 'business-controls', 'bola-vulnerable']:
    queued = request('POST', '/api/scans', json={'source': 'fixture', 'repository': fixture})
    scan = wait(f"/api/scans/{queued['id']}")
    expected = 0 if fixture.endswith('-fixed') else 1
    assert len(scan['findings']) == expected, (fixture, scan['findings'])
    results['scans'][fixture] = scan['id']
scan_id = results['scans']['bola-vulnerable']
scan = request('GET', f'/api/scans/{scan_id}')
finding = scan['findings'][0]
path = f"/api/scans/{scan_id}/findings/{finding['id']}"
finding = request('PATCH', path, json={'status': 'confirmed', 'note': 'Merge verification', 'expected_review_revision': 0})
assignment = {'assignee': 'Laptop demo reviewer', 'due_date': '2026-12-08', 'follow_up': 'in_progress'}
finding = request('PATCH', path, json={'assignment': assignment, 'expected_review_revision': finding['review_revision']})
assert finding['assignment'] == assignment
assert finding['review_status'] == 'confirmed' and finding['review_note'] == 'Merge verification'
assert client.patch(path, json={'assignment': assignment, 'expected_review_revision': 0}).status_code == 409
saved = request('GET', f'/api/scans/{scan_id}')
assert saved['findings'][0]['assignment'] == assignment
assert saved['review_history'][-1]['after']['assignment'] == assignment
exported = client.get(f'/api/scans/{scan_id}/export?format=markdown')
assert exported.status_code == 200 and 'Laptop demo reviewer' in exported.text
history = request('GET', f'/api/scans/{scan_id}/finding-history')
assert len(history['entries']) >= 3
assert history['entries'][-1]['comparison']['counts']['recurring'] == 1, history
catalog = request('GET', '/api/invariant-templates')
assert {item['id'] for item in catalog['templates']} == {'ownership', 'payment_approval', 'state_transition'}
assert all(item['manifest']['version'] == 1 for item in catalog['templates'])
results['assignment'] = assignment
results['history'] = history
models = request('GET', '/api/models')
assert models['reasoning_ready'] and models['embedding_ready'], models
assert request('POST', '/api/knowledge/index')['mode'] == 'pgvector'
model_scan = request('POST', '/api/scans', json={'source': 'fixture', 'repository': 'bola-vulnerable', 'use_model': True})
model_scan = wait(f"/api/scans/{model_scan['id']}")
assert model_scan['model_status'] == 'completed', model_scan.get('llm_runs')
assert model_scan['retrieval_modes'] == ['pgvector'], model_scan['retrieval_modes']
assert model_scan['findings'][0]['reasoning']['reference_validation'] == 'passed'
results['model_scan'] = model_scan['id']
request('POST', f"/api/scans/{model_scan['id']}/overview")
deadline = time.monotonic() + 240
while time.monotonic() < deadline:
    value = request('GET', f"/api/scans/{model_scan['id']}")
    state = value.get('product_overview', {}).get('status')
    if state in {'ready', 'unavailable'}:
        assert state == 'ready', value['product_overview']
        break
    time.sleep(1)
else:
    raise AssertionError('Product overview timed out')
request('POST', f"/api/scans/{model_scan['id']}/business-impact")
deadline = time.monotonic() + 420
while time.monotonic() < deadline:
    value = request('GET', f"/api/scans/{model_scan['id']}")
    state = value.get('business_impact_overview', {}).get('status')
    if state in {'ready', 'unavailable'}:
        assert state == 'ready', value['business_impact_overview']
        assert len(value['business_impact_overview']['impacts']) == 1
        break
    time.sleep(1)
else:
    raise AssertionError('Business impact timed out')
if args.github:
    github = request('POST', '/api/scans', json={'repository': 'https://github.com/shashankk-42/taskforge-decentralized-compute-marketplace'})
    github = wait(f"/api/scans/{github['id']}")
    assert len(github['commit']) == 40 and github['coverage']['resolved_routes'] > 0
    results['github'] = {key: github[key] for key in ('id', 'commit', 'coverage', 'summary', 'semgrep')}
Path(args.output).parent.mkdir(parents=True, exist_ok=True)
Path(args.output).write_text(json.dumps(results, indent=2), encoding='utf-8')
print(json.dumps({'passed': True, 'model_scan': results['model_scan'], 'fixture_scan': scan_id, 'github': results.get('github')}, indent=2))
