"""干物成本检索的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class EnquiriesRecord:
    enquiry: str
    cultivar: str
    origins: list
    dry_kg: int
    minute: int
    ordered_lots: list
    retest: list
    costs: dict
    revisions: dict
    rev: int

    identity = 'enquiry'
    schema = """
CREATE TABLE IF NOT EXISTS "enquiries" (
    "enquiry" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("enquiry")) > 0),
    "cultivar" TEXT NOT NULL CHECK(length(trim("cultivar")) > 0),
    "origins" TEXT NOT NULL CHECK(json_valid("origins") AND json_type("origins") = 'array'),
    "dry_kg" INTEGER NOT NULL,
    "minute" INTEGER NOT NULL,
    "ordered_lots" TEXT NOT NULL CHECK(json_valid("ordered_lots") AND json_type("ordered_lots") = 'array'),
    "retest" TEXT NOT NULL CHECK(json_valid("retest") AND json_type("retest") = 'array'),
    "costs" TEXT NOT NULL CHECK(json_valid("costs") AND json_type("costs") = 'object'),
    "revisions" TEXT NOT NULL CHECK(json_valid("revisions") AND json_type("revisions") = 'object'),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "enquiries_cultivar" ON "enquiries"("cultivar", "enquiry");
"""

    def __post_init__(self):
        self.enquiry = check('enquiry', self.enquiry, str)
        self.cultivar = check('cultivar', self.cultivar, str)
        self.origins = check('origins', self.origins, list)
        self.dry_kg = check('dry_kg', self.dry_kg, int)
        self.minute = check('minute', self.minute, int)
        self.ordered_lots = check('ordered_lots', self.ordered_lots, list)
        self.retest = check('retest', self.retest, list)
        self.costs = check('costs', self.costs, dict)
        self.revisions = check('revisions', self.revisions, dict)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.enquiry, 'different_record')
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
            self.enquiry,
            self.cultivar,
            encode(self.origins),
            self.dry_kg,
            self.minute,
            encode(self.ordered_lots),
            encode(self.retest),
            encode(self.costs),
            encode(self.revisions),
            self.rev,
        )
        db.execute('''
            INSERT INTO "enquiries" ("enquiry", "cultivar", "origins", "dry_kg", "minute", "ordered_lots", "retest", "costs", "revisions", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("enquiry") DO UPDATE SET
                "cultivar" = excluded."cultivar",
                "origins" = excluded."origins",
                "dry_kg" = excluded."dry_kg",
                "minute" = excluded."minute",
                "ordered_lots" = excluded."ordered_lots",
                "retest" = excluded."retest",
                "costs" = excluded."costs",
                "revisions" = excluded."revisions",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            enquiry=row['enquiry'],
            cultivar=row['cultivar'],
            origins=decode(row['origins']),
            dry_kg=row['dry_kg'],
            minute=row['minute'],
            ordered_lots=decode(row['ordered_lots']),
            retest=decode(row['retest']),
            costs=decode(row['costs']),
            revisions=decode(row['revisions']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "enquiries" WHERE "enquiry" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "enquiries" ORDER BY "enquiry"')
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
        source = ' FROM "enquiries" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "enquiry" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
