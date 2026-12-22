#!/usr/bin/env bash
# 결과를 저장소에 올린다(GitHub Actions 에서만 쓴다). 그사이 다른 작업이 같은 파일을 바꿨으면, 찾은 것은 챙겨 두고 새 목록으로 관문을 다시 돌린 뒤 올린다.
set -u
MSG="$1"; OWN="reports/candidates.json reports/sources.json reports/gaps.json reports/facts.json reports/news.json reports/pages.json state/seen.json state/opened.json state/listed.json state/items.json state/maps.json state/news.json state/auto.json reports/recall.json reports/health.json state/detail.json"
git config user.name "poker-note-bot"; git config user.email "poker-note-bot@users.noreply.github.com"
save() { git add events.json reports state; git diff --cached --quiet || git commit -q -m "$MSG"; }
save
for i in 1 2 3 4 5; do
  if git pull -q --rebase origin main; then git push -q origin HEAD:main && exit 0; sleep $((RANDOM % 6 + 3)); continue; fi
  git rebase --abort || true; K=$(mktemp -d); cp -r reports state "$K"/
  git fetch -q origin main; git reset -q --hard origin/main
  if [ "${KEEP:-}" = 1 ]; then for f in $OWN; do [ -f "$K/$f" ] && cp "$K/$f" "$f"; done; fi
  python tools/links.py --new; python tools/publish.py || true; save
done
echo "올리지 못했습니다"; exit 1
