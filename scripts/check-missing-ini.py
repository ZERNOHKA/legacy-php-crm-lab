"""Reproduce the CLI/CGI mismatch in a disposable web container."""

import json
import subprocess

from smoke import check_web_config


# Only the disposable container changes permissions. No host ports are published.
probe = """
chmod 600 /etc/php533/php.ini
php /opt/lab/check-runtime.php
start-apache >&2 &
for attempt in 1 2 3 4 5 6 7 8 9 10; do
    if curl -s --max-time 5 -o /tmp/health -w '%{http_code}' http://127.0.0.1/health > /tmp/code; then
        cat /tmp/code
        echo
        cat /tmp/health
        exit 0
    fi
    sleep 1
done
echo 'Apache did not respond' >&2
exit 1
"""


def main():
    result = subprocess.run(
        ["docker", "compose", "run", "--rm", "--no-deps", "-T", "web", "sh", "-ec", probe],
        check=True, text=True, stdout=subprocess.PIPE, timeout=60,
    )
    cli, code, body = result.stdout.split("\n", 2)
    runtime = json.loads(cli)
    health = json.loads(body)
    if runtime["sapi"] != "cli" or runtime["ok"] is not True:
        raise SystemExit("CLI did not load the expected configuration")
    if not (code == "503" and health["ok"] is False and health["sapi"] == "cgi-fcgi"
            and health["ini"] is False and health["clients"] == 5):
        raise SystemExit("Expected CGI without php.ini and a working database, got HTTP " + code + " " + body)
    try:
        check_web_config(int(code), body)
    except AssertionError as error:
        if "CGI did not load php.ini" not in str(error):
            raise
    else:
        raise SystemExit("Smoke check accepted a missing php.ini")
    print("PASS CLI loaded " + runtime["ini"] + ", CGI returned HTTP 503 with ini=false and five clients")


if __name__ == "__main__":
    main()
