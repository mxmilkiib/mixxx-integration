#!/usr/bin/env python3
import datetime as dt
import os
import re
import subprocess
from pathlib import Path


def env_path(name, default):
    value = os.environ.get(name)
    if value:
        return Path(value).expanduser()
    return Path(default).expanduser()


def default_state_dir():
    external = os.environ.get('MIXXX_INTEGRATION_EXTERNAL_STATE_ROOT')
    if external:
        return Path(external).expanduser()
    xdg_state = os.environ.get('XDG_STATE_HOME')
    if xdg_state:
        return Path(xdg_state).expanduser() / 'mixxx-integration'
    return Path.home() / '.local' / 'state' / 'mixxx-integration'


STATE = env_path('MIXXX_INTEGRATION_STATE_DIR', default_state_dir())
STATUS = env_path('MIXXX_INTEGRATION_STATUS_FILE', '/tmp/mixxx-integration-status')
TEST_LOG_DIR = env_path('MIXXX_INTEGRATION_TEST_LOG_DIR', '/tmp/mixxx-test-logs')
CACHE = env_path('MIXXX_INTEGRATION_CACHE_DIR', Path.home() / '.cache' / 'mixxx-integration')
INTEGRATION = env_path('MIXXX_INTEGRATION_INTEGRATION_DIR', Path.home() / 'src' / 'mixxx-dev' / 'integration')
PUSH_EVENTS = CACHE / 'push-changed' / 'push-events.tsv'

ANSI_RE = re.compile(r'\x1b\[[0-9;]*[A-Za-z]')


def latest_repair_dir():
    candidates = []
    try:
        for path in STATE.glob('*repair*'):
            if not path.is_dir():
                continue
            log = path / 'supervisor.log'
            try:
                mtime = log.stat().st_mtime if log.exists() else path.stat().st_mtime
            except Exception:
                mtime = 0
            candidates.append((mtime, path))
    except Exception:
        pass
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item[0], str(item[1])))[1]


REPAIR = latest_repair_dir()
REPAIR_NAME = REPAIR.name if REPAIR else 'none'


def run(args, timeout=2):
    try:
        proc = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.stdout.strip()
    except Exception:
        return ''


def read_text(path, limit=8192):
    try:
        return path.read_text(errors='replace')[-limit:]
    except Exception:
        return ''


def tail_lines(path, count=8, scan=65536):
    text = read_text(path, scan)
    lines = [ANSI_RE.sub('', line) for line in text.splitlines()]
    return lines[-count:]


def service_state(name):
    active = run(['systemctl', '--user', 'is-active', name]) or 'unknown'
    enabled = run(['systemctl', '--user', 'is-enabled', name]) or 'unknown'
    return active, enabled


def unit_score(name):
    active, enabled = service_state(name)
    score = 0
    if active == 'active':
        score += 4
    elif active in ('activating', 'deactivating'):
        score += 2
    if enabled in ('enabled', 'enabled-runtime', 'indirect'):
        score += 2
    elif enabled not in ('', 'not-found', 'unknown'):
        score += 1
    return score


def repair_service_name():
    if REPAIR is None:
        return 'mixxx-integration-validation@repair.service'
    modern = f'mixxx-integration-validation@{REPAIR_NAME}.service'
    legacy = f'mixxx-integration-{REPAIR_NAME}.service'
    scored = [(unit_score(candidate), index, candidate) for index, candidate in enumerate((modern, legacy))]
    return max(scored, key=lambda item: (item[0], -item[1]))[2]


REPAIR_SERVICE = repair_service_name()


def git_ref(ref):
    return run(['git', '-C', str(INTEGRATION), 'rev-parse', ref])


def short(sha):
    return sha[:12] if sha else '-'


def marker_value(path, key):
    try:
        for line in path.read_text(errors='replace').splitlines():
            if line.startswith(key + ' '):
                return line.split(' ', 1)[1].strip()
    except Exception:
        pass
    return ''


def sentinel_counts():
    counts = {'pass': 0, 'fail': 0, 'other': 0}
    try:
        for path in CACHE.glob('*.tested'):
            try:
                parts = path.read_text(errors='replace').split()
                state = parts[-1] if parts else 'other'
                counts[state if state in counts else 'other'] += 1
            except Exception:
                counts['other'] += 1
    except Exception:
        pass
    return counts


def memory_summary():
    try:
        info = {}
        for line in Path('/proc/meminfo').read_text().splitlines():
            key, value = line.split(':', 1)
            info[key] = int(value.strip().split()[0])
        total = info.get('MemTotal', 0) / 1024 / 1024
        available = info.get('MemAvailable', 0) / 1024 / 1024
        used = total - available
        return f'{used:.0f}/{total:.0f} GiB'
    except Exception:
        return '-'


def df_free(path):
    out = run(['df', '-h', str(path)])
    lines = out.splitlines()
    return lines[1].split()[3] if len(lines) > 1 else '-'


def latest_status_details():
    lines = tail_lines(STATUS, 30)
    latest = lines[-1] if lines else 'no status log output yet'
    current = ''
    eta = ''
    for line in lines:
        match = re.search(r'\.\.\. \[(\d+)/(\d+)\]\s+(\S+)\s+-\s+(.*)', line)
        if match:
            current = f'{match.group(3)}: tree {match.group(1)}/{match.group(2)}, {match.group(4)}'
        if '[ETA ' in line:
            eta = line.strip()
    return latest, current, eta


def infer_stage():
    if REPAIR is None:
        return 'no repair validation state found'

    success = REPAIR / 'success'
    failed = REPAIR / 'failed'
    branch = REPAIR / 'branch-validation.done'
    remerge = REPAIR / 'remerge.done'
    integration = REPAIR / 'integration-validation.done'
    repair_active, _ = service_state(REPAIR_SERVICE)

    if success.exists():
        return f'{REPAIR_NAME} validation complete - awaiting deliberate publication decision'
    if failed.exists():
        return f'{REPAIR_NAME} validation failed - inspect failure marker before restarting'
    if repair_active == 'active':
        if integration.exists():
            return 'final validation bookkeeping'
        if remerge.exists():
            return 'final integration build/test validation'
        if branch.exists():
            return 'same-base integration remerge'
        return 'targeted branch build/test validation'
    if remerge.exists() and not integration.exists():
        return 'integration remerged - validation not currently running'
    return f'no active {REPAIR_NAME} validation'


def main():
    now = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    latest, current, eta = latest_status_details()
    counts = sentinel_counts()
    candidate = marker_value(REPAIR / 'remerge.done', 'candidate') if REPAIR else ''
    integration_head = run(['git', '-C', str(INTEGRATION), 'rev-parse', 'HEAD'])

    checkpoints = []
    for label, filename in (
        ('branches', 'branch-validation.done'),
        ('remerge', 'remerge.done'),
        ('integration', 'integration-validation.done'),
        ('success', 'success'),
        ('failure', 'failed'),
    ):
        present = (REPAIR / filename).exists() if REPAIR else False
        state = 'present' if filename == 'failed' and present else 'done' if present else '-'
        checkpoints.append(f'{label} {state}')

    repair_active, repair_enabled = service_state(REPAIR_SERVICE)
    push_active, _ = service_state('mixxx-integration-push-changed.service')
    push_path_active, _ = service_state('mixxx-integration-push-changed.path')
    inhibitor = run(['systemd-inhibit', '--list', '--no-pager'])
    inhibited = 'yes' if 'Mixxx-integration-exact-validation' in inhibitor else 'no'

    refs = []
    for label, ref in (
        ('integration', 'refs/remotes/origin/integration'),
        ('integrating', 'refs/remotes/origin/integrating'),
        ('integrated', 'refs/remotes/origin/integrated'),
    ):
        refs.append(f'{label} {short(git_ref(ref))}')

    load = '-'
    try:
        load = ' '.join(Path('/proc/loadavg').read_text().split()[:3])
    except Exception:
        pass

    last_push = 'none recorded'
    if PUSH_EVENTS.exists():
        lines = tail_lines(PUSH_EVENTS, 1)
        parts = lines[0].split('\t') if lines else []
        if len(parts) >= 7:
            last_push = f'{parts[2]} {parts[6]} at {parts[1]}'

    print(f'Mixxx integration dashboard - {now}')
    print('=' * 78)
    print(f'Phase: {infer_stage()}')
    if current:
        print(f'Current: {current}')
    print(f'Latest: {latest}')
    if eta:
        print(f'ETA: {eta}')
    print()
    print(f'Repair state: {REPAIR_NAME}')
    print(f'State dir: {STATE}')
    print('Checkpoints: ' + ' | '.join(checkpoints))
    print(f'Candidate: local {short(integration_head)} remerge {short(candidate)}')
    print('Origin: ' + ' | '.join(refs))
    print(f'Services: repair {repair_active}/{repair_enabled} | push {push_active} path {push_path_active} | sleep-lock {inhibited}')
    print(f"Sentinels: pass {counts['pass']} fail {counts['fail']} other {counts['other']} (raw records)")
    print(f'Machine: memory {memory_summary()} | load {load} | free home {df_free(Path.home())} state {df_free(STATE)}')
    print(f'Last push: {last_push}')


if __name__ == '__main__':
    main()
