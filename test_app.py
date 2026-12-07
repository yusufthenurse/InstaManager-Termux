import tempfile, unittest, time, threading
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import app as m

def u(i): return NS(pk=i, username=f'user{i}',full_name=f'User {i}')
class Fake:
    user_id=100; username='tester'
    def __init__(self): self.fail=False; self.calls=[]; self.mismatch=False; self.following_mismatch=False; self.relation=NS(following=True,followed_by=False)
    def login(self,*a,**kw): return True
    def user_info(self,*a,**kw): return NS(follower_count=2 if self.mismatch else 1, following_count=7 if self.following_mismatch else 3)
    def user_followers(self,*a,**kw): return {1:u(1)}
    def user_following(self,*a,**kw): return {i:u(i) for i in (1,2,3)}
    def user_friendship_v1(self,i): return self.relation
    def user_unfollow(self,i): self.calls.append(i); return not self.fail
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.old=m.DATA; m.DATA=Path(self.temp.name);m.reset();self.fake=Fake();self.patch=patch.object(m,'new_client',return_value=self.fake);self.patch.start();self.c=m.app.test_client();self.base='http://127.0.0.1:5000';self.c.get('/',base_url=self.base)
        with self.c.session_transaction(base_url=self.base) as s:self.csrf=s['csrf']
    def tearDown(self):m.reset();self.patch.stop();m.DATA=self.old;self.temp.cleanup()
    def post(self,p,d=None):return self.c.post('/api/'+p,base_url=self.base,json=d or {},headers={'X-CSRF-Token':self.csrf})
    def job(self,ids):
        r=self.post('unfollow', {'ids':ids,'confirmed':True}); self.assertEqual(r.status_code,202)
        end=time.monotonic()+5
        while time.monotonic()<end:
            status=self.c.get('/api/status',base_url=self.base).json
            if not status['job']['running']: return status
            time.sleep(.01)
        self.fail('Job did not finish')
    def login(self):self.assertEqual(self.post('login',{'username':'tester','password':'secret'}).status_code,200)
    def scan(self):self.login();r=self.post('scan');self.assertEqual(r.status_code,200);self.assertEqual(r.json['nonmutual'],2)
    def test_scan_and_unfollow(self):
        self.scan();r=self.job(['2']);self.assertEqual(r['job']['done'],1);self.assertEqual(r['following'],2);self.assertEqual(len(r['history']),1)
    def test_protected_and_mutual(self):
        self.scan();self.post('protect',{'id':'2','value':True});r=self.post('unfollow',{'ids':['1','2'],'confirmed':True});self.assertEqual(r.status_code,409);self.assertEqual(self.fake.calls,[])
    def test_mismatch(self):
        self.login();self.fake.mismatch=True;r=self.post('scan');self.assertEqual(r.status_code,200);self.assertFalse(r.json['ready']);self.assertIsNone(r.json['rows'][1]['mutual']);self.assertEqual(self.post('unfollow',{'ids':['2'],'confirmed':True}).status_code,409)
    def test_following_mismatch(self):
        self.login();self.fake.following_mismatch=True;r=self.post('scan');self.assertEqual(r.status_code,200);self.assertFalse(r.json['complete']);self.assertTrue(r.json['ready']);self.assertEqual(len(r.json['rows']),3);self.assertEqual(r.json['nonmutual'],2);self.assertTrue(r.json['warning']);self.assertEqual(self.job(['2'])['job']['done'],1)
    def test_live_mutual(self):
        self.scan();self.fake.relation=NS(following=True,followed_by=True);r=self.job(['2']);self.assertEqual(r['job']['done'],0);self.assertFalse(r['ready']);self.assertEqual(self.fake.calls,[])
    def test_live_unknown(self):
        self.scan();self.fake.relation=None;r=self.job(['2']);self.assertTrue(r['blocked']);self.assertEqual(self.fake.calls,[])
    def test_stop_on_failure(self):
        self.scan();self.fake.fail=True;r=self.job(['2','3']);self.assertEqual(self.fake.calls,['2']);self.assertTrue(r['blocked']);self.assertEqual(r['job']['remaining'],2)
    def test_csrf_and_confirmation(self):
        self.scan();self.assertEqual(self.c.post('/api/logout',base_url=self.base,json={}).status_code,403);self.assertEqual(self.post('unfollow',{'ids':['2']}).status_code,400)
    def test_export_logout(self):
        self.scan();r=self.c.get('/api/export',base_url=self.base);self.assertIn('user2',r.get_data(as_text=True));self.assertIsNone(self.post('logout').json['account']);self.assertEqual(self.post('scan').status_code,401)
    def test_more_than_ten(self):
        self.scan()
        with m.LOCK: m.state['following'].update(m.normalize({i:u(i) for i in range(4,16)}))
        r=self.job([str(i) for i in range(2,16)]);self.assertEqual(r['job']['done'],14)
    def test_poll_and_cancel(self):
        self.scan(); entered=threading.Event(); release=threading.Event()
        def relation(i):
            entered.set();release.wait(3);return NS(following=True,followed_by=False)
        self.fake.user_friendship_v1=relation
        try:
            self.assertEqual(self.post('unfollow',{'ids':['2','3'],'confirmed':True}).status_code,202)
            self.assertTrue(entered.wait(1))
            self.assertTrue(self.c.get('/api/status',base_url=self.base).json['job']['running'])
            self.assertEqual(self.post('unfollow',{'ids':['2'],'confirmed':True}).status_code,409)
            self.assertTrue(self.post('stop').json['job']['cancel'])
        finally: release.set()
        end=time.monotonic()+5
        while m.job_active() and time.monotonic()<end: time.sleep(.01)
        self.assertFalse(m.job_active());self.assertEqual(self.fake.calls,[])
if __name__=='__main__':unittest.main()
