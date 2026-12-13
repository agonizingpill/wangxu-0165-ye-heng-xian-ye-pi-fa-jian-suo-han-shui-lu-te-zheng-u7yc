"""询采锁价的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class BidsRecord:
    bid_id: str
    enquiry: str
    lot: str
    minute: int
    dry_unit_cents: int
    rev: int

    identity = 'bid_id'
    schema = """
CREATE TABLE IF NOT EXISTS "bids" (
    "bid_id" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("bid_id")) > 0),
    "enquiry" TEXT NOT NULL CHECK(length(trim("enquiry")) > 0),
    "lot" TEXT NOT NULL CHECK(length(trim("lot")) > 0),
    "minute" INTEGER NOT NULL,
    "dry_unit_cents" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "bids_enquiry" ON "bids"("enquiry", "bid_id");
CREATE INDEX IF NOT EXISTS "bids_lot" ON "bids"("lot", "bid_id");
"""

    def __post_init__(self):
        self.bid_id = check('bid_id', self.bid_id, str)
        self.enquiry = check('enquiry', self.enquiry, str)
        self.lot = check('lot', self.lot, str)
        self.minute = check('minute', self.minute, int)
        self.dry_unit_cents = check('dry_unit_cents', self.dry_unit_cents, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.bid_id, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.bid_id,
            self.enquiry,
            self.lot,
            self.minute,
            self.dry_unit_cents,
            self.rev,
        )
        db.execute('''
            INSERT INTO "bids" ("bid_id", "enquiry", "lot", "minute", "dry_unit_cents", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("bid_id") DO UPDATE SET
                "enquiry" = excluded."enquiry",
                "lot" = excluded."lot",
                "minute" = excluded."minute",
                "dry_unit_cents" = excluded."dry_unit_cents",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            bid_id=row['bid_id'],
            enquiry=row['enquiry'],
            lot=row['lot'],
            minute=row['minute'],
            dry_unit_cents=row['dry_unit_cents'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "bids" WHERE "bid_id" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "bids" ORDER BY "bid_id"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "bids" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "bid_id" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
