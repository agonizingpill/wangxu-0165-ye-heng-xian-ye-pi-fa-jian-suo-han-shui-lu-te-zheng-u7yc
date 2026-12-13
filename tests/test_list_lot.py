from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_list_lot_outcome(self):
        self.before(0)
        result = run(self.path, 'list_lot', {'lot': '春12', 'origin': '西岭', 'cultivar': '青心', 'kilos': 120, 'cents_per_kg': 900, 'offered': True})
        for column, expected in {'kilos': 120}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'lots', '春12'))

    def test_lots_filter(self):
        self.before(1)
        items = query(self.path, 'lots', criteria={'lot': '春12'})
        self.assertEqual(1, items['total'])
        self.assertEqual('春12', items['items'][0]['lot'])

    def test_list_lot_idempotent_retry(self):
        self.before(0)
        body = {'lot': '春12', 'origin': '西岭', 'cultivar': '青心', 'kilos': 120, 'cents_per_kg': 900, 'offered': True}
        result = run(self.path, 'list_lot', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'list_lot', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_list_lot_stale_write(self):
        self.before(1)
        self.denied('list_lot', {'lot': '春12', 'origin': '西岭', 'cultivar': '青心', 'kilos': 120, 'cents_per_kg': 900, 'offered': True}, 'outdated', expected=0)

    def test_lots_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'lots', '春12')
        versions = query(self.path, 'lots', '春12', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_lot(self):
        self.before(0)
        body = {'lot': '春12', 'origin': '西岭', 'cultivar': '青心', 'kilos': 120, 'cents_per_kg': 900, 'offered': True}
        del body['lot']
        self.denied('list_lot', body, 'missing')

    def test_lot_identity_after_1(self):
        self.before(1)
        self.denied('list_lot', {'lot': '春12', 'origin': '南山', 'cultivar': '青心', 'kilos': 120, 'cents_per_kg': 900, 'offered': True}, 'lot_identity')

    def test_bid_locked_after_12(self):
        self.before(12)
        self.denied('list_lot', {'lot': '春12', 'origin': '西岭', 'cultivar': '青心', 'kilos': 130, 'cents_per_kg': 900, 'offered': True}, 'bid_locked')
