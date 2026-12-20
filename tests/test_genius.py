import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import collect
import publish


class SourceTests(unittest.TestCase):
    def test_tighter_window_and_buckets(self):
        data = {'primary': {'usedPercent': 12}, 'secondary': {'usedPercent': 88}}
        self.assertEqual(collect.remaining({'rateLimits': data}), 12)
        self.assertEqual(collect.remaining({'rateLimits': data, 'rateLimitsByLimitId': {
            'codex': {'primary': {'usedPercent': 100}}}}), 0)
        self.assertEqual(collect.remaining({'rateLimits': {'primary': {'usedPercent': 99.5}}}), 1)
        self.assertEqual(collect.remaining({'remaining': 0}), 0)

    def test_rejects_invalid_data(self):
        for value in [None, -2, 101, True, 0.1, '5', '5%']:
            with self.assertRaises(ValueError):
                collect.remaining({'remaining': value})
        for data in [{}, {'primary': {'usedPercent': False}},
                     {'primary': {'usedPercent': float('nan')}},
                     {'limitId': 'other', 'secondary': {'usedPercent': 3}}]:
            with self.assertRaises(ValueError):
                collect.remaining({'rateLimits': data})

    def test_quota_endpoint(self):
        with patch('collect.build_opener') as op:
            op.return_value.open.return_value = io.BytesIO(b'{"remaining": 37}')
            self.assertEqual(collect.read_endpoint('https://example.org/quota', 'abc'), 37)
            req = op.return_value.open.call_args.args[0]
            self.assertEqual(req.get_header('Authorization'), 'Bearer abc')
            for url in ['http://example.org', 'file:///invalid', 'https://user@example.org']:
                with self.assertRaises(ValueError):
                    collect.read_endpoint(url)
            self.assertIsNone(collect.NoRedirect().redirect_request(None))
            op.return_value.open.assert_called_once()

    def test_no_raw_errors_or_token_echo(self):
        with patch.dict(os.environ, {'QUOTA_URL': 'https://example.org/secret123'}, clear=True), \
             patch('sys.argv', ['collect.py']), \
             patch('collect.read_endpoint', side_effect=RuntimeError('secret123')), \
             contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(collect.main(), 1)
            self.assertNotIn('secret123', errors.getvalue())

    def test_codex_rpc_sequence(self):
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td) / 'codex'
            fake.write_text("""#!/usr/bin/env python3
import sys, os, json
assert sys.argv[1:] == ['app-server']
assert os.environ['CODEX_ACCESS_TOKEN'] == 'test-only'
assert 'QUOTA_TOKEN' not in os.environ and 'GITHUB_TOKEN' not in os.environ
assert 'GITHUB_OUTPUT' not in os.environ
assert json.loads(input())['method'] == 'initialize'
print(json.dumps({'id': 1, 'result': {}}), flush=True)
assert json.loads(input())['method'] == 'initialized'
assert json.loads(input())['method'] == 'account/rateLimits/read'
print(json.dumps({'method': 'notification'}), flush=True)
print(json.dumps({'id': 2, 'result': {'rateLimits': {'primary': {'usedPercent': 34}}}}), flush=True)
""")
            fake.chmod(0o700)
            with patch.dict(os.environ, {'PATH': td + os.pathsep + os.environ['PATH'],
                                         'QUOTA_TOKEN': 'x', 'GITHUB_TOKEN': 'y',
                                         'GITHUB_OUTPUT': '/fake'}):
                self.assertEqual(collect.read_codex('test-only'), 66)


class BadgeTests(unittest.TestCase):
    def test_inputs(self):
        for value in ['00', '0\nhp=42', '-1', '12.3', '101', '<script>']:
            with self.assertRaises(ValueError):
                publish.parse_hp(value)
        self.assertEqual(publish.parse_hp('0'), 0)
        self.assertIsNone(publish.parse_hp('unknown'))

    def test_boundary_states(self):
        for hp, label in [(None, '信号中断'), (0, '已陨落'), (1, '正在坠机'),
                          (5, '正在坠机'), (6, '残血编程'), (20, '残血编程'),
                          (21, '正在开发'), (100, '正在开发')]:
            svg = publish.render(publish.next_state({}, hp, 10))
            self.assertIn(label, ET.fromstring(svg).get('aria-label'))
            self.assertNotIn('href=', svg)
            self.assertNotIn('<script', svg)

    def test_revival_expires(self):
        revived = publish.next_state({'hp': 0}, 90, 100)
        self.assertIn('原地复活', publish.render(revived))
        self.assertEqual(publish.next_state(revived, 86, 999)['revived_until'], 1000)
        self.assertEqual(publish.next_state(revived, 86, 1000)['revived_until'], 0)

    def test_example_files(self):
        for name, hp in [('online', 86), ('low', 12), ('crash', 3),
                         ('offline', 0), ('revived', 100), ('unknown', None)]:
            state = publish.next_state({'hp': 0} if name == 'revived' else {}, hp, 1)
            self.assertEqual(publish.render(state),
                             Path(f'examples/{name}.svg').read_text(encoding='utf-8'))


class GitTests(unittest.TestCase):
    def test_two_forks_and_no_default_branch_writes(self):
        git = publish.git
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            git('init', '-q', '-b', 'main')
            git('init', '-q', '--bare', 'test.git')
            git('remote', 'add', 'origin', 'test.git')
            git('-c', 'user.name=Local', '-c', 'user.email=test@example.org', 'commit',
                '--allow-empty', '-qm', 'Initial')
            git('push', '-q', 'origin', 'main')
            start = git('ls-remote', 'origin', 'refs/heads/main')
            self.assertTrue(publish.publish('alice/GaaS', 0, 100))
            self.assertFalse(publish.publish('alice/GaaS', 0, 110))
            self.assertTrue(publish.publish('bob/my-fork', 80, 150))
            self.assertNotIn('原地复活', git('--git-dir=test.git', 'show', 'gaas-status:badge.svg'))
            self.assertIn('/bob/my-fork/', publish.markdown('bob/my-fork'))
            self.assertTrue(publish.publish('bob/my-fork', 0, 160))
            self.assertTrue(publish.publish('bob/my-fork', 92, 180))
            self.assertIn('原地复活', git('--git-dir=test.git', 'show', 'gaas-status:badge.svg'))
            self.assertEqual(start, git('ls-remote', 'origin', 'refs/heads/main'))
            self.assertEqual(git('--git-dir=test.git', 'ls-tree', '--name-only', 'gaas-status'),
                             'badge.svg\nstate.json')
            self.assertEqual(git('branch', '--show-current'), 'main')
