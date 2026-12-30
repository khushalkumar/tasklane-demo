#!/usr/bin/env bash
mkdir -p results
LOG=results/eval-log.txt
exec > >(tee -a "$LOG") 2>&1
set +e
run_task() {
  name="$1"; shift
  echo "== TASK $name =="
  echo "cmd: $*"
  start=$(date +%s)
  timeout 240 "$@"; code=$?
  end=$(date +%s)
  echo "exit=$code elapsed_s=$((end-start))"
}
echo "== date =="; date -u +%FT%TZ
echo "== adb devices =="; adb devices
echo "== device props =="
for p in ro.product.model ro.build.version.release ro.build.version.sdk ro.product.cpu.abi; do echo "$p=$(adb shell getprop $p)"; done
echo "== maps package =="
adb shell pm list packages | grep -E "maps|chrome" | sort
adb shell dumpsys package com.google.android.apps.maps | grep -m1 versionName
echo "== location mode and accounts (counts only) =="
adb shell settings get secure location_mode
echo "== install lusor-ai =="
npm install -g lusor-ai 2>&1 | tail -5
lusor-ai --version
run_task "0 devices" lusor-ai devices
echo "== clear maps data for cold first run =="
adb shell pm clear com.google.android.apps.maps
sleep 2
run_task "1 cold scrape signed out" lusor-ai scrape app://com.google.android.apps.maps --formats markdown
adb shell dumpsys window windows | grep -i -m5 "mCurrentFocus\|mFocusedApp"
run_task "2 interact state after cold start" lusor-ai interact app://com.google.android.apps.maps --direct '[{"type":"state"}]' --formats markdown
echo "== TASK 3 geo intent place search =="
adb shell am start -a android.intent.action.VIEW -d "geo:28.6129,77.2295?q=India+Gate" -p com.google.android.apps.maps
sleep 8
run_task "3 scrape place result" lusor-ai scrape app://com.google.android.apps.maps --formats markdown
echo "== TASK 4 directions preview intent, no Start tap =="
adb shell am start -a android.intent.action.VIEW -d "https://www.google.com/maps/dir/?api=1\&origin=Connaught+Place+New+Delhi\&destination=India+Gate+New+Delhi\&travelmode=driving" -p com.google.android.apps.maps
sleep 8
run_task "4 scrape directions preview" lusor-ai scrape app://com.google.android.apps.maps --formats markdown
echo "== TASK 5 back out and rescrape =="
adb shell input keyevent 4
sleep 3
run_task "5 scrape after back" lusor-ai scrape app://com.google.android.apps.maps --formats markdown
adb shell dumpsys window windows | grep -i -m5 "mCurrentFocus\|mFocusedApp"
echo "== done =="; date -u +%FT%TZ
