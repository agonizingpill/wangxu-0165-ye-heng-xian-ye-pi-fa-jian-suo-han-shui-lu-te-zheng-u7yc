from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_sample_outcome(self):
        self.before(1)
        result = run(self.path, 'sample', {'probe': 'P', 'lot': '春12', 'minute': 10, 'firmware': 'pct-v1', 'reading': 75.0})
        for column, expected in {'pct': 75.0}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'probes', 'P'))

    def test_probes_filter(self):
        self.before(2)
        items = query(self.path, 'probes', criteria={'probe': 'P'})
        self.assertEqual(1, items['total'])
        self.assertEqual('P', items['items'][0]['probe'])

    def test_sample_idempotent_retry(self):
        self.before(1)
        body = {'probe': 'P', 'lot': '春12', 'minute': 10, 'firmware': 'pct-v1', 'reading': 75.0}
        result = run(self.path, 'sample', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'sample', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_sample_stale_write(self):
        self.before(2)
        self.denied('sample', {'probe': 'P', 'lot': '春12', 'minute': 10, 'firmware': 'pct-v1', 'reading': 75.0}, 'outdated', expected=0)

    def test_probes_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'probes', 'P')
        versions = query(self.path, 'probes', 'P', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_probe(self):
        self.before(1)
        body = {'probe': 'P', 'lot': '春12', 'minute': 10, 'firmware': 'pct-v1', 'reading': 75.0}
        del body['probe']
        self.denied('sample', body, 'missing')

    def test_late_sample_after_2(self):
        self.before(2)
        self.denied('sample', {'probe': 'P', 'lot': '春12', 'minute': 10, 'firmware': 'pct-v1', 'reading': 74.0}, 'late_sample')
