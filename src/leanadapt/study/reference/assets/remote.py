"""Inside the RunPod only. Run Lean as a dedicated unprivileged UID in a minimal chroot with seccomp."""
import ctypes as c
import os, resource, sys
from pathlib import Path

root=Path("/opt/leanadapt")
lean=root/"toolchain/bin/lean"
libs=[root/"mathlib/.lake/build/lib/lean",*sorted((root/"mathlib/.lake/packages").glob("*/.lake/build/lib/lean"))]
def inside(p):
    return "/"+str(p.relative_to(root))

sec=c.CDLL("libseccomp.so.2")
sec.seccomp_init.restype=c.c_void_p
ctx=c.c_void_p(sec.seccomp_init(0x7fff0000))
if not ctx:
    sys.exit("seccomp init")
for syscall in "socket socketpair connect bind listen accept accept4 sendto recvfrom sendmsg recvmsg ptrace mount unshare setns bpf io_uring_setup fork vfork".split():
    n=sec.seccomp_syscall_resolve_name(syscall.encode())
    if n<0 or sec.seccomp_rule_add(ctx,0x00050001,n,0)!=0:
        sys.exit("seccomp rule")
work=inside(Path.cwd())
env={"LEAN_SYSROOT":"/toolchain","LEAN_PATH":":".join(map(inside,libs)),"HOME":work,"LANG":"C.UTF-8"}
(root/"proc"/str(os.getpid())).symlink_to("self",target_is_directory=True)
os.chroot(root)
os.chdir(work)
os.setgroups([])
os.setgid(56137)
os.setuid(56137)
for k,v in [(resource.RLIMIT_CPU,300),(resource.RLIMIT_CORE,0),(resource.RLIMIT_FSIZE,0),
            (resource.RLIMIT_NPROC,48)]:
    resource.setrlimit(k,(v,v))
if sec.seccomp_load(ctx)!=0:
    sys.exit("seccomp load")
os.execve(inside(lean),["lean","-j","3","Grade.lean"],env)
