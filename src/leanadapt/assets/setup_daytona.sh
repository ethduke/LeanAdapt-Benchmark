#!/usr/bin/env bash
# Run only inside a new disposable Ubuntu Daytona CPU sandbox.
set -euo pipefail
test "$(id -u)" = 0 && test "$(uname -m)" = x86_64 || exit 1
test -f /sys/fs/cgroup/memory.max
test "$(cat /sys/fs/cgroup/memory.max)" = 8589934592
mkdir /opt/leanadapt
cd /opt/leanadapt
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq > /tmp/la-apt.log
apt-get install -y -qq zstd curl git python3 libseccomp2 ca-certificates >>/tmp/la-apt.log
mkdir -p toolchain
if [ ! -x toolchain/bin/lean ]; then
 curl -fLsS --retry 2 https://github.com/leanprover/lean4/releases/download/v4.33.1/lean-4.33.1-linux.tar.zst -o /tmp/lean.tar.zst
 echo "890afd185370f85666025b883914ab4f4b339136f8c96167b69cfb62aecaf235  /tmp/lean.tar.zst" | sha256sum -c -
 tar --zstd -xf /tmp/lean.tar.zst --strip-components=1 -C toolchain
 rm /tmp/lean.tar.zst
fi
export PATH=/opt/leanadapt/toolchain/bin:$PATH
lean --version
if [ ! -d mathlib/.git ]; then
 mkdir -p mathlib
 git -C mathlib init -q
 git -C mathlib remote add origin https://github.com/leanprover-community/mathlib4
fi
cd mathlib
git fetch --quiet --depth=1 origin 0df444a360eaa60ab8c11dca51a86af692955474
git checkout -q FETCH_HEAD
test "$(cat lean-toolchain)" = leanprover/lean4:v4.33.1
lake build cache >/tmp/cache-build.log 2>&1 || { tail -c 490 /tmp/cache-build.log; exit 1; }
find /opt/leanadapt/toolchain/lib/lean -type f \( -name '*.a' -o -name '*.ilean' \) -delete
df -h /opt
# The compressed cache plus generated editor and C files can fill the disk.
if ! lake env .lake/build/bin/cache get >/tmp/la-cache.log 2>&1; then
  grep -q 'No space left on device' /tmp/la-cache.log || { tail -c 600 /tmp/la-cache.log; exit 1; }
  grep -q "decompression(s) failed" /tmp/la-cache.log || exit 1
  find .lake/build -type f \( -name '*.ilean' -o -name '*.c' -o -name '*.c.hash' \) -delete
  lake env .lake/build/bin/cache unpack >/tmp/la-retry.log 2>&1 || { tail -c 600 /tmp/la-retry.log; exit 1; }
fi
test -s .lake/build/lib/lean/Mathlib.olean
cd ..
for file in $(ldd toolchain/bin/lean | awk '/=> \//{print $3} /^\s*\//{print $1}'); do
 case $file in /lib*|/usr/lib*) cp -L --parents "$file" . ;; esac
done
cp -L --parents /lib64/ld-linux-x86-64.so.2 .
df -h /opt | tail -1
mkdir -p proc/self
ln -sfn /toolchain/bin/lean proc/self/exe
mkdir -p dev
head -c 1048576 /dev/urandom >dev/urandom
touch dev/null
chmod o+x mathlib/.lake/packages
for lib in mathlib mathlib/.lake/packages/*; do
  if [ -d "$lib/.lake/build/lib/lean" ]; then
    chmod o+x "$lib" "$lib/.lake" "$lib/.lake/build" "$lib/.lake/build/lib"
    chmod -R o+rX "$lib/.lake/build/lib/lean"
  fi
done
echo ready
