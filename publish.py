"""Render trusted badge strings and publish just the SVG and state on an isolated branch."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time

BRANCH = 'gaas-status'
REF = 'refs/heads/' + BRANCH
LABEL = '天才程序员'
HEART = ('0110110', '1111111', '1111111', '0111110', '0011100', '0001000')


def parse_hp(value):
    if value == 'unknown':
        return None
    if not re.fullmatch(r'(100|[1-9]?[0-9])', value):
        raise ValueError('Expected an integer percentage or unknown')
    return int(value)


def next_state(previous, hp, now):
    until = 0
    if hp is not None and hp > 20:
        if previous.get('hp') == 0:
            until = now + 900
        elif previous.get('revived_until', 0) > now:
            until = previous['revived_until']
    return {'hp': hp, 'revived_until': until}


def style(hp, revived):
    if hp is None:
        return '信号中断', '64748b', 'bac6d4'
    if hp == 0:
        return '0% · 已陨落', 'b42345', 'ff647d'
    if revived:
        return f'{hp}% · 原地复活', '6354c7', 'bcadff'
    if hp <= 5:
        return f'{hp}% · 正在坠机', 'bc4021', 'ff7858'
    if hp <= 20:
        return f'{hp}% · 残血编程', 'a15c05', 'ffbe38'
    return f'{hp}% · 正在开发', '087e65', '44e3a5'


def render(state):
    text, bg, light = style(state['hp'], bool(state['revived_until']))
    heart = ''.join(f'M{x} {y}h1v1h-1z' for y, row in enumerate(HEART)
                    for x, val in enumerate(row) if val == '1')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="208" height="24" viewBox="0 0 208 24" role="img" aria-label="{LABEL} {text}">
  <title>{LABEL} {text}</title>
  <clipPath id="r"><rect width="208" height="24" rx="5"/></clipPath>
  <g clip-path="url(#r)">
    <path fill="#202838" d="M0 0h96v24H0z"/>
    <path fill="#{bg}" d="M96 0h112v24H96z"/>
  </g>
  <g transform="translate(9 6) scale(2)">
    <path fill="#{light}" d="{heart}"/>
    <path fill="white" d="M1 1h1v1H1z"/>
  </g>
  <g fill="white" font-size="12" font-weight="600" text-anchor="middle" font-family="Verdana,DejaVu Sans,PingFang SC,Microsoft YaHei,Noto Sans CJK SC,sans-serif">
    <text x="58" y="16.4">{LABEL}</text>
    <text x="152" y="16.4">{text}</text>
  </g>
</svg>
'''


def git(*args, data=None):
    return subprocess.run(['git', *args], input=data, check=True, text=True,
                          stdout=subprocess.PIPE).stdout.strip()


def publish(repo, hp, now):
    # Never check out the output branch or execute files from it.
    parent = None
    previous = {}
    if git('ls-remote', '--heads', 'origin', REF):
        git('fetch', '--quiet', '--no-tags', '--depth=1', 'origin', REF)
        parent = git('rev-parse', 'FETCH_HEAD')
        names = git('ls-tree', '--name-only', parent).splitlines()
        if names != ['badge.svg', 'state.json']:
            raise ValueError('Refusing to replace unrelated gaas-status branch')
        record = json.loads(git('show', parent + ':state.json'))
        if record.get('repository') == repo:
            previous = record

    state = dict(next_state(previous, hp, now), repository=repo)
    files = {'badge.svg': render(state), 'state.json': json.dumps(state, sort_keys=True) + '\n'}
    entries = []
    for name, content in files.items():
        oid = git('hash-object', '-w', '--stdin', data=content)
        entries.append(f'100644 blob {oid}\t{name}\n')
    tree = git('mktree', data=''.join(entries))
    if parent and tree == git('rev-parse', parent + '^{tree}'):
        return False
    args = ['-p', parent] if parent else []
    commit = git('-c', 'user.name=github-actions[bot]', '-c',
                 'user.email=41898282+github-actions[bot]@users.noreply.github.com',
                 'commit-tree', tree, *args, '-m', 'Update genius badge')
    git('push', '--quiet', 'origin', f'{commit}:{REF}')
    return True


def markdown(repo):
    return f'![{LABEL}](https://raw.githubusercontent.com/{repo}/{REF}/badge.svg)'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--examples', action='store_true')
    args = parser.parse_args()
    if args.examples:
        directory = Path('examples')
        directory.mkdir(exist_ok=True)
        for name, hp in [('online', 86), ('low', 12), ('crash', 3),
                         ('offline', 0), ('revived', 100), ('unknown', None)]:
            state = next_state({'hp': 0} if name == 'revived' else {}, hp, 1)
            (directory / (name + '.svg')).write_text(render(state), encoding='utf-8')
        return

    repo = os.environ['GITHUB_REPOSITORY']
    if not re.fullmatch(r'[\w.-]+/[\w.-]+', repo) or os.getenv('GITHUB_REF') == REF:
        raise ValueError('Invalid repository or branch')
    hp = parse_hp(os.environ['GENIUS_HP'])
    changed = publish(repo, hp, int(time.time()))
    print('Updated' if changed else 'No change')
    snippet = markdown(repo)
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as out:
        print(f'## Genius-as-a-Service\n\n{snippet}\n\n```markdown\n{snippet}\n```', file=out)
    if hp is None:
        raise SystemExit('Quota unavailable. Published the offline signal.')


if __name__ == '__main__':
    main()
