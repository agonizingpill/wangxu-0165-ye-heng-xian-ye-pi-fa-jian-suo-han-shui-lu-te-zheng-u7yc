"""测点量纲归一的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ProbesRecord:
    probe: str
    lot: str
    minute: int
    firmware: str
    reading: float
    pct: float
    quality: str
    rev: int

    identity = 'probe'
    schema = """
CREATE TABLE IF NOT EXISTS "probes" (
    "probe" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("probe")) > 0),
    "lot" TEXT NOT NULL CHECK(length(trim("lot")) > 0),
    "minute" INTEGER NOT NULL,
    "firmware" TEXT NOT NULL CHECK(length(trim("firmware")) > 0),
    "reading" REAL NOT NULL,
    "pct" REAL NOT NULL,
    "quality" TEXT NOT NULL CHECK(length(trim("quality")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "probes_lot" ON "probes"("lot", "probe");
CREATE INDEX IF NOT EXISTS "probes_firmware" ON "probes"("firmware", "probe");
"""

    def __post_init__(self):
        self.probe = check('probe', self.probe, str)
        self.lot = check('lot', self.lot, str)
        self.minute = check('minute', self.minute, int)
        self.firmware = check('firmware', self.firmware, str)
        self.reading = check('reading', self.reading, float)
        self.pct = check('pct', self.pct, float)
        self.quality = check('quality', self.quality, str)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.probe, 'different_record')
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
            self.probe,
            self.lot,
            self.minute,
            self.firmware,
            self.reading,
            self.pct,
            self.quality,
            self.rev,
        )
        db.execute('''
            INSERT INTO "probes" ("probe", "lot", "minute", "firmware", "reading", "pct", "quality", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("probe") DO UPDATE SET
                "lot" = excluded."lot",
                "minute" = excluded."minute",
                "firmware" = excluded."firmware",
                "reading" = excluded."reading",
                "pct" = excluded."pct",
                "quality" = excluded."quality",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            probe=row['probe'],
            lot=row['lot'],
            minute=row['minute'],
            firmware=row['firmware'],
            reading=row['reading'],
            pct=row['pct'],
            quality=row['quality'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "probes" WHERE "probe" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "probes" ORDER BY "probe"')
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
        source = ' FROM "probes" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "probe" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
