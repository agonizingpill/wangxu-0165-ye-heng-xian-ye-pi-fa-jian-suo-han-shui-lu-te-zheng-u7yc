"""水分保守界的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class MoisturesRecord:
    lot: str
    minute: int
    upper_pct: float
    support: int
    digest: dict
    trusted: bool
    rev: int

    identity = 'lot'
    schema = """
CREATE TABLE IF NOT EXISTS "moistures" (
    "lot" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("lot")) > 0),
    "minute" INTEGER NOT NULL,
    "upper_pct" REAL NOT NULL,
    "support" INTEGER NOT NULL,
    "digest" TEXT NOT NULL CHECK(json_valid("digest") AND json_type("digest") = 'object'),
    "trusted" INTEGER NOT NULL CHECK("trusted" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.lot = check('lot', self.lot, str)
        self.minute = check('minute', self.minute, int)
        self.upper_pct = check('upper_pct', self.upper_pct, float)
        self.support = check('support', self.support, int)
        self.digest = check('digest', self.digest, dict)
        self.trusted = check('trusted', self.trusted, bool)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.lot, 'different_record')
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
            self.lot,
            self.minute,
            self.upper_pct,
            self.support,
            encode(self.digest),
            self.trusted,
            self.rev,
        )
        db.execute('''
            INSERT INTO "moistures" ("lot", "minute", "upper_pct", "support", "digest", "trusted", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("lot") DO UPDATE SET
                "minute" = excluded."minute",
                "upper_pct" = excluded."upper_pct",
                "support" = excluded."support",
                "digest" = excluded."digest",
                "trusted" = excluded."trusted",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            lot=row['lot'],
            minute=row['minute'],
            upper_pct=row['upper_pct'],
            support=row['support'],
            digest=decode(row['digest']),
            trusted=bool(row['trusted']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "moistures" WHERE "lot" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "moistures" ORDER BY "lot"')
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
        source = ' FROM "moistures" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "lot" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
