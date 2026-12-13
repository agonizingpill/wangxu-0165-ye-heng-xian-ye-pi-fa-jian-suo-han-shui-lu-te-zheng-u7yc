from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_compare_outcome(self):
        self.before(5)
        result = run(self.path, 'compare', {'enquiry': 'U', 'cultivar': '青心', 'origins': ['西岭'], 'dry_kg': 28, 'minute': 12})
        for column, expected in {'retest': ['春12']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'enquiries', 'U'))

    def test_enquiries_filter(self):
        self.before(6)
        items = query(self.path, 'enquiries', criteria={'enquiry': 'U'})
        self.assertEqual(1, items['total'])
        self.assertEqual('U', items['items'][0]['enquiry'])

    def test_compare_idempotent_retry(self):
        self.before(5)
        body = {'enquiry': 'U', 'cultivar': '青心', 'origins': ['西岭'], 'dry_kg': 28, 'minute': 12}
        result = run(self.path, 'compare', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'compare', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_compare_stale_write(self):
        self.before(6)
        self.denied('compare', {'enquiry': 'U', 'cultivar': '青心', 'origins': ['西岭'], 'dry_kg': 28, 'minute': 12}, 'outdated', expected=0)

    def test_enquiries_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'enquiries', 'U')
        versions = query(self.path, 'enquiries', 'U', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_enquiry(self):
        self.before(5)
        body = {'enquiry': 'U', 'cultivar': '青心', 'origins': ['西岭'], 'dry_kg': 28, 'minute': 12}
        del body['enquiry']
        self.denied('compare', body, 'missing')

    def test_bad_demand_after_5(self):
        self.before(5)
        self.denied('compare', {'enquiry': 'F', 'cultivar': '青心', 'origins': ['西岭'], 'dry_kg': 0, 'minute': 12}, 'bad_demand')

    def test_quote_frozen_after_10(self):
        self.before(10)
        self.denied('compare', {'enquiry': 'V', 'cultivar': '青心', 'origins': ['西岭'], 'dry_kg': 21, 'minute': 19}, 'quote_frozen')
