import os
from pathlib import Path
import subprocess
import sys
import pandas as pd
import pytest
from execution import execute_analysis, ExecutionError
from code_policy import validate_code

@pytest.mark.parametrize('code,expected', [
    ("result = df['sales'].sum()", '60'),
    ("result = df.groupby('region')['sales'].sum()", 'N'),
    ("result = df[df['sales'] > 15]['sales'].mean()", '25.0'),
    ("result = df[['sales', 'units']].corr()", 'sales'),
    ("result = df.describe()", 'mean'),
])
def test_real_worker(code, expected):
    df = pd.DataFrame({'sales': [10,20,30], 'units': [1,2,4], 'region': ['N','S','N']})
    assert expected in execute_analysis(df, code)

@pytest.mark.parametrize('code', [
    'while True: pass', 'import os', "result = df.to_string('/tmp/x')",
    'result = df.__class__', "result = df.eval('1+1')", 'result = df.apply(str)',
    'result = [x for x in df]', 'result = (lambda: 1)()', 'df = 1',
    'result = open("x")', 'result = df.to_pickle("x")', 'result = 2 ** 100000000',
])
def test_policy_rejects(code):
    assert not validate_code(code)[0]
    with pytest.raises(ExecutionError): execute_analysis(pd.DataFrame(), code)

def test_timeout_kills_worker():
    with pytest.raises(ExecutionError, match='time limit'):
        execute_analysis(pd.DataFrame({'x':[1]}), 'result = df.sum()', timeout=0.001)

def test_truncation():
    out = execute_analysis(pd.DataFrame({'x':range(150)}), 'result = df')
    assert 'truncated' in out

def test_seccomp_blocks_real_os_operations(tmp_path):
    # Trusted probe exercises the actual OS boundary independent of the AST policy.
    probe = '''
import os, socket, sys
sys.path.insert(0, sys.argv[1])
from sandbox_worker import restrict_syscalls
restrict_syscalls()
for action in [lambda: open('/etc/passwd'), lambda: open(sys.argv[2], 'w'), lambda: socket.socket(), lambda: os.fork()]:
    try:
        action()
    except PermissionError:
        print('blocked')
    else:
        raise SystemExit(3)
'''
    p = subprocess.run([sys.executable, '-c', probe, str(Path(__file__).resolve().parents[1]), str(tmp_path/'forbidden')], capture_output=True, text=True, timeout=10)
    assert p.returncode == 0, p.stderr
    assert p.stdout.splitlines() == ['blocked']*4
    assert not (tmp_path/'forbidden').exists()

def test_worker_does_not_inherit_credentials(monkeypatch):
    import execution
    original = execution.subprocess.Popen
    observed = []
    def capture(*args, **kwargs):
        observed.append(kwargs['env'])
        return original(*args, **kwargs)
    monkeypatch.setenv('OPENAI_API_KEY', 'test-secret-never-transmitted')
    monkeypatch.setattr(execution.subprocess, 'Popen', capture)
    assert execute_analysis(pd.DataFrame({'x':[1]}), "result = df['x'].sum()") == '1'
    assert 'OPENAI_API_KEY' not in observed[0]

def test_memory_limit():
    with pytest.raises(ExecutionError):
        execute_analysis(pd.DataFrame({'x':[1]}), "result = 'x' * 2000000000")
