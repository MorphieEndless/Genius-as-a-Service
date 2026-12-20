"""Read a single quota snapshot. Public output is limited to a number or 'unknown'."""
import argparse
import json
import math
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
from threading import Thread
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


def remaining(snapshot):
    """Accept the Codex RPC result, or the small documented HTTP response."""
    if 'remaining' in snapshot:
        value = snapshot['remaining']
        if type(value) is not int or not 0 <= value <= 100:
            raise ValueError('Invalid remaining percentage')
        return value

    buckets = snapshot.get('rateLimitsByLimitId') or {}
    bucket = buckets.get('codex') or snapshot.get('rateLimits') or {}
    if bucket.get('limitId') not in (None, 'codex'):
        raise ValueError('No Codex quota bucket')
    amounts = []
    for key in ('primary', 'secondary'):
        window = bucket.get(key)
        if window is None:
            continue
        used = window.get('usedPercent')
        if type(used) not in (int, float) or not math.isfinite(used) or used < 0:
            raise ValueError('Invalid usage')
        amounts.append(max(0, 100 - used))
    if not amounts:
        raise ValueError('Missing quota windows')
    lowest = min(amounts)
    return max(1, math.floor(lowest)) if lowest else 0


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read_endpoint(url, token=''):
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None:
        raise ValueError('Use HTTPS without embedded credentials')
    headers = {'Accept': 'application/json', 'User-Agent': 'Genius-as-a-Service/1'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = Request(url, headers=headers)
    with build_opener(NoRedirect()).open(req, timeout=15) as response:
        payload = response.read(65537)
    if len(payload) > 65536:
        raise ValueError('Oversized response')
    return remaining(json.loads(payload))


def read_codex(token=None):
    """A token gets a fresh CLI home. Local mode uses the user's existing CLI login."""
    with tempfile.TemporaryDirectory() as root:
        env = {key: os.environ[key] for key in ('PATH', 'HOME', 'LANG', 'CODEX_HOME')
               if key in os.environ}
        if token is not None:
            if not token:
                raise ValueError('Empty token')
            env.update(HOME=root, CODEX_HOME=root, CODEX_ACCESS_TOKEN=token)
        proc = subprocess.Popen(
            ['codex', 'app-server'], env=env, cwd=root,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        replies = queue.Queue()

        def read_lines():
            try:
                for line in proc.stdout:
                    replies.put(line)
            finally:
                replies.put(None)

        reader = Thread(target=read_lines, daemon=True)
        reader.start()
        deadline = time.monotonic() + 40

        def call(method, request_id=None, params=None):
            packet = {'method': method}
            if request_id is not None:
                packet['id'] = request_id
            if params is not None:
                packet['params'] = params
            proc.stdin.write((json.dumps(packet) + '\n').encode())
            proc.stdin.flush()
            if request_id is None:
                return
            while time.monotonic() < deadline:
                line = replies.get(timeout=max(0, deadline - time.monotonic()))
                if line is None:
                    raise RuntimeError('CLI exited')
                reply = json.loads(line)
                if reply.get('id') != request_id:
                    continue
                if 'error' in reply:
                    raise RuntimeError('RPC failed')
                return reply['result']
            raise TimeoutError

        try:
            call('initialize', 1, {'clientInfo': {
                'name': 'genius_badge', 'title': 'Genius-as-a-Service', 'version': '1.0.0'
            }})
            call('initialized', params={})
            return remaining(call('account/rateLimits/read', 2))
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            reader.join(timeout=1)
            proc.stdin.close()
            proc.stdout.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local', action='store_true', help='Use a local Codex login outside CI')
    args = parser.parse_args()
    try:
        if args.local:
            if os.getenv('GITHUB_ACTIONS'):
                raise ValueError('Local mode cannot run on Actions')
            hp = read_codex()
        elif os.getenv('QUOTA_URL') and not os.getenv('CODEX_ACCESS_TOKEN'):
            hp = read_endpoint(os.environ['QUOTA_URL'], os.getenv('QUOTA_TOKEN', ''))
        elif os.getenv('CODEX_ACCESS_TOKEN') and not os.getenv('QUOTA_URL'):
            hp = read_codex(os.environ['CODEX_ACCESS_TOKEN'])
        else:
            raise ValueError('Select exactly one source')
    except Exception:
        # URLs, subprocess details and even exception text can contain credentials.
        print('Quota unavailable. Check source permissions, expiry and response format.',
              file=sys.stderr)
        return 1
    if args.local:
        print(json.dumps({'remaining': hp}))
    else:
        print(hp)
    return 0


if __name__ == '__main__':
    sys.exit(main())
