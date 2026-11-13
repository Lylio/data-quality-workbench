import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.engine import MAX_BYTES

ROOT = Path(__file__).resolve().parents[1]
CONFIG = {'left': {'key':'order_id','amount':'amount','date':'order_date'},
          'right': {'key':'reference','amount':'total','date':'paid_date'}, 'tolerance':'0.01'}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('WORKBENCH_DB', str(tmp_path / 'test.sqlite3'))
    with TestClient(app) as c:
        yield c


def post(client, config=CONFIG):
    return client.post('/api/runs', data={'name':'Sample report', 'config':json.dumps(config)}, files={
        'left':('orders.csv',(ROOT/'samples/orders.csv').read_bytes(),'text/csv'),
        'right':('payments.csv',(ROOT/'samples/payments.csv').read_bytes(),'text/csv')})


def test_full_lifecycle(client):
    assert client.get('/api/health').json() == {'status':'ok'}
    assert client.get('/').status_code == 200
    assert client.get('/static/app.js').status_code == 200
    assert client.get('/api/samples/orders').status_code == 200
    response = post(client)
    assert response.status_code == 201, response.text
    data = response.json()
    assert data['summary']['counts'] == {'matched':3,'mismatch':1,'left_only':1,'right_only':1,'ambiguous':1,'invalid':3}
    assert data['summary']['findings'] == 5
    assert data['summary']['left_rows'] == 10
    run_id = data['id']
    assert client.get('/api/runs').json()[0]['id'] == run_id
    assert client.get('/api/runs/'+run_id).json() == data
    for kind in ['results','findings','json']:
        export = client.get(f'/api/runs/{run_id}/export/{kind}')
        assert export.status_code == 200
        assert 'attachment' in export.headers['content-disposition']
    assert client.get(f'/api/runs/{run_id}/export/json').json() == data
    assert client.get(f'/api/runs/{run_id}/export/unknown').status_code == 404
    assert client.delete('/api/runs/'+run_id).status_code == 204
    assert client.get('/api/runs/'+run_id).status_code == 404
    assert client.delete('/api/runs/'+run_id).status_code == 404
    assert client.get('/api/runs').json() == []


@pytest.mark.parametrize('config',[{}, [], None, {'left':{'key':1}}])
def test_bad_configs_do_not_save(client, config):
    assert post(client, config).status_code == 422
    assert client.get('/api/runs').json() == []


def test_upload_limit(client):
    response = client.post('/api/runs',data={'config':json.dumps(CONFIG)},files={
        'left':('big.csv',b'x'*(MAX_BYTES+1)), 'right':('small.csv',b'id,amount\nA,1')})
    assert response.status_code == 422
    assert client.get('/api/runs').json() == []


def test_csv_formula_safety(client):
    config = {'left':{'key':'id','amount':'amount'},'right':{'key':'id','amount':'amount'}}
    response = client.post('/api/runs',data={'config':json.dumps(config)},files={
        'left':('l.csv',b'id,amount\n=1+1,10'), 'right':('r.csv',b'id,amount\n=1+1,9')})
    run_id = response.json()['id']
    export = client.get(f'/api/runs/{run_id}/export/results').text
    assert "'=1+1" in export
    assert client.get(f'/api/runs/{run_id}').json()['results'][0]['key'] == '=1+1'
