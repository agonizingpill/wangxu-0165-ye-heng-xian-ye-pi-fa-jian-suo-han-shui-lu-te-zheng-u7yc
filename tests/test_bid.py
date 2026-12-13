from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_bid_outcome(self):
        self.before(11)
        result = run(self.path, 'bid', {'bid_id': 'D', 'enquiry': 'V', 'lot': '春12', 'minute': 16})
        for column, expected in {'dry_unit_cents': 3600}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'bids', 'D'))

    def test_bids_filter(self):
        self.before(12)
        items = query(self.path, 'bids', criteria={'bid_id': 'D'})
        self.assertEqual(1, items['total'])
        self.assertEqual('D', items['items'][0]['bid_id'])

    def test_bid_idempotent_retry(self):
        self.before(11)
        body = {'bid_id': 'D', 'enquiry': 'V', 'lot': '春12', 'minute': 16}
        result = run(self.path, 'bid', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'bid', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_bid_stale_write(self):
        self.before(12)
        self.denied('bid', {'bid_id': 'D', 'enquiry': 'V', 'lot': '春12', 'minute': 16}, 'outdated', expected=0)

    def test_bids_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'bids', 'D')
        versions = query(self.path, 'bids', 'D', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_bid_id(self):
        self.before(11)
        body = {'bid_id': 'D', 'enquiry': 'V', 'lot': '春12', 'minute': 16}
        del body['bid_id']
        self.denied('bid', body, 'missing')

    def test_not_priced_after_8(self):
        self.before(8)
        self.denied('bid', {'bid_id': 'A', 'enquiry': 'U', 'lot': '春12', 'minute': 14}, 'not_priced')

    def test_not_priced_after_6(self):
        self.before(6)
        self.denied('bid', {'bid_id': 'B', 'enquiry': 'U', 'lot': '春12', 'minute': 13}, 'not_priced')

    def test_quote_expired_after_10(self):
        self.before(10)
        self.denied('bid', {'bid_id': 'C', 'enquiry': 'V', 'lot': '春12', 'minute': 25}, 'quote_expired')
