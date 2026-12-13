"""测点量纲归一。业务写入与关联状态变更共享一个事务。"""

from domain.probes import ProbesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'probes'
COMMAND = 'sample'
TITLE = '测点量纲归一'
INPUTS = {
    'probe': 'str',
    'lot': 'str',
    'minute': 'int',
    'firmware': 'str',
    'reading': 'float',
}
OUTPUTS = ['pct', 'quality']


def apply(_u, body):
    shape(body, INPUTS)
    probe = check('probe', body['probe'], str)
    lot = check('lot', body['lot'], str)
    minute = check('minute', body['minute'], int)
    firmware = check('firmware', body['firmware'], str)
    reading = check('reading', body['reading'], float)
    one = _u.one
    old = _u.one(TABLE, probe)
    l = one('lots', lot)
    require(l and l['offered'], 'unlisted')
    require(minute >= 0, 'bad_minute')
    if old:
        require(old['lot'] == lot and minute > old['minute'], 'late_sample')
    scale = {'pct-v1': 1.0, 'permille-v2': 0.1}.get(firmware)
    pct = round(reading * scale, 3) if scale else 0.0
    quality = 'ok' if 45 <= pct <= 95 else 'discard'
    if scale is None:
        quality = 'unsupported'
    return _u.save(TABLE, {
        'probe': probe,
        'lot': lot,
        'minute': minute,
        'firmware': firmware,
        'reading': reading,
        'pct': pct,
        'quality': quality,
    })
