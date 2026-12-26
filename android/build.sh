#!/usr/bin/env bash
set -euo pipefail
# Compile the test-only plugin against Android. No downloaded extension runs on the host.
work=.seyir/ci
mkdir -p "$work"/{stub,classes,dex}
fetch() {
    if [[ ! -f "$2" ]]; then curl --proto '=https' --proto-redir '=https' --retry 3 -fLsS "$1" -o "$2"; fi
    printf '%s  %s\n' "$3" "$2" | sha256sum -c -
}
fetch 'https://github.com/recloudstream/cloudstream/releases/download/v4.9.1/4.9.1.apk' "$work/app.apk" 2b78169337c017e223c6130fea8cbdd14280eac9bd8109670c323c09d15a8f67
fetch 'https://repo.maven.apache.org/maven2/org/jetbrains/kotlin/kotlin-stdlib/2.2.20/kotlin-stdlib-2.2.20.jar' "$work/kotlin.jar" 8836ccffd3585fadda9901244b20d42901d2f3cd581058d8434e2ffabcf3a3e7
if [[ -z "${ANDROID_JAR:-}" ]]; then
    ANDROID_JAR=$(find "$ANDROID_HOME/platforms" -name android.jar | sort -V | tail -1)
fi
cat > "$work/Plugin.java" <<'JAVA'
package com.lagradost.cloudstream3.plugins;
public abstract class Plugin { public abstract void load(android.content.Context context); }
JAVA
# Only the public compile-time superclass signature is needed. This stub is not packaged.
if [[ -n "${ECJ:-}" ]]; then
    compiler=(java -jar "$ECJ" -8 -proc:none)
else
    compiler=(javac --release 8 -proc:none)
fi
"${compiler[@]}" -encoding UTF-8 -cp "$ANDROID_JAR" -d "$work/stub" "$work/Plugin.java"
"${compiler[@]}" -encoding UTF-8 -cp "$ANDROID_JAR:$work/kotlin.jar:$work/stub" -d "$work/classes" android/SeyirProbe.java
if [[ -n "${D8_JAR:-}" ]]; then dex=(java -cp "$D8_JAR" com.android.tools.r8.D8)
else dex=("$(find "$ANDROID_HOME/build-tools" -name d8 -type f | sort -V | tail -1)"); fi
"${dex[@]}" --lib "$ANDROID_JAR" --classpath "$work/kotlin.jar" --classpath "$work/stub" --min-api 28 --output "$work/dex" "$work"/classes/tr/seyir/check/*.class
printf '%s\n' '{"name":"SeyirProbe","version":2,"pluginClassName":"tr.seyir.check.SeyirProbe","requiresResources":false}' > "$work/dex/manifest.json"
python3 -I - <<'PY'
from zipfile import ZipFile,ZIP_DEFLATED
from pathlib import Path
d=Path('.seyir/ci')
with ZipFile(d/'SeyirProbe.cs3','w',compression=ZIP_DEFLATED) as f:
    for n in ('manifest.json','classes.dex'): f.write(d/'dex'/n,n)
PY
