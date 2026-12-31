#!/bin/bash
# The Knesset's day, run by .github/workflows/presence.yml (which says why it is one long run).
#   ONCE=true   one sample and one look at the agendas, whatever the hour
#   LIMIT       seconds after which the next run takes over
set -u
LIMIT=${LIMIT:-19800}
git config user.name "knesset-tracker-bot"
git config user.email "actions@users.noreply.github.com"

hm() { TZ=Asia/Jerusalem date +%H%M; }
today() { TZ=Asia/Jerusalem date +%F; }
dow() { TZ=Asia/Jerusalem date +%w; }        # 0 is Sunday
workday() { [ "$(dow)" -le 4 ]; }

# commits what is there; retries if another run pushed meanwhile. A rebase that stops is undone.
# The daily run writes day.json too, and it is one line, so both changes always collide: ours is the
# newer one and wins ("theirs" in a rebase is the commit being moved). Without this every push after
# the daily run failed, and the samples stayed on the runner.
push() {
  git add data/presence data/cache site/d/day.json
  git diff --cached --quiet || git commit -q -m "$1"
  for _ in 1 2 3 4 5; do
    if git pull -q --rebase --autostash -X theirs && git push -q; then return 0; fi
    git rebase --abort 2>/dev/null || true
    sleep 5
  done
  return 1
}

agendas() {
  python pipeline/fetch_day.py || { echo "agendas not fetched"; return; }
  if [ -n "$(git status --porcelain site/d/day.json)" ]; then
    # a push made with the workflow's own token does not start deploy.yml, so it is asked to run
    push "agenda update" && gh workflow run deploy.yml || echo "agenda not published yet"
  fi
}

# The daily update, from 03:00: the Knesset records late votes until about two, and then nothing until
# the morning. GitHub starts daily.yml's own schedule six to seven hours late, so this run asks for it,
# once a night: a run that began since 03:00, whoever started it, counts. The schedule stays as a second
# update late in the morning, and for Friday and Saturday.
daily() {
  local since runs
  since=$(date -u -d "$(TZ=Asia/Jerusalem date +'%Y-%m-%d 03:00 %z')" +%Y-%m-%dT%H:%M:%SZ)
  runs=$(gh run list --workflow daily.yml --created ">=$since" --limit 1 --json databaseId --jq length) || return 1
  [ "$runs" != 0 ] || { gh workflow run daily.yml && echo "daily update started"; }
}

if [ "${ONCE:-}" = true ]; then
  python pipeline/poll_presence.py && agendas && push "presence sample"
  exit
fi

n=0
asked=        # the date the daily update was last seen to; a run can go on past midnight
while [ $SECONDS -lt "$LIMIT" ]; do
  t=$((10#$(hm)))
  if ! workday; then
    # the evening before Sunday: wait for midnight, but not a whole day
    if [ "$(dow)" = 6 ] && [ $t -ge 2200 ]; then sleep 900; continue; fi
    echo "not a working day"; push "presence sample"; exit
  fi
  if [ "$asked" != "$(today)" ] && [ $t -ge 300 ]; then daily && asked=$(today) || echo "daily update not started, trying again"; fi
  if [ $t -lt 700 ]; then sleep $((900 - $(date +%s) % 900)); continue; fi
  # one failed sample is a gap of a quarter of an hour, not a reason to stop
  python pipeline/poll_presence.py || echo "sample failed"
  if [ $((n % 2)) = 0 ]; then agendas; fi
  if [ $((n % 4)) = 0 ]; then push "presence sample" || echo "not pushed yet, trying again in an hour"; fi
  n=$((n + 1))
  sleep $((900 - $(date +%s) % 900))
done
push "presence sample" || { echo "samples not pushed"; exit 1; }
# this run is near its limit and the week goes on: hand over
if workday; then gh workflow run presence.yml && echo "handed over"; fi
