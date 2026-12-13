"""鲜叶挂牌的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class LotsRecord:
    lot: str
    origin: str
    cultivar: str
    kilos: int
    cents_per_kg: int
    offered: bool
    rev: int

    identity = 'lot'
    schema = """
CREATE TABLE IF NOT EXISTS "lots" (
    "lot" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("lot")) > 0),
    "origin" TEXT NOT NULL CHECK(length(trim("origin")) > 0),
    "cultivar" TEXT NOT NULL CHECK(length(trim("cultivar")) > 0),
    "kilos" INTEGER NOT NULL,
    "cents_per_kg" INTEGER NOT NULL,
    "offered" INTEGER NOT NULL CHECK("offered" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "lots_origin" ON "lots"("origin", "lot");
CREATE INDEX IF NOT EXISTS "lots_cultivar" ON "lots"("cultivar", "lot");
"""

    def __post_init__(self):
        self.lot = check('lot', self.lot, str)
        self.origin = check('origin', self.origin, str)
        self.cultivar = check('cultivar', self.cultivar, str)
        self.kilos = check('kilos', self.kilos, int)
        self.cents_per_kg = check('cents_per_kg', self.cents_per_kg, int)
        self.offered = check('offered', self.offered, bool)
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
            self.origin,
            self.cultivar,
            self.kilos,
            self.cents_per_kg,
            self.offered,
            self.rev,
        )
        db.execute('''
            INSERT INTO "lots" ("lot", "origin", "cultivar", "kilos", "cents_per_kg", "offered", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("lot") DO UPDATE SET
                "origin" = excluded."origin",
                "cultivar" = excluded."cultivar",
                "kilos" = excluded."kilos",
                "cents_per_kg" = excluded."cents_per_kg",
                "offered" = excluded."offered",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            lot=row['lot'],
            origin=row['origin'],
            cultivar=row['cultivar'],
            kilos=row['kilos'],
            cents_per_kg=row['cents_per_kg'],
            offered=bool(row['offered']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "lots" WHERE "lot" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "lots" ORDER BY "lot"')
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
        source = ' FROM "lots" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "lot" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
