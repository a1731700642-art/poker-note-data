#!/usr/bin/env python3
"""올린 뒤 관문의 결과를 기다렸다가 보여 준다. 쓰기: python3 tools/wait.py [최대 분=12]"""
import json
import subprocess
import sys
import time

import common as C

def git(*a): return subprocess.run(["git", "-C", C.ROOT, *a], capture_output=True, text=True)
def main():
    want = (C.load("incoming/events.json") or {}).get("stamp", ""); end = time.time() + 60 * (int(sys.argv[1]) if len(sys.argv) > 1 else 12)
    while time.time() < end:
        git("fetch", "-q", "origin", "main"); r = git("show", "origin/main:reports/publish.json")
        try: j = json.loads(r.stdout)
        except ValueError: j = {}
        if j.get("stamp") == want and want:
            git("pull", "-q", "--rebase", "--autostash", "origin", "main"); print(("올라감: " + str(j.get("count")) + "건") if j.get("ok") else "올리지 못함", j.get("at"))
            for k, t in (("errors", "오류"), ("dropped", "뺀 연결"), ("fixed", "고친 연결"), ("warn", "살펴볼 것")):
                for x in j.get(k, []): print(f"  [{t}] {x}")
            sys.exit(0 if j.get("ok") else 1)
        time.sleep(15)
    print("시간 안에 결과가 나오지 않음. GitHub 의 Actions 화면에서 '올리기 관문'을 확인하세요"); sys.exit(2)

main()
