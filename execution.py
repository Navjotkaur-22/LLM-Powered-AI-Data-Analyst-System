import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from code_policy import validate_code

class ExecutionError(RuntimeError):
    pass

def execute_analysis(df, code, timeout=10):
    valid, error = validate_code(code)
    if not valid:
        raise ExecutionError(error)
    if sys.platform != 'linux':
        raise ExecutionError('Secure execution requires Linux. Use the Docker setup on Windows.')
    payload = json.dumps({'data': df.to_json(orient='table', date_format='iso'), 'code': code}).encode()
    if len(payload) > 32 * 1024 * 1024:
        raise ExecutionError('Dataset exceeds worker transfer limit.')
    env = {'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'LANG': 'C.UTF-8'}
    with tempfile.TemporaryDirectory() as directory:
        proc = subprocess.Popen([sys.executable, '-I', str(Path(__file__).with_name('sandbox_worker.py'))],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                cwd=directory, env=env, start_new_session=True, close_fds=True)
        try:
            output, _ = proc.communicate(payload, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise ExecutionError('Analysis exceeded execution time limit.') from None
    if proc.returncode or len(output) > 100_000:
        raise ExecutionError('Analysis failed or exceeded execution restrictions.')
    try:
        result = json.loads(output)
        text = result['result']
    except (ValueError, KeyError, TypeError):
        raise ExecutionError('Invalid worker response.') from None
    return text + ('\n[Result truncated to display limit.]' if result.get('truncated') else '')
