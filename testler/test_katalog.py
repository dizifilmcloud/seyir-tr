"""Ağ gerektirmeyen katalog testleri. Paketler bellekte üretilen test verileridir."""
from copy import deepcopy
import hashlib
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import guncelle as app

REV = "a" * 40

def package(key, version=3, extra=b"", dex=b"dex\n035\0"):
    output = BytesIO()
    with ZipFile(output, "w") as z:
        z.writestr("manifest.json", json.dumps({"name": key, "version": version,
                                               "pluginClassName": "unit.Example"}))
        z.writestr("classes.dex", dex + extra)
    return output.getvalue()

class Catalog(unittest.TestCase):
    def setUp(self):
        self.cfg = {"ad": "Seyir TR", "secim": {"MRC": ["Film"], "BTVault": ["SporTV"]}}
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.policy={"pasif_esigi":2,"yedekler":{"Film":{"BTVault":"Film"}},"onayli_alanlar":{}}
        self.files = {}
        self.rows = {}
        for src, keys in self.cfg["secim"].items():
            self.add(src, keys[0])
        self.add("BTVault","Film",version=1)

    def add(self, src, key, version=3, content=None):
        data = content if content is not None else package(key, version)
        folder = app.raw(src, REV)
        self.files[app.head_url(src)] = app.encode({"commit": {"sha": REV, "id": REV}})
        self.files[folder + key + ".cs3"] = data
        meta = dict(apiVersion=1, internalName=key, name=key, version=version, status=1, language="tr",
                    authors=["Author"], tvTypes=["Movie"], fileSize=len(data),
                    url=app.raw(src, "builds") + key + ".cs3",
                    fileHash="sha256-" + hashlib.sha256(data).hexdigest())
        self.rows.setdefault(folder + "plugins.json", {})[key] = meta
        return meta

    def meta(self, src="MRC", key="Film"):
        return self.rows[app.raw(src, REV) + "plugins.json"][key]

    def get(self, url, limit=0):
        if url in self.rows:
            return app.encode(list(self.rows[url].values()))
        if url not in self.files:
            raise OSError("çevrimdışı")
        return self.files[url]

    def bundle(self):
        app.save(self.folder/"ayarlar.json",self.cfg)
        app.save(self.folder/"esleme.json",self.policy)
        return app.collect_v2(self.folder,True,self.get)

    def step(self,mode="ok",backup="unknown",old=None,hours=0,host="film.net",run=None):
        if old:app.save(self.folder/"kayit.json",old[1])
        b=self.bundle()
        data={}
        for uid,v in (("MRC__Film",mode),("BTVault__Film",backup)):
            if v=="unknown" or "item" not in b[3][uid]:continue
            data[uid]=dict(id=uid,hash=b[3][uid]["item"]["fileHash"],host=host if uid.startswith("MRC") else "film.net",
                          site="ok",search="ok",detail="ok",video=v,reason="frame" if v=="ok" else "video",tried=1)
        return app.resolve(b,old[1] if old else {},old[0] if old else [],data,1800000000+hours*3600,run or str(hours))

    def film(self,res):
        return next(x for x in res[0] if x["internalName"]=="Film")

    def test_schema(self):
        rows,state,rep=self.step()
        self.assertEqual(rep["etkin"],2)
        self.assertEqual(rep["goruntu"],1)
        self.assertEqual(state["aday"]["MRC__Film"]["host"],"film.net")
        self.assertEqual(app.repository("X","https://site",2)["pluginLists"],["https://site/plugins.json"])
        self.assertIn(REV,rows[0]["url"])
        self.assertIn("İlk görüntü karesi",app.panel(rep))

    def test_primary_preferred(self):
        self.assertEqual(self.step("ok","ok")[1]["grup"]["Film"]["id"],"MRC__Film")

    def test_backup_even_lower_version_and_recovery(self):
        old=self.step()
        alt=self.step("fail","ok",old,6)
        self.assertEqual(alt[2]["yedek"],1)
        self.assertEqual(self.film(alt)["version"],-1)
        self.assertEqual(self.film(alt)["repositoryUrl"],app.SOURCES["BTVault"])
        keep=self.step("unknown","unknown",alt,12)
        self.assertEqual(self.film(keep)["version"],-1)
        self.assertEqual(keep[2]["goruntu"],0)
        back=self.step("ok","ok",keep,18)
        self.assertEqual(back[2]["yedek"],0)
        self.assertEqual(self.film(back)["repositoryUrl"],app.SOURCES["MRC"])
        self.add("MRC","Film",4)
        self.assertEqual(self.film(self.step("ok","ok",back,24))["version"],4)

    def test_no_backup_on_package_alone(self):
        once=self.step("fail","unknown",self.step(),6)
        self.assertEqual(once[2]["yedek"],0)
        self.assertEqual(self.film(once)["status"],1)
        twice=self.step("fail","unknown",once,12)
        self.assertEqual(self.film(twice)["status"],0)
        wait=self.step("unknown","unknown",twice,18)
        self.assertEqual(self.film(wait)["status"],0)
        self.assertEqual(self.film(self.step("ok","unknown",wait,24))["status"],1)

    def test_manual_retries_and_long_pause(self):
        a=self.step("fail")
        b=self.step("fail","unknown",a,1)
        self.assertEqual(self.film(b)["status"],1)
        c=self.step("fail","unknown",b,6,run="1")
        self.assertEqual(self.film(c)["status"],1)
        self.assertEqual(self.film(self.step("fail","unknown",c,26))["status"],1)

    def test_domain_change_rejected_then_approved(self):
        a=self.step()
        b=self.step("ok","unknown",a,6,"new.example.org")
        self.assertEqual(b[2]["inceleme"],1)
        self.assertEqual(self.film(b)["status"],0)
        self.assertEqual(b[1]["aday"]["MRC__Film"]["host"],"film.net")
        self.policy["onayli_alanlar"]["MRC__Film"]="new.example.org"
        self.assertEqual(self.film(self.step("ok","unknown",b,12,"new.example.org"))["status"],1)

    def test_redirect_holds_even_if_frame(self):
        item=self.bundle()[3]["MRC__Film"]
        d=dict(id=item["id"],hash=item["item"]["fileHash"],host="film.net",site="ok",search="ok",
               detail="ok",video="ok",reason="frame",tried=1,redirect="other.net")
        self.assertEqual(app.observation(item,d)["video"],"review")
        d.update(redirect="",tried=0)
        self.assertEqual(app.observation(item,d)["video"],"unknown")
        d.update(tried=1,hash="sha256-"+"c"*64)
        self.assertEqual(app.observation(item,d)["reason"],"new")

    def test_group_outage_protection(self):
        for s in ("MovieOne","MovieTwo","MovieThree"):
            self.cfg["secim"]["MRC"].append(s)
            self.add("MRC",s)
        a=self.step("fail")
        self.assertTrue(a[2]["koruma"])
        self.assertEqual(self.step("fail","unknown",a,6)[1]["aday"]["MRC__Film"]["fails"],0)

    def test_missing_majority_even_with_valid_frames(self):
        for k in ("One","Two","Three","Four","Five","Six"):
            self.cfg["secim"]["MRC"].append(k)
            self.add("MRC",k)
        bund=self.bundle()
        def sample(uid,v):
            return dict(id=uid,hash=bund[3][uid]["item"]["fileHash"],site="ok",search="ok",
                        detail="ok",video=v,reason="frame" if v=="ok" else "video",host="film.net",tried=1)
        obs={u:sample(u,"ok") for u in ("MRC__One","MRC__Two","MRC__Three")}
        obs["MRC__Four"]=sample("MRC__Four","fail")
        _,state,report=app.resolve(bund,{},[],obs,1800000000,"1")
        self.assertTrue(report["koruma"])
        self.assertEqual(state["aday"]["MRC__Four"]["fails"],0)
        obs["MRC__Five"]=sample("MRC__Five","ok")
        _,state,report=app.resolve(bund,{},[],obs,1800000000,"2")
        self.assertFalse(report["koruma"])
        self.assertEqual(state["aday"]["MRC__Four"]["fails"],1)

    def test_upstream_pause(self):
        old=self.step()
        self.meta()["status"]=0
        self.assertEqual(self.film(self.step(old=old,hours=6))["status"],0)
        self.assertEqual(self.step("unknown","ok",old,6)[2]["yedek"],1)

    def test_unavailable_repository_keeps_previous(self):
        old=self.step()
        del self.files[app.head_url("MRC")]
        a=self.step(old=old,hours=6)
        self.assertEqual(self.film(a)["fileHash"],self.film(old)["fileHash"])
        self.assertIsNone(a[2]["kaynaklar"]["MRC"])
        self.assertEqual(a[2]["goruntu"],0)

    def test_retry_only_transient_file_failure(self):
        get=self.get
        attempts=[]
        def partial(url,limit=0):
            if url.endswith(".cs3"):
                attempts.append(url)
                if url==app.raw("MRC",REV)+"Film.cs3" and attempts.count(url)==1:
                    raise TimeoutError()
                if url==app.raw("BTVault",REV)+"Film.cs3":
                    return b"broken"
            return get(url,limit)
        self.get=partial
        items=self.bundle()[3]
        self.assertEqual(items["MRC__Film"]["state"],"verified")
        self.assertEqual(items["BTVault__Film"]["state"],"broken")
        self.assertEqual(attempts.count(app.raw("MRC",REV)+"Film.cs3"),2)
        self.assertEqual(attempts.count(app.raw("BTVault",REV)+"Film.cs3"),1)
        self.assertEqual(attempts.count(app.raw("BTVault",REV)+"SporTV.cs3"),1)

    def test_inat_excluded(self):
        for k in ("InatBox","InatBoxBC","inat-tv","InatBoxProvider","İnat Box","INAT.TV","MRC-Naughty"):
            self.assertTrue(app.forbidden(k))
            self.cfg["secim"]["MRC"].append(k)
        self.assertEqual(len(self.bundle()[2]),2)
        self.assertFalse(app.allowed_host("inattv999.invalid"))
        self.assertFalse(app.allowed_host("example.inat-box.org"))
        self.assertFalse(app.allowed_host("xn--x1a.com"))
        self.assertFalse(app.allowed_host("127.0.0.1"))
        self.policy["yedekler"]["Film"]={"BTVault":"InatBox"}
        with self.assertRaises(ValueError):self.bundle()

    def test_unrelated_backup(self):
        self.policy["yedekler"]["Film"]={"BTVault":"Farkli"}
        with self.assertRaises(ValueError):self.bundle()

    def test_pinned_features(self):
        for field,val in (("url","https://example.org/Film.cs3"),("fileHash","sha256-"+"d"*64),
                          ("name","Inat Box"),("version",5),("tvTypes",["NSFW"])):
            with self.subTest(field=field):
                self.add("MRC","Film")[field]=val
                self.assertEqual(self.bundle()[3]["MRC__Film"]["state"],"broken")

    def test_changed_bytes_same_version(self):
        old=self.step()
        self.add("MRC","Film",3,package("Film",3,b"changed"))
        self.assertEqual(self.film(self.step(old=old,hours=6))["status"],0)

    def test_downgrade(self):
        old=self.step()
        self.add("MRC","Film",2)
        self.assertEqual(self.film(self.step(old=old,hours=6))["status"],0)

    def test_without_playback_keep_old_version(self):
        old=self.step()
        self.add("MRC","Film",4)
        self.assertEqual(self.film(self.step("unknown",old=old,hours=6))["version"],3)

    def test_bad_archive(self):
        self.add("MRC","Film",3,package("Film",3,dex=b"bad"))
        self.assertEqual(self.bundle()[3]["MRC__Film"]["state"],"broken")

    def test_invalid_paths(self):
        for k in ("../dizin","x/y","s%2ff","MRC-Naughty"):
            cfg=deepcopy(self.cfg)
            cfg["secim"]["MRC"].append(k)
            with self.assertRaises(ValueError):app.validate_config(cfg)
        for repo in ("A","A/../B","A/a?b","x/y/z"):
            with self.assertRaises(ValueError):app.target(repo,"main")

    def test_unique_measurements(self):
        f=self.folder/"test.json"
        app.save(f,{"run":"1-1","rows":[{"id":"X"}]})
        self.assertEqual(app.read_results(f,"2-1"),{})
        self.assertIn("X",app.read_results(f,"1-1"))
        app.save(f,{"run":"1-1","rows":[{"id":"X"},{"id":"X"}]})
        self.assertEqual(app.read_results(f,"1-1"),{})
        app.save(f,'{"run":"1-1","run":"1-1","rows":[]}')
        self.assertEqual(app.read_results(f,"1-1"),{})

    def test_record_new_unselected_but_no_auto_add(self):
        self.add("MRC","Yeni")
        r=self.step()
        self.assertEqual(r[2]["adaylar"]["MRC"],["Yeni"])
        self.assertEqual(len(r[0]),2)

    def visible(self, result, prior=None, now=1800000000):
        return app.installable(*result,prior or {},now)

    def test_public_downloads_never_include_disabled_or_unmeasured(self):
        old=self.step()
        self.assertEqual([p["internalName"] for p in self.visible(old)],["Film"])
        self.assertEqual(old[2]["gizli"],1)
        a=self.step("fail",old=old,hours=6)
        self.assertEqual(self.visible(a),[])
        self.assertEqual(a[2]["etkin"],0)
        b=self.step("fail",old=a,hours=12)
        self.assertTrue(any(p["status"]==0 for p in b[0]))
        self.assertEqual(self.visible(b),[])
        self.assertTrue(all(not x["secili"] for x in b[2]["liste"]))

    def test_hidden_returns_only_on_a_frame(self):
        a=self.step("fail")
        b=self.step("fail",old=a,hours=6)
        self.assertEqual(self.visible(b),[])
        b=([],b[1],b[2])
        c=self.step("unknown",old=b,hours=12)
        self.assertEqual(self.visible(c),[])
        d=self.step("unknown","ok",old=([],c[1],c[2]),hours=18)
        public=self.visible(d)
        self.assertEqual(len(public),1)
        self.assertEqual(public[0]["status"],1)
        self.assertEqual(public[0]["internalName"],"Film")
        self.assertEqual(public[0]["repositoryUrl"],app.SOURCES["BTVault"])
        self.assertEqual(d[2]["yedek"],1)
        e=self.step("ok","ok",old=(public,d[1],d[2]),hours=24)
        self.assertEqual(self.visible(e)[0]["repositoryUrl"],app.SOURCES["MRC"])

    def test_protection_for_recent_verified_package_only(self):
        old=self.step()
        self.visible(old)
        prev=old[1]["son_kare"]
        for hours,expect in [(6,1),(13,0)]:
            r=self.step("unknown",old=old,hours=hours)
            r[2]["koruma"]=True
            self.assertEqual(len(self.visible(r,prev,1800000000+hours*3600)),expect)
            self.assertEqual(r[2]["goruntu"],0)
            self.assertEqual(r[2]["korunan"],expect)
        r=self.step("fail",old=old,hours=6)
        r[2]["koruma"]=True
        self.assertEqual(self.visible(r,prev,1800021600),[])

    def test_mismatched_file_or_held_domain_excluded_from_public(self):
        for mode in ("hash","review","disabled","no_frame","trial"):
            a=self.step()
            p=self.film(a)
            r=next(x for x in a[2]["liste"] if x["ad"]=="Film")
            if mode=="hash":p["fileHash"]="sha256-"+"c"*64
            if mode=="review":r["kaynaklar"][0]["hold"]=True
            if mode=="disabled":p["status"]=0
            if mode=="no_frame":r["kaynaklar"][0]["tried"]=0
            if mode=="trial":r["durum"]="cihaz"
            self.assertEqual(self.visible(a),[])

    def test_real_publication_writes_clean_files(self):
        bun=self.bundle()
        item=bun[3]["MRC__Film"]["item"]
        obs=dict(id="MRC__Film",hash=item["fileHash"],site="ok",detail="ok",
                 search="ok",host="film.net",reason="frame",video="ok",tried=1)
        base=app.target("test/seyir","main")
        from unittest.mock import patch
        with patch.dict(app.os.environ,{"GITHUB_STEP_SUMMARY":""}):
            rep=app.publish(self.folder,bun,base,"10-1",1800000000,{obs["id"]:obs})
        self.assertEqual(rep["etkin"],1)
        self.assertEqual(app.read(self.folder/"repo.json",{})["pluginLists"],[base+"/plugins.json"])
        self.assertEqual([p["status"] for p in app.read(self.folder/"plugins.json",[])],[1])
        self.assertEqual(len(app.read(self.folder/"kayit.json",{})["aday"]),3)
        self.assertIn("İndirme listesinden gizlenenler",(self.folder/"KATALOG.md").read_text())

    def test_archive_is_exactly_pinned(self):
        self.cfg["secim"]["KekikArsiv"]=["UgurFilm"]
        r=self.add("KekikArsiv","UgurFilm")
        dest=app.raw("KekikArsiv",app.ARCHIVE_REV)
        orig=app.raw("KekikArsiv",REV)
        self.policy["arsiv_ozetleri"]={"UgurFilm":r.pop("fileHash")}
        self.rows[dest+"plugins.json"]=self.rows.pop(orig+"plugins.json")
        self.files[dest+"UgurFilm.cs3"]=self.files.pop(orig+"UgurFilm.cs3")
        index=self.get(dest+"plugins.json").encode()
        self.files[dest+"plugins.json"]=index
        del self.rows[dest+"plugins.json"]
        from unittest.mock import patch
        with patch.object(app,"ARCHIVE_INDEX",hashlib.sha256(index).hexdigest()):
            item=self.bundle()[3]["KekikArsiv__UgurFilm"]
            self.assertEqual(item["state"],"verified")
            self.assertIn(app.ARCHIVE_REV,item["item"]["url"])
            self.policy["arsiv_ozetleri"]["UgurFilm"]="sha256-"+"e"*64
            self.assertEqual(self.bundle()[3]["KekikArsiv__UgurFilm"]["state"],"broken")
            self.files[dest+"plugins.json"]=index+b" "
            with self.assertRaises(ValueError):
                app.source_index("KekikArsiv",self.get)
        self.policy["arsiv_ozetleri"].clear()
        with self.assertRaises(ValueError):self.bundle()

    def test_expected_movie_and_series_candidates(self):
        _,rules,groups=app.settings(Path(app.__file__).parent)
        self.assertIn("KekikArsiv__DiziBox",groups["DiziBox"])
        self.assertIn("BTVault__DiziBox",groups["DiziBox"])
        self.assertIn("KekikArsiv__FullHDFilm",groups["FullHDFilm"])
        self.assertIn("UlgenCS3__FullHDFilmizleseneProvider",groups["FullHDFilmizlesene"])
        self.assertNotIn("InatBox",rules["arsiv_ozetleri"])
        self.assertEqual(len(groups["DiziBox"]),len(set(groups["DiziBox"])))

if __name__=="__main__":
    unittest.main()
