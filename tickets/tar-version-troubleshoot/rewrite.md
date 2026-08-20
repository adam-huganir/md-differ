That rules out my theory. The filesystem is a single ext4 volume with 54 GB free, no symlink, no mount, and `code` does not exist. There is no device boundary anywhere, so a regular `open(O_CREAT)` cannot return `EXDEV` on that filesystem. So the `EXDEV` is not coming from a plain create. I had not reproduced your exact invocation: an absolute `--one-top-level` against an archive with multiple top-level directories (`rust/`, `src/`, `types/`), which forces tar to create a wrapper directory. I straced that case. Both of my theories are wrong, and that result is useful. I straced your exact invocation, an absolute `--one-top-level` against a multi-top-level archive (`rust/`, `src/`, `types/`), on ext4. GNU tar 1.35 only calls `mkdirat` and `openat(O_WRONLY|O_CREAT|O_EXCL)`. It calls no `rename`, `link`, or `linkat`. It succeeds.

That matters because `openat(O_CREAT)` on a single ext4 filesystem with 54 GB free cannot return `EXDEV` on its own. Only `link()` and `rename()` raise `EXDEV` by crossing a filesystem, and tar does not call those here. So tar is not generating this errno. Something underneath tar is injecting `EXDEV` in response to the `openat`. GNU tar reports whatever errno the kernel, or a shim standing in for it, returns. That is why it prints "Cannot open: Invalid cross-device link."

The usual cause of an intercepted `openat` returning a non-obvious errno is a sandbox or an interposed filesystem: gVisor/`runsc` (Google's sandbox, which is documented to return `EXDEV` for operations that cross its gofer/overlay boundary), a seccomp filter with a custom return, or an overlay/9p/FUSE mount that the CI execution sees but your interactive debug shell does not. Your `findmnt` shows the tempdir on `/dev/sda1` ext4, but that is the shell you are typing in now. It may not share a mount namespace with the failing tar run, for example if the pyarmor step runs inside a Docker container or a nested sandbox.

So the two decisive questions are: does it still fail when you run it by hand, and which syscall returns the errno. Run these in that tempdir:

```bash
tar --version | head -1        # confirm it's GNU tar, and which version
rm -rf code
tar --one-top-level="$PWD/code" -xzf code.tar.gz ; echo "interactive rc=$?"
```

If that succeeds interactively, the archive and the filesystem are fine, and the fault lives in the CI execution wrapper: a container or sandbox. The extraction and the debug shell are not running in the same environment. If it still fails here, strace it to find the exact syscall and path:

```bash
strace -f -e trace=openat,open,link,linkat,rename,renameat,renameat2 \
  tar --one-top-level="$PWD/code" -xzf code.tar.gz 2>&1 | grep -i EXDEV | head
```

That line will show whether `openat` returns `EXDEV` (an interposer or sandbox, not tar) or whether some `rename` or `link` call is happening that I have not accounted for.

Two things would help: what `tar --version` reports on the runner, and whether the pyarmor step runs inside a container or sandbox (a `container:` key in the CI job, a `docker run`, gVisor, or anything nested), or directly on the GCE VM. If it runs in a container, tar's `/tmp` there is almost certainly an overlay or gofer mount, not the ext4 you are looking at now.
