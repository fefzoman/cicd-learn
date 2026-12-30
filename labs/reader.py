"""Independent consumer contract shared by the local delivery exercises."""
import argparse
from datetime import datetime, timedelta
from pathlib import Path

RECORDS = {b'101', b'102', b'103'}
MAX_BODY = sum(len(record) + 1 for record in RECORDS)
INTERVAL = timedelta(minutes=10)


def valid_body(body):
    if len(body) > MAX_BODY:
        return False
    records = body.removesuffix(b'\n').split(b'\n')
    return len(records) == len(RECORDS) and set(records) == RECORDS


def verdict(source, scheduled, observed_source, observed_interval, observed_at, body):
    times = (scheduled, observed_interval, observed_at)
    if not isinstance(body, bytes) or any(not isinstance(t, datetime) for t in times):
        return 'MALFORMED'
    if any(t.utcoffset() != timedelta(0) for t in times):
        return 'WRONG UTC'
    if scheduled.minute % 10 or scheduled.second or scheduled.microsecond:
        return 'WRONG SCHEDULE'
    if (source, scheduled) != (observed_source, observed_interval):
        return 'STALE OR WRONG KEY'
    if not scheduled <= observed_at < scheduled + INTERVAL:
        return 'OUTSIDE WINDOW'
    return 'GOOD' if valid_body(body) else 'INVALID BODY'


def exchange(source, scheduled, attempt_id, observed_at, body, delivery):
    return {'schema_version': 1, 'source': source, 'scheduled_utc': scheduled.isoformat(),
            'attempt_id': attempt_id, 'observed_utc': observed_at.isoformat() if observed_at else None,
            'body_verdict': 'UNKNOWN' if body is None else 'VALID' if valid_body(body) else 'INVALID',
            'delivery_verdict': delivery}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Validate body only, not freshness.')
    parser.add_argument('file', type=Path)
    args = parser.parse_args()
    with args.file.open('rb') as stream:
        ok = valid_body(stream.read(MAX_BODY + 1))
    print('VALID BODY' if ok else 'INVALID BODY')
    raise SystemExit(0 if ok else 1)
