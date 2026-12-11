"""Linux-only worker. Filter is installed before generated code executes."""
import ctypes
import errno
import json
import resource
import sys
from io import StringIO
from pathlib import Path

# Isolated mode ignores PYTHONPATH; add only this trusted application directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from code_policy import validate_code, BUILTINS


def restrict_syscalls():
    lib = ctypes.CDLL('libseccomp.so.2', use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    # Default deny: no open, socket, clone, execve, ptrace, mount or process signalling.
    ctx = lib.seccomp_init(0x00050000 | errno.EPERM)
    if not ctx:
        raise RuntimeError('Sandbox unavailable')
    try:
        allowed = 'read write close fstat newfstatat lseek mmap mprotect munmap brk mremap madvise rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack futex clock_gettime clock_nanosleep nanosleep getpid gettid getuid geteuid getgid getegid getrandom sched_yield sched_getaffinity uname getrusage times exit exit_group'.split()
        for name in allowed:
            number = lib.seccomp_syscall_resolve_name(name.encode())
            if number >= 0 and lib.seccomp_rule_add(ctx, 0x7fff0000, number, 0) != 0:
                raise RuntimeError('Sandbox rule failed')
        if lib.seccomp_load(ctx) != 0:
            raise RuntimeError('Sandbox activation failed')
    finally:
        lib.seccomp_release(ctx)


def main():
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    import pandas as pd
    payload = json.loads(sys.stdin.buffer.read(32 * 1024 * 1024 + 1))
    valid, error = validate_code(payload['code'])
    if not valid:
        raise ValueError(error)
    df = pd.read_json(StringIO(payload['data']), orient='table')
    compiled = compile(payload['code'], '<analysis>', 'exec')
    scope = {'df': df, '__builtins__': BUILTINS}
    # Pre-load display helpers before filesystem access is denied.
    df.head(1).to_string()
    restrict_syscalls()
    exec(compiled, scope, scope)
    result = scope['result']
    truncated = False
    if isinstance(result, (pd.DataFrame, pd.Series)):
        truncated = len(result) > 100
        text = result.head(100).to_string(max_rows=100)
    else:
        text = str(result)
    truncated |= len(text) > 12000
    print(json.dumps({'result': text[:12000], 'truncated': truncated}))

if __name__ == '__main__':
    try:
        main()
    except BaseException:
        print(json.dumps({'error': 'Analysis failed or exceeded execution restrictions.'}))
        sys.exit(1)
