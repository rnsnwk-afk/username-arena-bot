#!/usr/bin/env bash
# Local e2e helper: admin = lotbot userbot session, voter = account_20146 (its own app creds).
set -euo pipefail
cd "$(dirname "$0")"
eval "$(python3 - <<'PY'
import json, shlex
from dotenv import dotenv_values
lot = dotenv_values('/root/lotbot/.env'); me = dotenv_values('.env')
acc = json.load(open('.sessions/voter.json'))
print(f"export API_ID={lot['API_ID']} API_HASH={shlex.quote(lot['API_HASH'])}")
print(f"export VOTER_API_ID={acc['app_id']} VOTER_API_HASH={shlex.quote(acc['app_hash'])}")
PY
)"
export ADMIN_SESSION=.sessions/admin VOTER_SESSION=.sessions/voter
: "${BOT_USERNAME:?set BOT_USERNAME=<your test bot username>}"
python3 -m tests.e2e_telethon
