"""水分保守界。业务写入与关联状态变更共享一个事务。"""
import statistics
from domain.moistures import MoisturesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'moistures'
COMMAND = 'estimate'
TITLE = '水分保守界'
INPUTS = {
    'lot': 'str',
    'minute': 'int',
}
OUTPUTS = ['upper_pct', 'support', 'digest', 'trusted']


def apply(_u, body):
    shape(body, INPUTS)
    lot = check('lot', body['lot'], str)
    minute = check('minute', body['minute'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, lot)
    require(one('lots', lot) and minute >= 0, 'unknown_lot')
    require(not old or old['minute'] <= minute, 'estimate_regression')
    samples = [p for p in rows('probes') if p['lot'] == lot]
    digest = {p['probe']: p['rev'] for p in samples}
    points = [p['pct'] for p in samples if p['quality'] == 'ok' and 0 <= minute - p['minute'] <= 20]
    support = len(points)
    upper_pct, trusted = (95.0, False)
    if support >= 3:
        center = statistics.median(points)
        mad = statistics.median((abs(x - center) for x in points))
        trusted = mad <= 3.0
        if trusted:
            upper_pct = min(95.0, round(center + 1.5 * mad, 3))
    return _u.save(TABLE, {
        'lot': lot,
        'minute': minute,
        'upper_pct': upper_pct,
        'support': support,
        'digest': digest,
        'trusted': trusted,
    })
