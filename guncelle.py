#!/usr/bin/env python3
"""Seyir TR • CloudStream için seçilmiş paketleri doğrula ve dizin oluştur. Python 3.10+"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

# Paket adreslerini uzaktaki metinden izlemek yerine sabit kaynaklardan üretiyoruz.
SOURCES = {
    "MRC": "https://github.com/lepotane/MRC-builds",
    "BTVault": "https://github.com/baristomruk-max/BTVault",
    "Kekik": "https://github.com/feroxx/Kekik-cloudstream",
    "KekikArsiv": "https://github.com/keyiflerolsun/Kekik-cloudstream",
    "UlgenCS3": "https://gitlab.com/ulgenzade/ulgencs3",
}
ARCHIVE_REV="264903a5655eebe93992f96af84586e6eb4c94d2"
ARCHIVE_INDEX="2f9294e6b264faacb3432715ee31c0bcd3295a6825ae185b04db90f5a8e58706"
ID = re.compile(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,88}")
SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"sha256-[0-9a-f]{64}")
SPORT = {"SporTV", "vavooSpor", "SelcukSporIzleProvider", "CanliSporProvider",
         "PatronSporProvider", "InatBox", "InatBoxBC", "RecTV", "RecTVBC", "Taraftarium24"}
LABELS = {
    "FullHDFilm": "Full HD Film İzle (FullHDFilm)",
    "FullHDFilmizlesene": "Full HD Film İzlesene", "HDFilmIzle": "HD Film İzle",
    "SelcukSporIzleProvider": "SelçukSporİzle", "CanliSporProvider": "Canlı Spor",
    "PatronSporProvider": "Patronspor", "InatBox": "İnatBox", "InatBoxBC": "İnatBox BC",
    "CanliTV": "Canlı TV", "RecTVBC": "RecTV BC", "SelcukFlix": "SelçukFlix",
    "YesilCamTv": "Yeşilçam TV", "Showtv": "Show TV", "Startv": "Star TV",
    "Tv8": "TV8", "KanalD": "Kanal D", "Atv": "ATV", "DMax": "DMAX",
}
GROUPS = ("Spor", "Canlı TV", "Dizi", "Film", "Film ve dizi", "Belgesel", "Anime ve çizgi film")
MAX_SIZE = 6 * 1024 * 1024
ALLOWED_TYPES = {"Movie", "TvSeries", "AsianDrama", "Live", "Documentary", "Anime",
                 "Cartoon", "Others", "AnimeMovie", "OVA"}
EXCLUDE = {"mrc-naughty", "inatbox", "inatboxbc", "inatboxprovider"}
HINTS = {
    "CanliSporProvider": "SelçukSports dâhil çok kaynaklı spor listesi",
    "SelcukSporIzleProvider": "Maç programı ve spor kanalları",
    "InatBox": "İnat Box, spor ve canlı TV", "InatBoxBC": "İnat Box BC, spor ve canlı TV",
    "SelcukFlix": "Film ve dizi arşivi", "MRC-Live": "Canlı TV kanalları",
    "RecTV": "Spor, canlı TV, film ve dizi", "RecTVBC": "Spor, canlı TV, film ve dizi",
}

def require(value, message):
    if not value:
        raise ValueError(message)

def encode(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"

def unique_pairs(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, "Yinelenen JSON anahtarı")
        out[k] = v
    return out

def parse(data):
    return json.loads(data, object_pairs_hook=unique_pairs)

def validate_config(cfg):
    name = cfg["ad"]
    require(isinstance(name, str) and re.fullmatch(r"[\w .-]{2,48}", name) and name.strip(), "Depo adı hatalı")
    picks = cfg["secim"]
    require(isinstance(picks, dict) and set(picks) <= SOURCES.keys(), "Kaynak adını kontrol edin")
    used = set()
    for src, names in picks.items():
        require(isinstance(names, list), src + " bir liste olmalı")
        for key in names:
            require(isinstance(key, str) and ID.fullmatch(key) and key.casefold() not in EXCLUDE,
                    "Geçersiz veya dışlanan eklenti")
            require(key.casefold() not in used, "Birden fazla seçim var • " + key)
            used.add(key.casefold())
    require(0 < len(used) <= 250, "1–250 eklenti seçin")
    return {src: names for src, names in picks.items() if names}

def target(owner_repo, branch):
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}", owner_repo)
            and owner_repo.split("/")[1] not in (".", ".."), "Hesap/depo adı hatalı")
    require(re.fullmatch(r"[\w./-]{1,160}", branch) and ".." not in branch
            and not branch.startswith("/") and not branch.endswith("/"), "Dal adı hatalı")
    return f"https://raw.githubusercontent.com/{owner_repo}/{quote(branch, safe='/')}"

def gitlab(src):
    return SOURCES[src].startswith("https://gitlab.com/")

def head_url(src):
    project = urlsplit(SOURCES[src]).path.strip("/")
    if gitlab(src):
        return "https://gitlab.com/api/v4/projects/" + quote(project, safe="") + "/repository/branches/builds"
    return f"https://api.github.com/repos/{project}/branches/builds"

def raw(src, revision):
    if gitlab(src):
        return f"{SOURCES[src]}/-/raw/{revision}/"
    return SOURCES[src].replace("github.com/", "raw.githubusercontent.com/") + "/" + revision + "/"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def download(url, limit=2 * 1024 * 1024):
    request = Request(url, headers={"User-Agent": "SeyirTR-index/1.0", "Accept-Encoding": "identity"})
    for attempt in range(3):
        try:
            with build_opener(NoRedirect()).open(request, timeout=16) as response:
                require(response.status == 200 and response.geturl() == url, "Beklenmeyen yanıt")
                data = response.read(limit + 1)
                require(0 < len(data) <= limit, "İndirme boyutu hatalı")
                return data
        except (URLError, TimeoutError, OSError) as exc:
            if attempt == 2 or (isinstance(exc, HTTPError) and exc.code < 500 and exc.code not in (403, 408, 429)):
                raise
            time.sleep(2 ** attempt)

def index_data(src, get, previous):
    if src=="KekikArsiv":
        # The archived branch tip lists missing packages. Only the last complete
        # public release is eligible. Its manifest and each file are pinned.
        body=get(raw(src,ARCHIVE_REV)+"plugins.json")
        require(sha256(body).hexdigest()==ARCHIVE_INDEX,"Arşiv dizini doğrulanamadı")
        return ARCHIVE_REV,body
    # No credentials in the test job. If the public branch API is temporarily
    # unavailable, use the last verified commit only for an identical live index.
    try:
        info = parse(get(head_url(src)))
    except (URLError, TimeoutError, OSError) as exc:
        if isinstance(exc, HTTPError) and exc.code < 500 and exc.code not in (403,408,429):
            raise
        if not isinstance(previous,str) or not SHA.fullmatch(previous):
            raise
        commit = previous
        live = get(raw(src, "builds") + "plugins.json")
        body = get(raw(src, commit) + "plugins.json")
        require(live == body, "Dal dizini değişmiş, eski sürümle test yapılmadı")
        print(f"{src} · Dal bilgisi alınamadı ({getattr(exc,'code',type(exc).__name__)}). "
              f"Güncel dizin kayıtlı {commit[:9]} sürümüyle eşleşti.",flush=True)
    else:
        commit = info["commit"]["id" if gitlab(src) else "sha"]
        require(isinstance(commit,str) and SHA.fullmatch(commit), "Kaynak sürümü okunamadı")
        body = get(raw(src, commit) + "plugins.json")
    return commit,body

def source_index(src, get, previous=None):
    commit,body=index_data(src,get,previous)
    rows = parse(body)
    require(isinstance(rows, list) and 0 < len(rows) <= 1500, "Boş veya hatalı kaynak")
    index = {}
    for row in rows:
        k = row["internalName"]
        require(isinstance(k, str) and k not in index, "Geçersiz kaynak dizini")
        index[k] = row
    return commit, index

def group(key, types):
    if key in SPORT:
        return "Spor"
    if key in ("powerDizi", "powerSinema"):
        return "Canlı TV"
    if "Documentary" in types:
        return "Belgesel"
    if "Live" in types:
        return "Canlı TV"
    if "Cartoon" in types or key in ("AnimeciX", "Anizium", "Anizm", "AsyaAnimeleri", "OpenAnime"):
        return "Anime ve çizgi film"
    if key in SERIES or key.startswith(("Dizi", "TvDiziler")) or "AsianDrama" in types:
        return "Dizi"
    if key.startswith(("Film", "HDFilm", "FullHD", "HdFilm", "KultFilm", "UltraFilm", "LoveFilm")):
        return "Film"
    if "Movie" in types and "TvSeries" in types:
        return "Film ve dizi"
    if "TvSeries" in types:
        return "Dizi"
    if "Movie" in types:
        return "Film"
    return "Anime ve çizgi film"

def inspect_package(data, key, version):
    # Okuma bellekte kalır. Paket açılıp diske yazılmaz ve hiçbir kodu yürütülmez.
    with ZipFile(BytesIO(data)) as z:
        files = z.infolist()
        paths = [item.filename for item in files]
        require(len(files) <= 500 and len(paths) == len(set(paths))
                and sum(item.file_size for item in files) < 24 * 1024 * 1024, "Arşiv sınırı aşıldı")
        require(all(not p.startswith(("/", "\\")) and ".." not in p.split("/") and "\\" not in p for p in paths),
                "Geçersiz arşiv yolu")
        require(z.getinfo("manifest.json").file_size <= 16384 and "classes.dex" in paths, "Paket eksik")
        manifest = parse(z.read("manifest.json"))
        require(manifest["name"] == key and type(manifest["version"]) is int and manifest["version"] == version,
                "Paket adı veya sürümü uyuşmuyor")
        require(re.fullmatch(r"[\w.$]+", manifest["pluginClassName"]) and
                type(manifest.get("requiresResources", False)) is bool, "Sınıf bilgisi geçersiz")
        with z.open("classes.dex") as dex:
            require(re.fullmatch(rb"dex\n[0-9]{3}\x00", dex.read(8)), "DEX başlığı hatalı")
        require(z.testzip() is None, "Arşiv denetimi başarısız")

def prepare(src, commit, key, row, previous, get):
    version, size = row["version"], row["fileSize"]
    require(type(version) is int and 0 < version < 2**31 and type(size) is int and 0 < size <= MAX_SIZE,
            "Geçersiz sürüm ya da boyut")
    require(row["apiVersion"] == 1 and row["internalName"] == key and row["language"] == "tr",
            "Uyumsuz eklenti")
    require(row["url"] in [raw(src, rev) + key + ".cs3" for rev in ("builds", "refs/heads/builds", commit)],
            "Paket adresi kaynak dışında")
    types = row["tvTypes"]
    require(isinstance(types, list) and types and set(types) <= ALLOWED_TYPES, "İçerik türü uygun değil")
    authors = row["authors"]
    require(isinstance(authors, list) and 0 < len(authors) <= 40
            and all(isinstance(a, str) and 0 < len(a) < 100 and a.isprintable() for a in authors),
            "Yazar bilgisi geçersiz")
    reported = row.get("fileHash")
    require((gitlab(src) and reported is None) or (isinstance(reported, str) and DIGEST.fullmatch(reported)),
            "Sağlayıcı özeti eksik veya geçersiz")
    url = raw(src, commit) + key + ".cs3"
    data = get(url, MAX_SIZE)
    digest = "sha256-" + sha256(data).hexdigest()
    require(len(data) == size, "Boyut uyuşmuyor")
    require(reported is None or reported == digest, "SHA-256 uyuşmuyor")
    inspect_package(data, key, version)
    if previous:
        require(previous["version"] <= version, "Sürüm geriledi")
        require(previous["version"] != version or previous["fileHash"] == digest,
                "Aynı sürümde paket içeriği değişti")
    # Ad ve tür düzenlemesi yalnızca eklenti kataloğunda görünür.
    types = list(types)
    if key == "DiziBox" and "TvSeries" not in types:
        types.append("TvSeries")
    if key in ("powerDizi", "powerSinema") and "Live" not in types:
        types.append("Live")
    section = group(key, types)
    label = LABELS.get(key, key)
    desc = f"{key} · {src} · " + HINTS.get(key, section)
    icon = row.get("iconUrl")
    if not isinstance(icon, str) or len(icon) > 600 or not icon.startswith((
        "https://www.google.com/s2/favicons?", "https://t2.gstatic.com/faviconV2?",
        raw(src, "builds"), SOURCES[src] + "/-/raw/master/")):
        icon = None
    return {"url": url, "status": 1, "version": version, "apiVersion": 1,
            "name": label if section == label else f"{section} · {label}",
            "internalName": key, "authors": authors,
            "description": desc, "repositoryUrl": SOURCES[src], "tvTypes": types, "language": "tr",
            "iconUrl": icon, "fileSize": size, "fileHash": digest}


def repository(name, base, n):
    return {"name": name, "iconUrl": None, "description": f"{n} Türkçe eklenti · Film, dizi, spor ve canlı TV",
            "manifestVersion": 1, "pluginLists": [base + "/plugins.json"]}

# V2 • Çalıştırma ve yayımlama farklı GitHub makinelerinde yapılır.
HOST = re.compile(r"(?=.{1,190}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}")
SERIES={"DDizi","SezonlukDizi","YabanciDizi","BirAsyaDizi","DramaDizilerim","WebdramaTurkey2","KoreanTurk",
        "TvDiziler","DiziBal","DiziBol","DiziBox","DiziGom","DiziKorea","DiziLife","Dizilla",
        "DiziMag","DiziMom","DiziPal","DiziPal2","DiziPalOrijinal","DiziPod","DiziYou"}
BRANDS={"DiziGom":"dizigom","DiziLife":"dizi.life","Dizilla":"dizilla","DiziMag":"dizimag",
        "DiziMom":"dizimom","DiziPal":"dizipal","DiziPal2":"dizipal","DiziPalOrijinal":"dizipal"}
STEPS = ("site", "search", "detail", "video")
REASONS = {
    "provider_missing": "Sağlayıcı yüklenmedi", "api": "Eklenti yanıt vermedi", "timeout": "Zaman aşımı",
    "frame": "İlk görüntü karesi alındı", "video": "Görüntü başlamadı", "links": "Video bağlantısı yok",
    "site": "Siteye erişim belirsiz", "search": "Arama yanıtı yok", "detail": "İçerik açılamadı",
    "unsupported": "Desteklenmeyen veya korumalı akış", "no_result": "Örnek bulunamadı",
    "domain": "Alan adı incelemede", "no_live": "Canlı örnek bulunamadı", "unknown": "Android sonucu yok",
    "offline": "Kaynak depoda pasif", "broken": "Paket denetimi başarısız", "network": "Kaynak okunamadı",
    "pause": "Elle durduruldu", "new": "Paket güncellendi, yeni ölçüm bekleniyor",
}
def allowed_host(host):
    return (isinstance(host,str) and HOST.fullmatch(host) is not None and
            "xn--" not in host and not forbidden(host) and
            not host.endswith((".local",".lan",".internal",".invalid",".example")))

def forbidden(key):
    name=re.sub("[^a-z0-9]", "", key.casefold().replace("ı","i"))
    return key.casefold() in EXCLUDE or any(v in name for v in ("inatbox","inattv","mrcnaughty"))

def check_route(chain,brand,opener=None):
    """Follow only the listed, ordered HTTPS hosts. Never learn a host from an HTTP response."""
    client=opener or build_opener(NoRedirect())
    url="https://"+chain[0]+"/"
    seen=set()
    for _ in range(len(chain)+3):
        try:
            if url in seen:return "domain"
            seen.add(url)
            current=urlsplit(url).hostname.removeprefix("www.")
            req=Request(url,headers={"User-Agent":"SeyirTR-catalog-check/1.0","Accept-Encoding":"identity"})
            try:
                response=client.open(req,timeout=12)
            except HTTPError as exc:
                response=exc
            with response:
                status=response.code
                if status in (301,302,303,307,308):
                    dest=urljoin(url,response.headers.get("Location",""))
                    p=urlsplit(dest)
                    host=(p.hostname or "").removeprefix("www.")
                    if (p.scheme!="https" or p.username is not None or p.password is not None
                        or p.port not in (None,443) or host not in chain
                        or chain.index(host)<chain.index(current) or len(dest)>1024
                        or p.path not in ("","/") or p.query or p.fragment):
                        return "domain"
                    url=dest
                    continue
                if status>=500:return "network"
                # GitHub regions may stop at different, previously reviewed hops.
                # Never follow a 403. It is not evidence that a player works.
                if status in (403,429):
                    # An unavailable first hop reveals no target at all. Do not
                    # follow it, and don't misreport it as a changed hostname.
                    return "limited" if chain.index(current)>0 else "network"
                if status!=200:return "domain"
                if current==chain[0]:return "domain"
                # The document title can occur after large inline resources and SVG titles.
                html=response.read(1050000).decode("utf-8","replace").casefold().replace("i\u0307","i")
                titles=re.finditer(r"<title\b[^>]{0,256}>([^<]{1,512})</title\s*>",html)
                if not any(brand in m[1] for m in titles) or not any(
                    w in html for w in ("bölüm","dizi/","/diziler","/bolum","/sezon","/dizi-")):
                    return "domain"
                return "ok"
        except (URLError,OSError,TimeoutError):return "network"
        except (ValueError,TypeError,AttributeError):return "domain"
    return "domain"

def read(path, default):
    return parse(path.read_bytes()) if path.is_file() else default

def save(path, obj):
    data=(obj if isinstance(obj,str) else encode(obj)).encode("utf-8")
    if path.is_file() and path.read_bytes()==data:return
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)

def settings(folder):
    cfg=read(folder/"ayarlar.json",{})
    policy=read(folder/"esleme.json",{})
    for src,keys in cfg["secim"].items():
        cfg["secim"][src]=[k for k in keys if not forbidden(k)]
    picks=validate_config(cfg)
    options={}
    ids=set()
    for src,keys in picks.items():
        for key in keys:
            group_ids=[]
            choices=[(src,key)]+list(policy["yedekler"].get(key,{}).items())
            for i,(s,k) in enumerate(choices):
                require(s in SOURCES and ID.fullmatch(k) and not forbidden(k), "İzin verilmeyen kaynak")
                require(k.removesuffix("Provider").casefold()==key.removesuffix("Provider").casefold()
                        or (key,s,k) in {("DiziPalOrijinal","Kekik","DiziPalOriginal"),
                                         ("TLC","Kekik","TLCtr")},
                        "Yedek aynı sağlayıcıya ait olmalı")
                uid=s+"__"+k
                require(uid not in ids and (i==0 or s!=src),"Yinelenen yedek")
                ids.add(uid)
                group_ids.append(uid)
            options[key]=group_ids
    require(type(policy["pasif_esigi"]) is int and 1<=policy["pasif_esigi"]<=6 and len(ids)<=240,"Denetim sınırı")
    archive=policy.get("arsiv_ozetleri",{})
    require(set(archive)=={uid.split("__",1)[1] for uid in ids if uid.startswith("KekikArsiv__")}
            and all(isinstance(h,str) and DIGEST.fullmatch(h) for h in archive.values()),
            "Arşiv seçimi ve dosya özetleri uyuşmuyor")
    for uid,h in policy["onayli_alanlar"].items():
        require(allowed_host(h) and uid in ids,"İzin verilen alan adı geçersiz")
    roots={u:k for k,uu in options.items() for u in uu}
    for uid,chain in policy.get("dizi_gecisleri",{}).items():
        require(roots.get(uid) in BRANDS and isinstance(chain,list) and 2<=len(chain)<=16
                and all(allowed_host(h) for h in chain) and len(set(chain))==len(chain)
                and uid not in policy["onayli_alanlar"],"Dizi yönlendirme zinciri geçersiz")
    return cfg,policy,options

def collect_v2(folder,write_packages=False,get=download,check=check_route):
    cfg,policy,groups=settings(folder)
    state=read(folder/"kayit.json",{})
    previous_revs=read(folder/"durum.json",{}).get("kaynaklar",{})
    known=state.get("aday",{})
    selected={uid:(key,n) for key,items in groups.items() for n,uid in enumerate(items)}
    wanted={k.split("__",1)[0] for k in selected}
    sources={}
    result={}
    revisions={}
    other={}
    routes=policy.get("dizi_gecisleri",{})
    checks={}
    def candidate(uid):
        src,key=uid.split("__",1)
        root,n=selected[uid]
        host=policy["onayli_alanlar"].get(uid,known.get(uid,{}).get("host",""))
        require(not host or allowed_host(host),"Eski alan adı bozuk")
        base=dict(id=uid,src=src,key=key,root=root,level=n,host=host)
        if uid in routes:
            chain=routes[uid]
            test=checks[tuple(chain),BRANDS[root]].result()
            if host and host not in chain:test="domain"
            base.update(route=chain,route_status=test)
            if test not in ("ok","limited"):
                return {**base,"state":test}
        if src not in sources:return {**base,"state":"network"}
        commit,rows=sources[src]
        r=rows.get(key)
        if not r or type(r.get("status")) is not int or r["status"]!=1:
            return {**base,"state":"offline"}
        if src=="KekikArsiv":
            digest=policy["arsiv_ozetleri"][key]
            if commit!=ARCHIVE_REV or r.get("fileHash") not in (None,digest):
                return {**base,"state":"broken"}
            r={**r,"fileHash":digest}
        # İkonlar yayın adresi ya da güvenilirlik kanıtı değildir.
        if any(forbidden(str(r.get(k,""))) for k in ("name","internalName","url")):
            return {**base,"state":"broken"}
        prev=known.get(uid,{})
        old={"version":prev["ver"],"fileHash":prev["hash"]} if prev.get("hash") else None
        buf=[]
        def grab(url,limit):
            data=get(url,limit)
            buf.append(data)
            return data
        try:
            item=prepare(src,commit,key,r,old,grab)
        except (TimeoutError,URLError,OSError) as e:
            if not isinstance(e,HTTPError) or e.code not in (404,410):
                return {**base,"state":"network"}
            return {**base,"state":"broken"}
        except Exception:
            return {**base,"state":"broken"}
        if write_packages:
            (folder/".seyir"/"packages"/(uid+".cs3")).write_bytes(buf[0])
        return {**base,"state":"verified","item":item}
    if write_packages:
        (folder/".seyir"/"packages").mkdir(parents=True,exist_ok=True)
        for p in (folder/".seyir").glob("tur-*.json"):p.unlink()
        (folder/".seyir"/"olcum.json").unlink(missing_ok=True)
    with ThreadPoolExecutor(4) as pool:
        fetches={s:pool.submit(source_index,s,get,previous_revs.get(s)) for s in sorted(wanted)}
        for chain,brand in {(tuple(h),BRANDS[selected[uid][0]]) for uid,h in routes.items()}:
            checks[chain,brand]=pool.submit(check,chain,brand)
        for src,task in fetches.items():
            try:
                commit,rows=task.result()
                require(any(u.split("__",1)[1] in rows for u in selected if u.startswith(src+"__")),
                        "Eksik dizin")
                sources[src]=(commit,rows)
                revisions[src]=commit
                other[src]=sorted(k for k,v in rows.items() if src!="KekikArsiv" and ID.fullmatch(k) and not forbidden(k)
                    and v.get("status")==1 and v.get("language")=="tr" and isinstance(v.get("tvTypes"),list)
                    and "NSFW" not in v["tvTypes"] and src+"__"+k not in selected)
            except Exception as exc:
                revisions[src]=None
                print(f"{src} · Dizin denetlenemedi ({getattr(exc,'code',type(exc).__name__)}).",flush=True)
        for c in pool.map(candidate,selected):result[c["id"]]=c
    # A short network problem in the second job should not discard a valid
    # Android measurement. Only retry package transfers, never a rejected
    # domain, a broken archive, a changed hash or an inactive upstream entry.
    delayed=[uid for uid,c in result.items() if c["state"]=="network"
             and c["src"] in sources and c.get("route_status") in (None,"ok","limited")]
    if 0<len(delayed)<=20:
        if get is download:
            print(f"Geçici dosya hatası · {len(delayed)} paket yeniden denenecek",flush=True)
            time.sleep(8)
        with ThreadPoolExecutor(2) as slow:
            for c in slow.map(candidate,delayed):result[c["id"]]=c
    if get is download:
        for s in sorted(wanted):
            counts=Counter(c["state"] for c in result.values() if c["src"]==s)
            print(f"{s} · "+", ".join(f"{k}={v}" for k,v in sorted(counts.items())),flush=True)
    require(sources and any(x["state"]=="verified" for x in result.values()),
            "Yeni paket doğrulanamadı. Eski yayın korunuyor.")
    if write_packages:
        work=folder/".seyir"
        for i in range(max(len(v) for v in groups.values())):
            spec={a["id"]:{"hash":a["item"]["fileHash"],"host":a["host"],
                  "series":a["root"] in SERIES,"route":a.get("route",[]),
                  "movie":a["root"] not in SERIES and group(a["root"],a["item"]["tvTypes"])=="Film",
                  "live":a["root"] in SPORT or a["root"] in ("CanliTV","MRC-Live","powerDizi","powerSinema")}
                  for a in result.values() if a["level"]==i and a["state"]=="verified"}
            if spec:save(work/f"tur-{i}.json",json.dumps(spec,separators=(",",":"))+"\n")
    return cfg,policy,groups,result,revisions,other

def read_results(path,run):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>384000 or not run:return {}
    try:
        data=parse(path.read_bytes())
        if data.get("run")!=run or not isinstance(data.get("rows"),list):return {}
        out={}
        for row in data["rows"]:
            uid=row["id"]
            require(isinstance(uid,str) and uid not in out,"Çakışan sonuç")
            out[uid]=row
        return out
    except (TypeError,ValueError,KeyError,AttributeError):return {}

def observation(c,row):
    blank={k:"unknown" for k in STEPS}
    base={**blank,"reason":"unknown","host":"","redirect":"","tried":0}
    if c["state"]=="domain":return {**base,"reason":"domain","video":"review"}
    if c["state"]!="verified":return {**base,"reason":c["state"]}
    if not isinstance(row,dict) or not row or row.get("id")!=c["id"]:return base
    if row.get("hash")!=c["item"]["fileHash"]:return {**base,"reason":"new"}
    if (row.get("reason") not in ("provider_missing","api","timeout","frame","video","links","site","search","detail","unsupported","no_result","domain","no_live","unknown") or any(row.get(k) not in ("ok","unknown","fail","review") for k in STEPS)
        or type(row.get("tried")) is not int or not 0<=row["tried"]<=2):return base
    v={k:row[k] for k in (*STEPS,"reason","tried")}
    host=row.get("host","")
    dest=row.get("redirect","")
    if not isinstance(host,str) or not isinstance(dest,str):return base
    route=c.get("route",[])
    if (v["video"]=="review" or v["reason"]=="domain" or dest or (host and not allowed_host(host))
        or (host and route and host not in route)
        or (host and not route and c["host"] and c["host"]!=host) or (v["video"]=="ok" and not host)):
        return {**base,"reason":"domain","video":"review","host":host if allowed_host(host) else "",
                "redirect":dest if allowed_host(dest) else ""}
    if v["video"]=="ok" and (v["reason"]!="frame" or not v["tried"] or v["detail"]!="ok"):
        return base
    if v["video"]=="fail" and v["reason"] not in ("video","links","detail","no_result"):return base
    if not v["tried"] and v["video"]=="fail":
        v["video"]="unknown"
    if v["video"]=="unknown" and v["reason"]=="frame":return base
    if v["video"]=="ok" and row.get("player") in ("android","media3"):
        v["player"]=row["player"]
    return {**base,**v,"host":host}

def valid_previous(item,ids):
    if not isinstance(item,dict):return False
    for uid in ids:
        src,k=uid.split("__",1)
        if item.get("repositoryUrl")!=SOURCES[src]:continue
        if not re.fullmatch(re.escape(raw(src,"").removesuffix("/"))+r"[0-9a-f]{40}/"+re.escape(k)+r"\.cs3",item.get("url","")):continue
        if DIGEST.fullmatch(item.get("fileHash","")) and item.get("status") in (0,1):return True
    return False

def resolve(bundle,old_state,old_list,rows,now,run):
    cfg,policy,groups,items,revisions,other=bundle
    old_by_key={r["internalName"]:r for r in old_list}
    old_keys=old_state.get("aday",{})
    old_groups=old_state.get("grup",{})
    obs={u:observation(c,rows.get(u)) for u,c in items.items()}
    valid_frames=sum(x["video"]=="ok" for x in obs.values())
    for uid,x in obs.items():
        # A failed site search is a failed check, never evidence of a video attempt.
        series=items[uid]["root"] in SERIES
        x["failed"]=(x["video"]=="fail" or x["reason"] in ("timeout","api","provider_missing","detail","links","video"))
        # A blocked CI runner or an empty keyword search is not a failed playback.
        if x["reason"]=="no_result":
            x["failed"]=x["site"]=="fail" or (not series and (x["site"]=="ok" or x["search"]=="fail"))
    measured=sum(x["video"]=="ok" or (x["failed"] and x["reason"] not in ("api","provider_missing","timeout"))
                 for x in obs.values())
    # Protect against a partial runner outage even if the remaining source
    # alone can satisfy the minimum number of measurements.
    returned=sum(x["reason"] not in ("unknown","offline","broken","network","new")
                 and items[u]["state"]=="verified" for u,x in obs.items())
    guard=len(groups)>=5 and (valid_frames==0 or measured<max(3,len(groups)//5)
                              or returned*2<len(items))
    new_keys={}
    state_groups={}
    output=[]
    dashboard=[]
    for uid,c in items.items():
        old=old_keys.get(uid,{})
        x=obs[uid]
        fails=old.get("fails",0)
        last=old.get("last",0)
        video=x["video"]
        if video=="ok":
            fails=0
            last=0
        elif x["failed"] and not guard and old.get("run")!=run and now-last>=4*3600:
            fails=1 if now-last>14*3600 else fails+1
            last=now
        hold=x["video"]=="review" or c["state"]=="broken"
        # A manually reviewed route can make the original installable for a device test.
        # It never counts as a frame, clears a failure streak or qualifies a backup.
        trial=(not guard and c.get("route_status") in ("ok","limited") and c["state"]=="verified"
               and x["host"] in c["route"] and video!="review" and x["site"]!="fail"
               and x["reason"] in ("frame","no_result","links","video","detail","unsupported")
               and (not old.get("hash") or old["hash"]==c["item"]["fileHash"]))
        x["trial"]=trial
        if old.get("hold") and video!="ok" and not trial:hold=True
        host=c["host"]
        if video=="ok" and x["host"]:host=x["host"]
        # Never learn a redirect target by following it. Explicit approval updates the pin.
        savepkg=c.get("item",{})
        new_keys[uid]={"host":host,"fails":fails,"last":last,"hold":hold,"run":run,
                "hash":savepkg.get("fileHash",old.get("hash")),"ver":savepkg.get("version",old.get("ver"))}
        x["fails"]=fails
        x["hold"]=hold
    for key,ids in groups.items():
        old=old_by_key.get(key)
        if not valid_previous(old,ids):old=None
        last=old_groups.get(key,{})
        prev=last.get("id",ids[0])
        if prev not in ids:prev=ids[0];old=None
        def allowed(u):
            return (items[u]["state"]=="verified" and not obs[u]["hold"] and
                    obs[u]["fails"]<policy["pasif_esigi"])
        good=[u for u in ids if allowed(u) and obs[u]["video"]=="ok"]
        active=None
        picked=prev
        why="pasif"
        # The primary wins only on a real frame. A backup must also have a fresh frame.
        if good:
            picked=good[0]
            active=dict(items[picked]["item"])
            why="oynadi" if picked==ids[0] else "yedek"
        elif obs[prev]["hold"] or items[prev]["state"] in ("offline","broken"):
            why="inceleme" if obs[prev]["hold"] else "pasif"
        elif obs[prev]["fails"]>=policy["pasif_esigi"]:
            why="pasif"
        elif (prev==ids[0] and obs[prev]["trial"] and allowed(prev)
              and (last.get("trial") or (old and old["status"]==0 and old_keys.get(prev,{}).get("hold"))
                   or (old and old["status"]==1 and not old_keys.get(prev,{}).get("host")
                       and old["fileHash"]==items[prev]["item"]["fileHash"]))):
            active=dict(items[prev]["item"])
            why="cihaz"
        elif old and old["status"]==1:
            active=dict(old)
            why="uyari" if obs[prev]["failed"] and not guard else "korundu"
        elif not old and allowed(prev) and prev==ids[0] and not last.get("off"):
            # Start with the validated primary when a first run has no media result.
            active=dict(items[prev]["item"])
            why="uyari" if obs[prev]["failed"] and not guard else "bekliyor"
        high=last.get("high",0)
        if old and old["version"]>0:high=max(high,old["version"])
        old_hash=old.get("fileHash") if old else last.get("hash")
        if active:
            v=new_keys[picked]["ver"]
            if old and active["fileHash"]==old_hash and not good and why!="cihaz":v=last.get("ver") or old["version"]
            require(type(v) is int and v>0, "Sürüm bilgisi eksik")
            # CloudStream compares app-local manifest versions across implementations.
            # Its -1 sentinel ensures a switch still reaches clients with a higher local number.
            forced=(last.get("forced",False) or (old_hash and active["fileHash"]!=old_hash)) and v<=high
            active.update(internalName=key,version=-1 if forced else v,status=1)
            label=LABELS.get(key,key)
            section=group(key,active["tvTypes"])
            src=items[picked]["src"]
            active["name"]=label if label==section else f"{section} · {label}"
            active["description"]=f"{key} · {src} v{v} · "+{
                "oynadi":"Görüntü doğrulandı", "yedek":"Yedek kaynaktan görüntü geldi",
                "cihaz":"Cihazında dene · Görüntü doğrulanmadı",
                "uyari":"Son örnek açılmadı", "korundu":"Önceki kayıt korunuyor",
                "bekliyor":"Oynatma kontrolü bekleniyor"}[why]
            output.append(active)
            state_groups[key]={"id":picked,"ver":v,"hash":active["fileHash"],"high":max(high,v),
                               "forced":bool(forced),"off":False,"trial":why=="cihaz"}
        else:
            # Send status 0 for existing installations, but never disable by substituting a fake URL.
            if old:output.append({**old,"status":0,"description":f"{key} · Pasif"})
            state_groups[key]={**last,"id":prev,"off":True,"high":high,"trial":False}
        sources=[{"id":u,"src":items[u]["src"],"package":items[u]["state"],
                  "version":new_keys[u]["ver"],"pin":new_keys[u]["host"],
                  "gecis":items[u].get("route_status"),**obs[u]} for u in ids]
        dashboard.append({"ad":key,"durum":why,"secili":picked if active else None,"kaynaklar":sources})
    output.sort(key=lambda r:r["name"].casefold())
    require(len({p["url"] for p in output})==len(output),"Aynı paket iki kere yayımlanamaz")
    counts=Counter(x["durum"] for x in dashboard)
    stamp=datetime.fromtimestamp(now,timezone(timedelta(hours=3))).isoformat(timespec="seconds")
    report={"surum":2,"saat":stamp,"etkin":sum(p["status"] for p in output),
            "olcum":returned,
            "cihaz":counts["cihaz"],
            "denenen":sum(x["tried"]>0 for x in obs.values()),
            "paket":sum(c["state"]=="verified" for c in items.values()),
            "goruntu":counts["oynadi"]+counts["yedek"],"yedek":counts["yedek"],
            "pasif":counts["pasif"],"inceleme":counts["inceleme"],"koruma":guard,
            "kaynaklar":revisions,"adaylar":other,"liste":dashboard,
            "engelli":["InatBox","InatBoxBC","InatBoxProvider"]}
    return output,{"aday":new_keys,"grup":state_groups},report


def installable(candidates, state, report, prior, now):
    """Separate monitoring records from the only plugin list read by CloudStream."""
    records={r["internalName"]:r for r in candidates}
    require(len(records)==len(candidates),"Aynı kaynak birden çok kez seçildi")
    verified={}
    shown=[]
    for entry in report["liste"]:
        name,uid=entry["ad"],entry["secili"]
        package=records.get(name)
        probe=next((s for s in entry["kaynaklar"] if s["id"]==uid),None)
        available=(package and package.get("status")==1 and probe and not probe["hold"]
                   and valid_previous(package,[uid])
                   and state["grup"][name].get("hash")==package.get("fileHash")
                   and state["aday"][uid].get("hash")==package.get("fileHash"))
        passed=(available and entry["durum"] in ("oynadi","yedek") and probe["package"]=="verified"
                and probe["reason"]=="frame" and probe["video"]=="ok" and probe["detail"]=="ok"
                and probe["tried"]>0)
        last=prior.get(name,{})
        # A failed emulator must never promote an untested item. Keep a known-good
        # release only during a system-wide outage, with the same ID and digest.
        retain=(available and not passed and report["koruma"] and probe["reason"] in ("unknown","network")
                and last.get("id")==uid and last.get("hash")==package["fileHash"]
                and 0<=now-last.get("at",0)<=12*3600)
        if not passed and not retain:
            if entry["durum"] not in ("inceleme","pasif"):
                entry["durum"]="gizli"
            entry["secili"]=None
            continue
        item=dict(package)
        key=LABELS.get(name,name)
        section=group(name,item["tvTypes"])
        item["name"]=key if key==section else f"{section} · {key}"
        if passed:
            verified[name]={"id":uid,"hash":item["fileHash"],"at":now}
        else:
            verified[name]=last
            entry["durum"]="korundu"
            item["description"]=f"{name} · Son başarılı ölçüm korundu · Yeni ölçüm bekleniyor"
        shown.append(item)
    shown.sort(key=lambda x:x["name"].casefold())
    counts=Counter(e["durum"] for e in report["liste"])
    report.update(surum=3,etkin=len(shown),goruntu=counts["oynadi"]+counts["yedek"],
                  yedek=counts["yedek"],cihaz=0,korunan=counts["korundu"],
                  gizli=len(report["liste"])-len(shown),bekleyen=counts["gizli"])
    state["son_kare"]=verified
    require(len(shown)==report["goruntu"]+report["korunan"],"Liste ve ölçüm sayısı uyuşmuyor")
    require(all(p["status"]==1 and not forbidden(p["internalName"]) for p in shown),
            "Yükleme listesinde pasif veya dışlanan eklenti var")
    return shown

LABEL={"oynadi":"Görüntü geldi","yedek":"Yedek seçildi","gizli":"Gizli","uyari":"Tek hata","korundu":"Son ölçüm korundu","cihaz":"Cihazında dene",
       "bekliyor":"Test bekliyor","pasif":"Pasif","inceleme":"İncelemede"}
PHASE={"ok":"Geçti","fail":"Hata","unknown":"—","review":"İncele"}

def panel(rep,base=None):
    lines=["# Seyir TR · Yayın kontrolü","",f"**{rep['saat'][:16].replace('T',' ')} · Türkiye saati**",""]
    if base:lines+=["[CloudStream depo adresi]("+base+"/repo.json) · [Tüm ölçümler]("+base+"/durum.json)",""]
    lines+=["| İndirilebilir | İlk kare geldi | Seçilen yedek | Listeden gizli | Pasif | İncelemede |",
            "|---:|---:|---:|---:|---:|---:|",
            f"| {rep['etkin']} | {rep['goruntu']} | {rep['yedek']} | {rep.get('gizli',rep['pasif']+rep['inceleme'])} | {rep['pasif']} | {rep['inceleme']} |","",
            f"{rep['paket']} paket dosya denetiminden geçti. Android’den {rep['olcum']} sonuç geldi. "
            f"{rep['denenen']} adayda video denemesi başlatıldı. İlk kare sayısına seçilen yedekler dâhil. "
            "Her ölçüm o andaki örnekle sınırlı. Çizgi, o aşama için kesin sonuç alınamadığını gösterir.",""]
    if rep["koruma"]:
        lines+=["> **Koruma açık.** Android sonuçları yetersiz. Yayın hatalarına göre toplu kapatma durduruldu. "
                "Paket ve alan adı kontrolleri devam ediyor.",""]
    if rep.get("surum",2)>=3:
        lines+=[f"CloudStream yalnızca indirilebilir listedeki eklentileri gösterir. Gizlenenler arasında "
                f"{rep['bekleyen']} doğrulama bekleyen, {rep['pasif']} pasif ve {rep['inceleme']} incelemede olan kaynak var. "
                "Denetimler sürer. Bir örnek oynatılınca uygun kaynak listeye otomatik döner.",""]
    if "topluluk" in rep:
        note={"ok":"sabit paket özeti eşleşti", "network":"dosya kontrolü tamamlanamadı",
              "off":"paket pasife alındı"}[rep["topluluk"]]
        lines+=[f"**Ayrı topluluk listesi** · Kekik İnatBox v30, {note}. "
                "Oynatma ve beIN Sports erişimi doğrulanmadı. Bu paket ana tablonun dışındadır.",""]
    lines+=[
            "## Eklentiler","",
            "| Eklenti | Durum | Seçilen | Site | Arama | İçerik | Video | Açıklama |",
            "|---|---|---|---|---|---|---|---|"]
    rows=sorted(rep["liste"],key=lambda x:(not bool(x["secili"]),x["ad"].casefold()))
    hidden=False
    for row in rows:
        if not row["secili"] and not hidden:
            hidden=True
            lines+=["","## İndirme listesinden gizlenenler","",
                    "| Eklenti | Durum | Seçilen | Site | Arama | İçerik | Video | Açıklama |",
                    "|---|---|---|---|---|---|---|---|"]
        c=next((s for s in row["kaynaklar"] if s["id"]==row["secili"]),row["kaynaklar"][0])
        lines.append("| "+" | ".join([row["ad"],LABEL[row["durum"]],c["src"] if row["secili"] else "—",
                      *(PHASE[c[k]] for k in STEPS),REASONS[c["reason"]]+(" (Media3)" if c.get("player")=="media3" else "")])+" |")
    lines+=["","## Ana ve yedek kaynaklar","",
            "Alan adı ilk başarılı örnekle kaydedilir. Değişiklikler kontrol gerektirir. "
            "Alan adı tek başına yayıncı kimliğini kanıtlamaz.","",
            "| Paket | Tür | Sürüm | Video | Deneme | Hata sayısı | Kayıtlı alan | Sonuç |",
            "|---|---|---:|---|---:|---:|---|---|"]
    for row in sorted(rep["liste"],key=lambda x:x["ad"].casefold()):
        for i,c in enumerate(row["kaynaklar"]):
            msg=REASONS[c["reason"]]
            if c["hold"]:msg="İncele · "+msg
            lines.append("| "+" | ".join([f"`{c['id']}`","Yedek" if i else "Ana",str(c["version"] or "—"),
                         PHASE[c["video"]],str(c["tried"]),str(c["fails"]),
                         "`"+c["pin"]+"`" if c["pin"] else "—",msg])+" |")
    lines+=["","## Dağıtım kaynakları",""]
    for src,commit in rep["kaynaklar"].items():
        rev=f"[`{commit[:9]}`]({raw(src,commit)}plugins.json)" if commit else "Erişilemedi"
        lines.append(f"- [{src}]({SOURCES[src]}) · {rev}")
    return "\n".join(lines)+"\n"

COMMUNITY_REV="6179e143967d48885b38ec158f8d58381b48b900"
COMMUNITY_HASH="sha256-006c7b68f7deb24c5356c753429c20607896f78009a8edbf27a46bd6ff0651fb"
def audit_community(folder,get=download):
    """Check the single opt-in package without loading it into the emulator or updating its version."""
    path=folder/"topluluk-eklentileri.json"
    rows=read(path,[])
    expected=raw("Kekik",COMMUNITY_REV)+"InatBox.cs3"
    require(len(rows)==1 and rows[0]["url"]==expected and rows[0]["version"]==30
            and rows[0]["fileHash"]==COMMUNITY_HASH and rows[0]["internalName"]=="InatBox"
            and rows[0]["fileSize"]==36900,"Topluluk listesi sabit paketle eşleşmiyor")
    try:
        data=get(expected,36900)
        require(len(data)==36900 and "sha256-"+sha256(data).hexdigest()==COMMUNITY_HASH,"Dosya değişmiş")
        inspect_package(data,"InatBox",30)
        state="ok"
    except (OSError,URLError) as exc:
        if not isinstance(exc,HTTPError) or exc.code not in (404,410):return "network"
        state="off"
    except Exception:
        state="off"
    rows[0]["status"]=int(state=="ok")
    save(path,rows)
    return state

def publish(folder,bundle,base,run,now,rows):
    old=read(folder/"plugins.json",[])
    state=read(folder/"kayit.json",{})
    candidates,new,report=resolve(bundle,state,old,rows,now,run)
    output=installable(candidates,new,report,state.get("son_kare",{}),now)
    if (folder/"topluluk-eklentileri.json").is_file():
        report["topluluk"]=audit_community(folder)
    view=panel(report,base)
    if base:save(folder/"repo.json",repository(bundle[0]["ad"],base,report["etkin"]))
    save(folder/"plugins.json",output)
    save(folder/"kayit.json",new)
    save(folder/"durum.json",report)
    save(folder/"KATALOG.md",view)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as h:h.write(view)
    print(f"{report['etkin']} etkin · {report['goruntu']} ilk kare · {report['yedek']} yedek · "
          f"{report['pasif']} pasif · {report['inceleme']} incelemede")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("islem",choices=("hazirla","yayinla"))
    p.add_argument("--repo",default=os.environ.get("GITHUB_REPOSITORY"))
    p.add_argument("--branch",default=os.environ.get("GITHUB_REF_NAME","main"))
    args=p.parse_args()
    folder=Path(__file__).resolve().parent
    if args.islem=="hazirla":
        bundle=collect_v2(folder,True)
        print("Test adayı",sum(c["state"]=="verified" for c in bundle[3].values()))
        return
    require(args.repo,"--repo kullanici/depo gerekli")
    run=os.environ.get("SEYIR_RUN","")
    require(re.fullmatch("[0-9]+-[0-9]+",run),"Çalışma kimliği eksik")
    base=target(args.repo,args.branch)
    rows=read_results(folder/".seyir"/"olcum.json",run)
    bundle=collect_v2(folder)
    report=publish(folder,bundle,base,run,int(time.time()),rows)
    if report["koruma"]:
        print("::warning::Android ölçümü eksik veya genel bir sorun var. Toplu kapatma durduruldu.")
    summary=os.getenv("GITHUB_OUTPUT")
    if summary:
        with open(summary,"a") as h:h.write("guard="+str(report["koruma"]).lower()+"\n")

if __name__=="__main__":
    main()
