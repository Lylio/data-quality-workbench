"""Local-first HTTP API and static browser interface."""
import csv
import io
import json
from pathlib import Path
from typing import Annotated
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from app.engine import InputError, MAX_BYTES, read_csv, reconcile
from app import store

ROOT = Path(__file__).resolve().parent
app = FastAPI(title='Data Quality & Reconciliation Workbench', version='1.0.0')
app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')


@app.get('/', include_in_schema=False)
def home():
    return FileResponse(ROOT / 'static' / 'index.html')


@app.get('/api/health')
def health():
    return {'status': 'ok'}


async def read_upload(upload):
    try:
        data = await upload.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise InputError('Each CSV must be at most 5 MiB.')
        return data
    finally:
        await upload.close()


def parse_config(raw):
    try:
        config = json.loads(raw)
        if not isinstance(config, dict):
            raise ValueError
        for side in ('left', 'right'):
            m = config[side]
            if not isinstance(m, dict) or any(not isinstance(m.get(k), str) or not m[k] for k in ('key', 'amount')):
                raise ValueError
            if m.get('date') is not None and not isinstance(m['date'], str):
                raise ValueError
        if not isinstance(config.get('tolerance', '0.01'), (str, int, float)):
            raise ValueError
        return config
    except (ValueError, KeyError, TypeError):
        raise InputError('Config requires left/right key and amount column names, optional date, and a numeric tolerance.')


def build_run(left_raw, right_raw, config_raw, name):
    config = parse_config(config_raw)
    report = reconcile(read_csv(left_raw), read_csv(right_raw), config)
    return store.save(name.strip()[:120] or 'Untitled reconciliation', config, report)


@app.post('/api/runs', status_code=201)
async def create_run(left: Annotated[UploadFile, File()], right: Annotated[UploadFile, File()],
                     config: Annotated[str, Form()], name: Annotated[str, Form()] = 'Reconciliation'):
    try:
        left_raw = await read_upload(left)
        right_raw = await read_upload(right)
        return await run_in_threadpool(build_run, left_raw, right_raw, config, name)
    except InputError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        await left.close()
        await right.close()


@app.get('/api/runs')
def runs():
    return store.history()


@app.get('/api/runs/{run_id}')
def get_run(run_id: str):
    result = store.get(run_id)
    if result is None:
        raise HTTPException(404, 'Run not found.')
    return result


@app.delete('/api/runs/{run_id}', status_code=204)
def delete_run(run_id: str):
    if not store.delete(run_id):
        raise HTTPException(404, 'Run not found.')
    return Response(status_code=204)


def csv_safe(value):
    text = '' if value is None else str(value)
    return "'" + text if text.lstrip().startswith(('=', '+', '-', '@')) or text.startswith(('\t', '\r', '\n')) else text


@app.get('/api/runs/{run_id}/export/{kind}')
def export(run_id: str, kind: str):
    report = get_run(run_id)
    if kind == 'json':
        return Response(json.dumps(report, indent=2), media_type='application/json',
                        headers={'Content-Disposition': f'attachment; filename="{report["id"]}.json"'})
    if kind not in ('results', 'findings'):
        raise HTTPException(404, 'Choose results, findings or json.')
    columns = (['key', 'status', 'left_amount', 'right_amount', 'difference', 'detail'] if kind == 'results'
               else ['side', 'row', 'key', 'rule', 'message'])
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(columns)
    for row in report[kind]:
        writer.writerow([csv_safe(row.get(c)) for c in columns])
    return Response('\ufeff' + output.getvalue(), media_type='text/csv',
                    headers={'Content-Disposition': f'attachment; filename="{report["id"]}-{kind}.csv"'})


@app.get('/api/samples/{side}')
def samples(side: str):
    if side not in ('orders', 'payments'):
        raise HTTPException(404, 'Sample not found.')
    return FileResponse(ROOT.parent / 'samples' / f'{side}.csv', filename=f'{side}.csv')
