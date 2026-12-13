from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_estimate_outcome(self):
        self.before(4)
        result = run(self.path, 'estimate', {'lot': '春12', 'minute': 11})
        for column, expected in {'trusted': False}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'moistures', '春12'))

    def test_moistures_filter(self):
        self.before(5)
        items = query(self.path, 'moistures', criteria={'lot': '春12'})
        self.assertEqual(1, items['total'])
        self.assertEqual('春12', items['items'][0]['lot'])

    def test_estimate_idempotent_retry(self):
        self.before(4)
        body = {'lot': '春12', 'minute': 11}
        result = run(self.path, 'estimate', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'estimate', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_estimate_stale_write(self):
        self.before(5)
        self.denied('estimate', {'lot': '春12', 'minute': 11}, 'outdated', expected=0)

    def test_moistures_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'moistures', '春12')
        versions = query(self.path, 'moistures', '春12', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_lot(self):
        self.before(4)
        body = {'lot': '春12', 'minute': 11}
        del body['lot']
        self.denied('estimate', body, 'missing')

    def test_estimate_regression_after_5(self):
        self.before(5)
        self.denied('estimate', {'lot': '春12', 'minute': 9}, 'estimate_regression')
