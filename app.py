import csv, io, os, secrets, sqlite3, threading, time
from pathlib import Path
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template, request, session, Response

os.umask(0o077)
BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
DATA.mkdir(mode=0o700, exist_ok=True)
app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Strict', MAX_CONTENT_LENGTH=8*1024*1024)
LOCK = threading.RLock()
MAX_AGE = 900
state = dict(client=None, owner=None, account=None, followers={}, following={}, scanned=0, complete=False, blocked=False, follower_complete=False, expected=None, warning=None, job=None)


def db():
    conn = sqlite3.connect(DATA/'manager.sqlite3')
    conn.execute('CREATE TABLE IF NOT EXISTS protected (account TEXT, uid TEXT, PRIMARY KEY(account,uid))')
    conn.execute('CREATE TABLE IF NOT EXISTS history (account TEXT, uid TEXT, username TEXT, at TEXT, result TEXT)')
    return conn


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def error(message, status=400):
    return jsonify(error=message), status


def reset_scan():
    state.update(followers={}, following={}, scanned=0, complete=False, follower_complete=False, expected=None, warning=None)


def reset():
    reset_scan()
    state.update(client=None, owner=None, account=None, blocked=False, job=None)


def protected():
    with db() as c:
        return {r[0] for r in c.execute('SELECT uid FROM protected WHERE account=?',(state['account']['id'],))}


def rows():
    white = protected()
    return [dict(u, mutual=True if k in state['followers'] else False if state['follower_complete'] else None, protected=k in white) for k,u in sorted(state['following'].items(),key=lambda kv:kv[1]['username'].lower())]


def job_active():
    return bool(state['job'] and state['job']['running'])


def job_view():
    j=state['job']
    return dict(j) if j else None


def status():
    if not state['account'] or state['owner'] != session.get('csrf'):
        return dict(account=None, rows=[], followers=0, following=0, nonmutual=0, ready=False, complete=False, blocked=False, history=[], job=None)
    r = rows()
    with db() as c:
        history = [dict(username=x[0], at=x[1], result=x[2]) for x in c.execute('SELECT username,at,result FROM history WHERE account=? ORDER BY rowid DESC LIMIT 100',(state['account']['id'],))]
    return dict(account=state['account'], rows=r, followers=len(state['followers']), following=len(r), nonmutual=sum(x['mutual'] is False for x in r), ready=bool(state['scanned']) and state['follower_complete'] and not state['blocked'] and time.time()-state['scanned']<MAX_AGE, complete=state['complete'], blocked=state['blocked'], scanned=state['scanned'], history=history, expected=state['expected'], follower_complete=state['follower_complete'], warning=state['warning'], job=job_view())


def new_client():
    from instagrapi import Client
    cl = Client()
    # Keep the library default pacing; request_timeout is not an HTTP-only timeout.
    def manual_challenge(*args, **kwargs):
        from instagrapi.exceptions import ChallengeRequired
        raise ChallengeRequired('Manual verification required in Instagram')
    cl.challenge_code_handler = manual_challenge
    return cl


def failure(exc):
    name = type(exc).__name__
    messages = {'TwoFactorRequired':'İki faktörlü doğrulama kodunu girerek tekrar giriş yap.', 'BadPassword':'Giriş reddedildi. Kullanıcı adı ve şifreni kontrol et.', 'ChallengeRequired':'Instagram doğrulama istiyor. Resmî uygulamada doğrulamayı tamamla; burada işlem durduruldu.', 'PleaseWaitFewMinutes':'Instagram bekleme uyarısı verdi. İşlem durduruldu.', 'FeedbackRequired':'Instagram işlemi kısıtladı. İşlem durduruldu.', 'LoginRequired':'Oturum geçersiz. Resmî uygulamada hesabını kontrol et.', 'RateLimitError':'Instagram istek sınırı bildirdi. İşlem durduruldu.', 'ClientThrottledError':'Instagram istek sınırı bildirdi. İşlem durduruldu.'}
    return messages.get(name, f'İşlem tamamlanamadı ({name}). Instagram uygulamasından hesabını kontrol et. Otomatik tekrar yapılmadı.')


@app.before_request
def guard():
    if request.host not in ('127.0.0.1:5000','localhost:5000'):
        return error('Yalnızca yerel bağlantı kabul edilir.',403)
    if request.method=='POST':
        if request.headers.get('Origin') not in (None,'http://127.0.0.1:5000','http://localhost:5000'):
            return error('Geçersiz kaynak.',403)
        if not session.get('csrf') or not secrets.compare_digest(request.headers.get('X-CSRF-Token',''),session['csrf']):
            return error('Oturum güvenlik anahtarı geçersiz. Sayfayı yenile.',403)
        if not request.is_json:
            return error('JSON gerekli.',415)


@app.after_request
def headers(r):
    r.headers['Cache-Control']='no-store'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['X-Frame-Options']='DENY'
    r.headers['Referrer-Policy']='no-referrer'
    r.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return r


@app.get('/')
def home():
    if not session.get('csrf'):
        session['csrf']=secrets.token_hex(32)
    return render_template('index.html', csrf=session['csrf'])


@app.get('/api/status')
def get_status():
    with LOCK:
        return jsonify(status())


def owns():
    return state['client'] is not None and state['owner']==session.get('csrf')


@app.post('/api/login')
def login():
    d=request.get_json(silent=True) or {}
    if not isinstance(d,dict): return error('Geçersiz veri.')
    username=str(d.get('username','')).strip(); password=d.get('password',''); code=str(d.get('code','')).strip()
    if not username or not isinstance(password,str) or not password: return error('Kullanıcı adı ve şifre gerekli.')
    if code and (not code.isdigit() or len(code)!=6): return error('Altı haneli 2FA kodu gir.')
    with LOCK:
        if state['client'] and not owns(): return error('Başka bir yerel oturum açık. Termux uygulamasını yeniden başlat.',409)
        if owns(): return error('Önce mevcut oturumu kapat.',409)
        reset()
        try:
            cl=new_client()
            if not cl.login(username,password,verification_code=code): return error('Giriş doğrulanamadı.')
            if not cl.user_id: return error('Hesap kimliği alınamadı.')
            state.update(client=cl,owner=session['csrf'],account={'id':str(cl.user_id),'username':str(cl.username or username)})
            return jsonify(status())
        except Exception as exc:
            reset(); return error(failure(exc), 400)
        finally:
            password=None


@app.post('/api/logout')
def logout():
    with LOCK:
        if owns() and job_active(): return error('Önce yürüyen işlemi durdur ve bitmesini bekle.',409)
        if owns(): reset()
        return jsonify(status())


def normalize(users):
    return {str(u.pk): {'id':str(u.pk),'username':str(u.username),'name':str(u.full_name or '')} for u in users.values()}


@app.post('/api/scan')
def scan():
    with LOCK:
        if not owns(): return error('Önce giriş yap.',401)
        if job_active(): return error('İşlem devam ediyor.',409)
        if state['blocked']: return error('Oturum durduruldu. Instagram hesabını kontrol et ve oturumu kapat.',409)
        reset_scan()
        try:
            cl=state['client']; uid=state['account']['id']
            info=cl.user_info(uid,use_cache=False)
            f=normalize(cl.user_followers(uid,amount=0,use_cache=False)); g=normalize(cl.user_following(uid,amount=0,use_cache=False))
            expected=(info.follower_count,info.following_count)
            follower_complete=len(f)==expected[0]
            complete=(len(f),len(g))==expected
            warning=None
            if not complete:
                warning=f'Kısmi analiz: takipçi {len(f)}/{expected[0]}, takip edilen {len(g)}/{expected[1]}. '
                warning+=('Takipçi sayısı eşleşiyor. Yalnızca alınan hesaplar listelendi; seçilenler işlemden önce doğrulanacak.' if follower_complete else 'Takipçi listesi doğrulanamadı; geri takip durumu belirsiz ve çıkarma kapalı.')
            state.update(followers=f,following=g,scanned=time.time(),complete=complete,follower_complete=follower_complete,expected=expected,warning=warning)
            return jsonify(status())
        except Exception as exc:
            state['blocked']=True
            return error(failure(exc),409)


@app.post('/api/protect')
def protect():
    d=request.get_json(silent=True) or {}
    if not isinstance(d,dict): return error('Geçersiz veri.')
    uid=str(d.get('id','')); value=d.get('value')
    with LOCK:
        if not owns(): return error('Önce giriş yap.',401)
        if job_active(): return error('İşlem devam ediyor.',409)
        if uid not in state['following'] or not isinstance(value,bool): return error('Geçersiz hesap.')
        account=state['account']['id']
        with db() as c:
            if value: c.execute('INSERT OR IGNORE INTO protected VALUES (?,?)',(account,uid))
            else: c.execute('DELETE FROM protected WHERE account=? AND uid=?',(account,uid))
        return jsonify(status())


def finish_job(j, reason=None):
    j.update(running=False, current=None, stopped=reason, finished=time.time())


def run_job(j, ids, cl, account):
    # All Instagram requests are serial; the lock is never held during network I/O.
    try:
        for uid in ids:
            with LOCK:
                if j['cancel']:
                    finish_job(j, 'Kullanıcı durdurdu. Kalan hesaplara işlem yapılmadı.')
                    return
                username=state['following'][uid]['username']
                j.update(current=username, phase='Takip ilişkisi doğrulanıyor', updated=time.time())
            try:
                relation=cl.user_friendship_v1(uid)
                fields=getattr(relation,'model_fields_set',None)
                if relation is None or (fields is not None and not {'following','followed_by'}<=fields):
                    raise RuntimeError('Unverified relationship')
                if getattr(relation,'following',None) is not True or getattr(relation,'followed_by',None) is not False:
                    with LOCK:
                        state['scanned']=0; state['complete']=False
                        finish_job(j, f'@{username}: takip ilişkisi değişmiş veya doğrulanamadı. Yeniden analiz et.')
                    return
                with LOCK:
                    if j['cancel']:
                        finish_job(j, 'Kullanıcı durdurdu. Kalan hesaplara işlem yapılmadı.')
                        return
                    j.update(phase='Takipten çıkarılıyor', updated=time.time())
                if not cl.user_unfollow(uid): raise RuntimeError('Unconfirmed')
                with LOCK:
                    del state['following'][uid]
                    if state['expected'] is not None:
                        a,b=state['expected']; state['expected']=(a,max(0,b-1))
                        if state['warning']:
                            state['warning']=f'Kısmi analiz: takipçi {len(state["followers"])}/{a}, takip edilen {len(state["following"])}/{max(0,b-1)}. Yalnızca alınan hesaplar listelendi.'
                    j['done']+=1; j['remaining']-=1; j['updated']=time.time()
                    with db() as c: c.execute('INSERT INTO history VALUES (?,?,?,?,?)',(account,uid,username,now(),'Başarılı'))
            except Exception as exc:
                with LOCK:
                    state['blocked']=True; state['complete']=False
                    finish_job(j, f'@{username}: '+failure(exc)+' Sonucu Instagram üzerinden doğrula.')
                return
        with LOCK: finish_job(j)
    except Exception as exc:
        with LOCK:
            state['blocked']=True; state['complete']=False
            finish_job(j, failure(exc))


@app.post('/api/unfollow')
def unfollow():
    d=request.get_json(silent=True) or {}
    if not isinstance(d,dict): return error('Geçersiz veri.')
    ids=d.get('ids')
    if not isinstance(ids,list) or not ids or not all(isinstance(x,str) for x in ids) or len(set(ids))!=len(ids) or d.get('confirmed') is not True:
        return error('Farklı hesaplar seç ve işlemi onayla.')
    with LOCK:
        if not owns(): return error('Önce giriş yap.',401)
        if job_active(): return error('Zaten devam eden bir işlem var.',409)
        if not status()['ready']: return error('Güncel analiz ve doğrulanmış takipçi sayısı gerekli; varsa kısıtlamayı kontrol et.',409)
        allowed=set(state['following'])-set(state['followers'])-protected()
        if not set(ids)<=allowed: return error('Seçimde korunan, karşılıklı veya geçersiz hesap var.',409)
        j=dict(id=secrets.token_hex(12),running=True,total=len(ids),done=0,remaining=len(ids),current=None,phase='Başlatılıyor',cancel=False,stopped=None,updated=time.time(),finished=None)
        state['job']=j
        t=threading.Thread(target=run_job,args=(j,tuple(ids),state['client'],state['account']['id']),daemon=True)
        try: t.start()
        except RuntimeError:
            finish_job(j,'İşlem başlatılamadı.'); return error('İşlem başlatılamadı.',500)
        return jsonify(job=job_view()),202


@app.post('/api/stop')
def stop_job():
    with LOCK:
        if not owns(): return error('Önce giriş yap.',401)
        if job_active(): state['job']['cancel']=True
        return jsonify(job=job_view())


@app.get('/api/export')
def export():
    with LOCK:
        if not owns(): return error('Önce giriş yap.',401)
        if not state['complete']: return error('Önce eksiksiz analiz yap.',409)
        out=io.StringIO(); writer=csv.writer(out); writer.writerow(['kullanici_adi','ad','karsilikli','korunan'])
        def safe(v): return "'"+v if v.startswith(('=','+','-','@','\t','\r','\n')) else v
        for r in rows(): writer.writerow([safe(r['username']),safe(r['name']),int(r['mutual']),int(r['protected'])])
        return Response('\ufeff'+out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=instagram-listesi.csv'})


if __name__=='__main__':
    app.run(host='127.0.0.1',port=5000,debug=False,threaded=True)
