import unittest
from pathlib import Path
from web_dashboard.analytics import analyze,demo_data,json_safe

class AnalyticsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=demo_data(Path(__file__).resolve().parents[2])
    def test_dataset(self):
        d=analyze(self.data,{})
        self.assertEqual(d['quality']['rows'],73100)
        self.assertEqual(d['quality']['duplicate'],0)
        self.assertEqual(d['quality']['missingForecast'],673)
        self.assertEqual(d['summary']['products'],20)
        self.assertEqual(d['summary']['stores'],5)
        self.assertEqual(d['summary']['stock'],26476)
        self.assertEqual(d['summary']['sold'],9975582)
        json_safe(d)
    def test_date_only_changes_sales(self):
        full=analyze(self.data,{})
        short=analyze(self.data,{'start':'2022-01-01','end':'2022-01-31'})
        self.assertEqual(full['summary']['stock'],short['summary']['stock'])
        self.assertLess(short['summary']['sold'],full['summary']['sold'])
    def test_filters(self):
        d=analyze(self.data,{'stores':['S001'],'categories':['Clothing']})
        self.assertTrue(d['tables']['inventory'])
        self.assertTrue(all(r['store_id']=='S001' and r['category']=='Clothing' for r in d['tables']['inventory']))
    def test_invalid_filter(self):
        with self.assertRaises(ValueError): analyze(self.data,{'start':'2024-01-01','end':'2022-01-01'})
    def test_no_restock(self):
        data={**self.data,'restock':self.data['restock'].iloc[0:0]}
        d=analyze(data,{})
        self.assertFalse(d['summary']['restockAvailable'])
        self.assertEqual(d['tables']['restock'],[])
    def test_api_if_flask_installed(self):
        try: from web_dashboard.server import create_app
        except ModuleNotFoundError as e:
            if e.name=='flask': self.skipTest('Flask belum diinstal')
            raise
        client=create_app(demo=True,loader=lambda:self.data).test_client()
        self.assertEqual(client.get('/').status_code,200)
        self.assertEqual(client.get('/vendor/plotly.js').status_code,200)
        r=client.get('/api/dashboard?store=S001')
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json['summary']['stores'],1)
        self.assertEqual(client.get('/api/dashboard?threshold=200').status_code,400)

if __name__=='__main__': unittest.main()
