"""Read-only GitHub job. Never connect to a phone or to a persistent personal emulator."""
import json
import hashlib
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

WORK=Path(".seyir")
DIR="/sdcard/Cloudstream3"
APP="com.lagradost.cloudstream3"
REASONS=("provider_missing","api","timeout","frame","video","links","site","search","detail",
         "unsupported","no_result","domain","no_live","unknown")
PHASES=("site","search","detail","video")

def adb(*args,timeout=65,check=True):
    result=subprocess.run(["adb","-e",*args],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,timeout=timeout,check=check)
    return result.stdout.decode("utf-8","replace").strip()

def shell(*args,**opts):
    return adb("shell",*args,**opts)

def clean(s,plan):
    try:
        row=json.loads(s)
        uid=row["id"]
        if uid not in plan or row["hash"]!=plan[uid]["hash"]:return
        if row["reason"] not in REASONS or type(row["tried"])!=int or not 0<=row["tried"]<=2:return
        if any(row[k] not in ("ok","fail","review","unknown") for k in PHASES):return
        if any(not re.fullmatch("[a-z0-9.-]{0,190}",row[k]) for k in ("host","redirect")):return
        out={k:row[k] for k in ("id","hash","reason","host","redirect","tried",*PHASES)}
        if row["video"]=="ok" and row.get("player") in ("android","media3"):
            out["player"]=row["player"]
        return out
    except (KeyError,ValueError,TypeError):return

def run_test(plan,rows):
    # The device is temporary. Each round starts from an empty app with no accounts.
    shell("am","force-stop",APP)
    if shell("pm","clear",APP)!="Success":raise RuntimeError("Test uygulaması sıfırlanamadı")
    for access in ("READ","WRITE"):
        shell("pm","grant",APP,"android.permission."+access+"_EXTERNAL_STORAGE")
    shell("rm","-rf",DIR)
    shell("mkdir","-p",DIR)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        (path/"plugins").mkdir()
        (path/"plan.json").write_text(json.dumps(plan,separators=(",",":"))+"\n")
        for uid,spec in plan.items():
            if not re.fullmatch("[a-zA-Z0-9_.-]{1,120}",uid) or ".." in uid:raise ValueError("Eklenti adı")
            source=WORK/"packages"/(uid+".cs3")
            if "sha256-"+hashlib.sha256(source.read_bytes()).hexdigest()!=spec["hash"]:raise ValueError("Paket özeti")
            shutil.copyfile(source,path/"plugins"/source.name)
        shutil.copyfile(WORK/"ci"/"SeyirProbe.cs3",path/"plugins"/"SeyirProbe.cs3")
        adb("push",str(path)+"/.",DIR+"/",timeout=120)
    shell("am","start","-n",APP+"/.ui.account.AccountSelectActivity2")
    deadline=time.monotonic()+120+math.ceil(len(plan)/4)*75
    done=False
    while time.monotonic()<deadline:
        time.sleep(7)
        files=set(shell("ls","-1",DIR).splitlines())
        if "failure" in files:break
        if "complete" in files:
            done=True
            break
        if not shell("pidof",APP,check=False):break
    results=shell("head","-c","350000",DIR+"/results.ndjson",check=False)
    shell("am","force-stop",APP,check=False)
    found={}
    for raw in results.splitlines():
        entry=clean(raw,plan)
        if not entry:continue
        if entry["id"] in found:raise ValueError("Çift ölçüm")
        found[entry["id"]]=entry
    rows.extend(found.values())
    print(f"{len(plan)} aday, {len(found)} ölçüm, {sum(a['video']=='ok' for a in found.values())} ilk kare",flush=True)
    print(f"Media3 ile doğrulanan ek örnek sayısı {sum(a.get('player')=='media3' for a in found.values())}",flush=True)
    return done and len(found)==len(plan) and any(x["reason"]!="provider_missing" for x in found.values())

def main():
    run=os.environ["SEYIR_RUN"]
    if (os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("SEYIR_ENVIRONMENT")!="github-hosted"
        or not re.fullmatch("emulator-[0-9]+",adb("get-serialno"))
        or shell("getprop","ro.kernel.qemu")!="1" or shell("getprop","ro.build.version.sdk")!="28"):
        raise SystemExit("Yalnızca GitHub Actions geçici API 28 emülatörü desteklenir.")
    adb("install","-g","-r",str(WORK/"ci"/"app.apk"),timeout=300)
    measurements=[]
    plans=sorted(WORK.glob("tur-*.json"))
    ok=bool(plans)
    for file in plans:
        plan=json.loads(file.read_bytes())
        try:
            ok=run_test(plan,measurements) and ok
        except Exception as e:
            print("Tur tamamlanamadı",type(e).__name__,flush=True)
            ok=False
        if measurements:
            (WORK/"olcum.json").write_text(json.dumps({"run":run,"rows":measurements},separators=(",",":")))
    if not ok:raise SystemExit("Eksik ölçümler var. Önceki geçerli kayıtlar için koruma uygulanacak.")

if __name__=="__main__":
    main()
