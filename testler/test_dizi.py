"""Dizi yönlendirmeleri, oynatma ölçümü ve ayrı topluluk kataloğu."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.error import HTTPError
import guncelle as app

ROOT=Path(app.__file__).parent
CHAIN=['dizilla.la','dizilla.so']
UID='MRC__Dizilla'
HASH="sha256-"+"a"*64
URL=app.raw("MRC","a"*40)+"Dizilla.cs3"

class Client:
    def __init__(self,locations,code=200,body=b'<title>Dizilla</title>/dizi/a'):
        self.locations=list(locations)
        self.urls=[]
        self.code,self.body=code,body
    def open(self,req,timeout):
        self.urls.append(req.full_url)
        if self.locations:
            raise HTTPError(req.full_url,301,'Move',{"Location":self.locations.pop(0)},BytesIO())
        f=BytesIO(self.body)
        f.code=self.code
        return f

class Routes(unittest.TestCase):
    def test_long_page_with_svg_title(self):
        page=b'<svg><title>logo</title></svg>'+b' '*365000+b'<title>Dizilla</title><a href="/dizi/1">'
        self.assertEqual(app.check_route(CHAIN,'dizilla',Client(['https://dizilla.so/'],body=page)),'ok')

    def test_verified_hops_only(self):
        path=['dizi90.life','dizi91.life','dizi92.life']
        self.assertEqual(app.check_route(path,'dizi.life',Client(['https://dizi91.life/'],403)),'limited')
        self.assertEqual(app.check_route(path,'dizi.life',Client([],403)),'network')
        self.assertEqual(app.check_route(path,'dizi.life',Client(['https://dizi92.life/'],
                         body=b'<title>Dizi.Life</title>/bolum')),'ok')
        self.assertEqual(app.check_route(path,'dizi.life',Client(['https://dizi93.life/'])),'domain')

    def test_player_marker_is_not_proof(self):
        candidate=dict(id=UID,state='verified',item=dict(fileHash=HASH),host=CHAIN[0],route=CHAIN)
        row=dict(id=UID,hash=HASH,host=CHAIN[0],site='ok',search='ok',detail='ok',
                 player='media3',video='ok',tried=0,reason='frame')
        self.assertEqual(app.observation(candidate,row)['video'],'unknown')
        row['tried']=1
        self.assertEqual(app.observation(candidate,row)['player'],'media3')
        row['redirect']='untrusted.org'
        self.assertEqual(app.observation(candidate,row)['video'],'review')

    def test_chain(self):
        c=Client(['https://dizilla.so/'])
        self.assertEqual(app.check_route(CHAIN,'dizilla',c),'ok')
        self.assertEqual(c.urls,['https://dizilla.la/','https://dizilla.so/'])

    def test_denial_is_not_video(self):
        for code in (403,429):
            self.assertEqual(app.check_route(CHAIN,'dizilla',Client(['https://dizilla.so/'],code)),'limited')
            first=Client([],code)
            self.assertEqual(app.check_route(CHAIN,'dizilla',first),'network')
            self.assertEqual(first.urls,['https://dizilla.la/'])

    def test_unapproved_locations_are_never_requested(self):
        for loc in ('https://new.org/','http://dizilla.so/','https://dizilla.so.attacker.org/',
                    'https://foo@dizilla.so/','https://dizilla.so:84/','https://dizilla.so/get.apk',
                    'https://dizilla.so/?ad=1','https://dizilla.la/','file:///etc/issue','https://127.0.0.1/'):
            with self.subTest(loc=loc):
                c=Client([loc])
                self.assertEqual(app.check_route(CHAIN,'dizilla',c),'domain')
                self.assertEqual(len(c.urls),1)

    def test_wrong_brand_and_backward_hop(self):
        for c in [Client(['https://dizilla.so/'],body=b'<title>Parked</title>/dizi/'),
                  Client(['https://dizilla.so/','https://dizilla.la/']),Client([])]:
            self.assertEqual(app.check_route(CHAIN,'dizilla',c),'domain')

    def fixture(self,why="no_result",host="dizilla.la",status="limited",fails=0):
        c=dict(id=UID,src="MRC",key="Dizilla",root="Dizilla",level=0,route=CHAIN,
               route_status=status,host="",state="verified",item=dict(fileHash=HASH,status=1,
               name="Dizilla",internalName="Dizilla",version=12,url=URL,repositoryUrl=app.SOURCES["MRC"],tvTypes=["TvSeries"]))
        row=dict(id=UID,hash=HASH,host=host,redirect="",site="unknown",search="fail",detail="unknown",
                 video="unknown",reason=why,tried=0)
        if why in ("frame","video"):
            row.update(site="ok",search="ok",detail="ok",tried=1,video="ok" if why=="frame" else "fail")
        old={"aday":{UID:dict(hash=HASH,hold=True,fails=fails,last=1800000000-21600)},
             "grup":{"Dizilla":dict(id=UID,high=12,off=True,ver=12)}}
        bundle=({},dict(pasif_esigi=2),{"Dizilla":[UID]},{UID:c},{},{})
        return app.resolve(bundle,old,[{**c["item"],"status":0}],{UID:row},1800000000,"2-1")

    def test_unmeasured_is_distinct_from_frame(self):
        rows,_,rep=self.fixture()
        self.assertEqual((rows[0]["status"],rep["cihaz"],rep["goruntu"]),(1,1,0))
        self.assertIn('doğrulanmadı',rows[0]["description"])
        self.assertEqual(rep["liste"][0]["kaynaklar"][0]["fails"],0)

    def test_foreign_domain_even_with_frame(self):
        rows,_,rep=self.fixture('frame','unexpected.org')
        self.assertEqual((rows[0]["status"],rep["inceleme"],rep["goruntu"]),(0,1,0))

    def test_episode_recovery(self):
        rows,_,rep=self.fixture('frame',CHAIN[-1],"ok",2)
        self.assertEqual((rows[0]["status"],rep["goruntu"],rep["cihaz"]),(1,1,0))

    def test_second_failure_is_not_trial(self):
        rows,_,rep=self.fixture('video',CHAIN[0],"ok",1)
        self.assertEqual((rows[0]["status"],rep["pasif"],rep["cihaz"]),(0,1,0))

    def test_separate_list(self):
        _,_,groups=app.settings(ROOT)
        self.assertFalse(any(app.forbidden(v) for ids in groups.values() for v in ids))
        self.assertNotIn("topluluk",str(app.read(ROOT/"repo.json",{})))
        self.assertEqual(app.read(ROOT/"topluluk.json",{})["pluginLists"],
                         [app.target("dizifilmcloud/seyir-tr","main")+"/topluluk-eklentileri.json"])
        self.assertIn('Kekik__DiziPalOriginal',groups['DiziPalOrijinal'])

    def test_community_pin(self):
        with TemporaryDirectory() as d:
            folder=Path(d)
            file=folder/'topluluk-eklentileri.json'
            before=app.read(ROOT/file.name,[])
            app.save(file,before)
            self.assertEqual(app.audit_community(folder,lambda url,lim:b"changed"),'off')
            self.assertEqual(app.read(file,[])[0]['status'],0)
            self.assertEqual(app.audit_community(folder,lambda url,lim:(_ for _ in ()).throw(OSError())),'network')
            self.assertEqual(app.read(file,[])[0]['status'],0)
            before[0]['url']='https://invalid.example/sample.apk'
            app.save(file,before)
            with self.assertRaises(ValueError):app.audit_community(folder,lambda *_:self.fail())

class SourceFallback(unittest.TestCase):
    rev="b"*40
    index=b'[{"internalName":"Test"}]'

    def fetch(self,live,code=403):
        def get(url):
            self.requests.append(url)
            if url==app.head_url("MRC"):
                raise HTTPError(url,code,"status",{},BytesIO())
            if url==app.raw("MRC","builds")+"plugins.json":return live
            if url==app.raw("MRC",self.rev)+"plugins.json":return self.index
            self.fail("Beklenmeyen istek")
        self.requests=[]
        return get

    def test_identical_index_uses_pinned_revision(self):
        for c in (403,429,503):
            rev,index=app.source_index("MRC",self.fetch(self.index,c),self.rev)
            self.assertEqual(rev,self.rev)
            self.assertEqual(list(index),["Test"])
            self.assertEqual(len(self.requests),3)

    def test_changed_index_never_falls_back(self):
        with self.assertRaisesRegex(ValueError,"değişmiş"):
            app.source_index("MRC",self.fetch(b'[{"internalName":"Other"}]'),self.rev)

    def test_missing_ref_and_invalid_revision_stop(self):
        for c,ref in [(404,self.rev),(429,"builds"),(403,None)]:
            with self.assertRaises(HTTPError):
                app.source_index("MRC",self.fetch(self.index,c),ref)
            self.assertEqual(self.requests,[app.head_url("MRC")])

if __name__=="__main__":
    unittest.main()
