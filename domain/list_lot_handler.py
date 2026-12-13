"""鲜叶挂牌。业务写入与关联状态变更共享一个事务。"""

from domain.lots import LotsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'lots'
COMMAND = 'list_lot'
TITLE = '鲜叶挂牌'
INPUTS = {
    'lot': 'str',
    'origin': 'str',
    'cultivar': 'str',
    'kilos': 'int',
    'cents_per_kg': 'int',
    'offered': 'bool',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    lot = check('lot', body['lot'], str)
    origin = check('origin', body['origin'], str)
    cultivar = check('cultivar', body['cultivar'], str)
    kilos = check('kilos', body['kilos'], int)
    cents_per_kg = check('cents_per_kg', body['cents_per_kg'], int)
    offered = check('offered', body['offered'], bool)
    rows = _u.rows
    old = _u.one(TABLE, lot)
    require(0 < kilos <= 50000 and 0 < cents_per_kg <= 100000000, 'bad_lot')
    if old:
        require(old['origin'] == origin and old['cultivar'] == cultivar, 'lot_identity')
        require(not any((b['lot'] == lot for b in rows('bids'))), 'bid_locked')
    return _u.save(TABLE, {
        'lot': lot,
        'origin': origin,
        'cultivar': cultivar,
        'kilos': kilos,
        'cents_per_kg': cents_per_kg,
        'offered': offered,
    })
