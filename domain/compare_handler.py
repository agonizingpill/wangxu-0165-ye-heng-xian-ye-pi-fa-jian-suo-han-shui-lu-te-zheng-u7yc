"""干物成本检索。业务写入与关联状态变更共享一个事务。"""

from domain.enquiries import EnquiriesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'enquiries'
COMMAND = 'compare'
TITLE = '干物成本检索'
INPUTS = {
    'enquiry': 'str',
    'cultivar': 'str',
    'origins': 'list',
    'dry_kg': 'int',
    'minute': 'int',
}
OUTPUTS = ['ordered_lots', 'retest', 'costs', 'revisions']


def apply(_u, body):
    shape(body, INPUTS)
    enquiry = check('enquiry', body['enquiry'], str)
    cultivar = check('cultivar', body['cultivar'], str)
    origins = check('origins', body['origins'], list)
    dry_kg = check('dry_kg', body['dry_kg'], int)
    minute = check('minute', body['minute'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, enquiry)
    require(dry_kg > 0 and minute >= 0, 'bad_demand')
    require(not old, 'quote_frozen')
    costs, revisions, retest = ({}, {}, [])
    for l in rows('lots'):
        code = l['lot']
        if not l['offered'] or l['cultivar'] != cultivar or l['origin'] not in origins:
            continue
        f = one('moistures', code)
        stamps = {p['probe']: p['rev'] for p in rows('probes') if p['lot'] == code}
        if not f or not f['trusted'] or f['digest'] != stamps or (not 0 <= minute - f['minute'] <= 10):
            retest.append(code)
            continue
        fraction = 100000 - round(f['upper_pct'] * 1000)
        if fraction * l['kilos'] >= dry_kg * 100000:
            costs[code] = (l['cents_per_kg'] * 100000 + fraction - 1) // fraction
            revisions[code] = [l['rev'], f['rev']]
    ordered_lots = sorted(costs, key=lambda code: (costs[code], code))
    return _u.save(TABLE, {
        'enquiry': enquiry,
        'cultivar': cultivar,
        'origins': origins,
        'dry_kg': dry_kg,
        'minute': minute,
        'ordered_lots': ordered_lots,
        'retest': retest,
        'costs': costs,
        'revisions': revisions,
    })
