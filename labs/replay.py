"""Ten logical deliveries; replay must preserve key and payload."""
import sqlite3
from contextlib import closing

SCHEMA = '''CREATE TABLE ledger (
    source TEXT NOT NULL, interval TEXT NOT NULL, amount INTEGER NOT NULL,
    first_attempt TEXT NOT NULL, PRIMARY KEY (source, interval)
)'''
INSERT = '''INSERT INTO ledger (source, interval, amount, first_attempt) VALUES (?, ?, ?, ?)
            ON CONFLICT (source, interval) DO NOTHING'''


def record(db, source, interval, amount, attempt):
    with db:
        changed = db.execute(INSERT, (source, interval, amount, attempt)).rowcount
        (stored,) = db.execute('SELECT amount FROM ledger WHERE source=? AND interval=?',
                               (source, interval)).fetchone()
        if stored != amount:
            raise ValueError(f'conflicting retry: {source} {interval}')
        return changed == 1


def exercise():
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute(SCHEMA)
        keys = [f'2030-01-01T09:{10 * i:02d}:00Z' for i in range(6)]
        keys += [f'2030-01-01T10:{10 * i:02d}:00Z' for i in range(4)]
        for amount, key in enumerate(keys, 1):
            if not record(db, 'inventory', key, amount, 'first'):
                raise RuntimeError('first delivery was not inserted')
        for amount in (1, 4, 10):
            if record(db, 'inventory', keys[amount - 1], amount, 'retry'):
                raise RuntimeError('retry inserted a second row')
        try:
            record(db, 'inventory', keys[0], 999, 'conflict')
        except ValueError as exc:
            print('REJECT', exc)
        else:
            raise RuntimeError('conflicting retry was accepted')
        # Expand, backfill, and leave old readers/writers a compatible schema.
        with db:
            db.execute('ALTER TABLE ledger ADD COLUMN amount_cents INTEGER')
            db.execute('UPDATE ledger SET amount_cents = amount * 100 WHERE amount_cents IS NULL')
        if record(db, 'inventory', keys[0], 1, 'old-writer'):
            raise RuntimeError('old writer did not reconcile')
        totals = db.execute('SELECT count(*), sum(amount), sum(amount_cents) FROM ledger').fetchone()
        if totals != (10, 55, 5500):
            raise RuntimeError(f'unexpected totals: {totals}')
        record(db, 'inventory', '2030-01-01T10:40:00Z', 11, 'old-writer')
        if db.execute('SELECT amount_cents FROM ledger WHERE amount=11').fetchone() != (None,):
            raise RuntimeError('expected new row to need backfill')
        db.execute('SAVEPOINT contract_trial')
        db.execute('ALTER TABLE ledger DROP COLUMN amount')
        try:
            db.execute('SELECT sum(amount) FROM ledger')
        except sqlite3.OperationalError as exc:
            if 'no such column: amount' not in str(exc):
                raise
            print('REJECT old reader after contract: amount absent')
        else:
            raise RuntimeError('old reader accepted incompatible schema')
        db.execute('ROLLBACK TO contract_trial')
        db.execute('RELEASE contract_trial')
        if db.execute('SELECT sum(amount) FROM ledger').fetchone() != (66,):
            raise RuntimeError('compatible schema not restored')
        print('PASS 10 keys, 55 units, 5500 cents; expanded schema retains old read path')


if __name__ == '__main__':
    exercise()
