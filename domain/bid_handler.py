"""询采锁价。业务写入与关联状态变更共享一个事务。"""

from domain.bids import BidsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'bids'
COMMAND = 'bid'
TITLE = '询采锁价'
INPUTS = {
    'bid_id': 'str',
    'enquiry': 'str',
    'lot': 'str',
    'minute': 'int',
}
OUTPUTS = ['dry_unit_cents']


def apply(_u, body):
    shape(body, INPUTS)
    bid_id = check('bid_id', body['bid_id'], str)
    enquiry = check('enquiry', body['enquiry'], str)
    lot = check('lot', body['lot'], str)
    minute = check('minute', body['minute'], int)
    one = _u.one
    rows = _u.rows
    save = _u.save
    old = _u.one(TABLE, bid_id)
    q = one('enquiries', enquiry)
    require(q and lot in q['ordered_lots'], 'not_priced')
    f, l = (one('moistures', lot), one('lots', lot))
    require(q['minute'] <= minute <= f['minute'] + 10, 'quote_expired')
    require([l['rev'], f['rev']] == q['revisions'][lot], 'price_changed')
    require({p['probe']: p['rev'] for p in rows('probes') if p['lot'] == lot} == f['digest'], 'reestimate')
    require(not old and l['offered'], 'already_held')
    dry_unit_cents = q['costs'][lot]
    l['offered'] = False
    save('lots', l)
    return _u.save(TABLE, {
        'bid_id': bid_id,
        'enquiry': enquiry,
        'lot': lot,
        'minute': minute,
        'dry_unit_cents': dry_unit_cents,
    })
