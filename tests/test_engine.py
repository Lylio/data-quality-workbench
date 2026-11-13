from copy import deepcopy
from decimal import Decimal
import pytest
from app.engine import InputError, money, read_csv, reconcile

CONFIG = {'left': {'key': 'id', 'amount': 'amount', 'date': 'date'},
          'right': {'key': 'id', 'amount': 'amount', 'date': 'date'}, 'tolerance': '0.01'}


def row(key='A', amount='10.00', date='2026-01-01'):
    return {'id': key, 'amount': amount, 'date': date}


def test_decimal_tolerance_boundary():
    r = reconcile([row(amount='0.30')], [row(amount='0.29')], CONFIG)
    assert r['results'][0]['status'] == 'matched'
    assert r['results'][0]['difference'] == '0.01'
    assert reconcile([row(amount='0.30')], [row(amount='0.28')], CONFIG)['results'][0]['status'] == 'mismatch'


def test_missing_on_each_side():
    r = reconcile([row('A')], [row('B')], CONFIG)
    assert r['summary']['counts']['left_only'] == 1
    assert r['summary']['counts']['right_only'] == 1


def test_duplicates_never_cartesian_match():
    r = reconcile([row(), row()], [row(), row()], CONFIG)
    assert len(r['results']) == 1
    assert r['results'][0]['status'] == 'ambiguous'
    assert len(r['findings']) == 4


def test_validation_and_missing_ids():
    r = reconcile([row('', 'NaN', '2026-02-30'), row('B', 'bad'), row('C', date='')], [row('B'), row('C')], CONFIG)
    assert r['summary']['counts']['invalid'] == 3
    assert {f['rule'] for f in r['findings']} == {'missing_id','invalid_amount','invalid_date'}
    assert r['summary']['outcomes'] == 3


@pytest.mark.parametrize('value', ['NaN','Infinity','-Infinity','1.001','1000000000001','', '1e999999', '1e999999999'])
def test_invalid_money(value):
    with pytest.raises(InputError):
        money(value)


def test_negative_and_zero_amounts_supported():
    assert reconcile([row(amount='-1.00')], [row(amount='-1.00')], CONFIG)['results'][0]['status'] == 'matched'
    assert money('0') == Decimal('0')


def test_optional_date_and_missing_mapping():
    c = deepcopy(CONFIG)
    c['left']['date'] = c['right']['date'] = ''
    assert reconcile([row(date='bad')], [row(date='bad')], c)['summary']['counts']['matched'] == 1
    c['left']['key'] = 'unknown'
    with pytest.raises(InputError):
        reconcile([row()], [row()], c)


@pytest.mark.parametrize('raw', [b'', b'id,id\nA,B', b'id,amount\nA', b'id,amount\nA,2,3', b'\xff', b'id,amount\n', b'id,amount\nA,\x00'])
def test_reject_malformed_csv(raw):
    with pytest.raises(InputError):
        read_csv(raw)


def test_csv_bom_quoted_fields_and_leading_zero_ids():
    rows = read_csv(b'\xef\xbb\xbfid,amount,note\n001,1.00,"hello, world"\n')
    assert rows[0] == {'id':'001','amount':'1.00','note':'hello, world'}


def test_invalid_tolerance_and_column_overlap():
    c = deepcopy(CONFIG)
    c['tolerance'] = '-0.01'
    with pytest.raises(InputError):
        reconcile([row()], [row()], c)
    c['tolerance'] = '0'
    c['left']['amount'] = 'id'
    with pytest.raises(InputError):
        reconcile([row()], [row()], c)
