"""Deterministic one-to-one reconciliation using Decimal money arithmetic."""
import csv
import io
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation

MAX_ROWS = 50000
MAX_BYTES = 5 * 1024 * 1024


class InputError(ValueError):
    pass


def read_csv(raw: bytes) -> list[dict[str, str]]:
    if len(raw) > MAX_BYTES:
        raise InputError('Each CSV must be at most 5 MiB.')
    try:
        text = raw.decode('utf-8-sig')
        if '\x00' in text:
            raise InputError('CSV contains null bytes.')
        reader = csv.DictReader(io.StringIO(text), strict=True)
        headers = reader.fieldnames
        if not headers or any(not h or h != h.strip() for h in headers):
            raise InputError('Use non-empty column names without surrounding whitespace.')
        if len(set(headers)) != len(headers):
            raise InputError('Duplicate column names are not allowed.')
        rows = []
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise InputError(f'CSV record {len(rows) + 1} has the wrong number of fields.')
            rows.append({k: v.strip() for k, v in row.items()})
            if len(rows) > MAX_ROWS:
                raise InputError('Each CSV must contain at most 50,000 records.')
        if not rows:
            raise InputError('CSV must contain at least one data record.')
        return rows
    except (UnicodeDecodeError, csv.Error) as exc:
        raise InputError('Use a valid UTF-8, comma-separated CSV file.') from exc


def money(value: str) -> Decimal:
    try:
        result = Decimal(value)
        if not result.is_finite() or result.copy_abs() > Decimal('1000000000000'):
            raise ValueError
        if result.as_tuple().exponent < -2:
            raise ValueError
        return result
    except (InvalidOperation, ValueError):
        raise InputError('Amount must be finite, within ±1 trillion, with at most two decimal places.')


def reconcile(left, right, config):
    """One outcome per union ID plus each missing-ID row; duplicates never paired."""
    tolerance = money(str(config.get('tolerance', '0.01')))
    if tolerance < 0:
        raise InputError('Tolerance cannot be negative.')
    mappings = {}
    for side, rows in [('left', left), ('right', right)]:
        mapping = config[side]
        cols = [mapping['key'], mapping['amount']]
        if mapping.get('date'):
            cols.append(mapping['date'])
        if len(cols) != len(set(cols)):
            raise InputError(f'{side}: key, amount and date must use distinct columns.')
        missing = set(cols) - set(rows[0])
        if missing:
            raise InputError(f'{side}: missing columns: {", ".join(sorted(missing))}')
        mappings[side] = mapping
    findings, groups, missing_rows = [], {}, []

    def finding(side, row, key, rule, message):
        findings.append(dict(side=side, row=row, key=key, rule=rule, message=message))

    for side, rows in [('left', left), ('right', right)]:
        mapping, grouped = mappings[side], defaultdict(list)
        for number, row in enumerate(rows, 1):
            key = row[mapping['key']]
            valid, amount = True, None
            if not key:
                finding(side, number, '', 'missing_id', 'Matching ID is empty.')
                valid = False
            try:
                amount = money(row[mapping['amount']])
            except InputError as exc:
                finding(side, number, key, 'invalid_amount', str(exc))
                valid = False
            if mapping.get('date'):
                value = row[mapping['date']]
                try:
                    if date.fromisoformat(value).isoformat() != value:
                        raise ValueError
                except ValueError:
                    finding(side, number, key, 'invalid_date', 'Date must be a real YYYY-MM-DD date.')
                    valid = False
            item = dict(row=number, amount=amount, valid=valid)
            if key:
                grouped[key].append(item)
            else:
                missing_rows.append(dict(key='', status='invalid', left_amount=None,
                                         right_amount=None, difference=None,
                                         detail=f'{side} record {number}: missing ID'))
        for key, items in grouped.items():
            if len(items) > 1:
                for item in items:
                    finding(side, item['row'], key, 'duplicate_id', 'ID occurs more than once on this side.')
        groups[side] = grouped
    results = []
    for key in sorted(groups['left'].keys() | groups['right'].keys()):
        ls, rs = groups['left'].get(key, []), groups['right'].get(key, [])
        la = ls[0]['amount'] if len(ls) == 1 else None
        ra = rs[0]['amount'] if len(rs) == 1 else None
        difference = None
        if len(ls) > 1 or len(rs) > 1:
            status, detail = 'ambiguous', 'Duplicate ID; resolve duplicates before matching.'
        elif any(not item['valid'] for item in ls + rs):
            status, detail = 'invalid', 'Record failed validation; see findings.'
        elif not rs:
            status, detail = 'left_only', 'ID has no corresponding right-hand record.'
        elif not ls:
            status, detail = 'right_only', 'ID has no corresponding left-hand record.'
        else:
            difference = la - ra
            status = 'matched' if abs(difference) <= tolerance else 'mismatch'
            detail = 'Amounts agree within tolerance.' if status == 'matched' else 'Amounts differ beyond tolerance.'
        results.append(dict(key=key, status=status,
                            left_amount=str(la) if la is not None else None,
                            right_amount=str(ra) if ra is not None else None,
                            difference=str(difference) if difference is not None else None, detail=detail))
    results.extend(missing_rows)
    counts = dict.fromkeys(['matched', 'mismatch', 'left_only', 'right_only', 'ambiguous', 'invalid'], 0)
    counts.update(Counter(r['status'] for r in results))
    return dict(summary=dict(left_rows=len(left), right_rows=len(right), outcomes=len(results),
                             findings=len(findings), counts=counts), results=results, findings=findings)
