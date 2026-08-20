That rules out my theory cleanly — single ext4, 54 GB free, no symlink, no mount, `code` doesn't even exist. There is no device boundary anywhere, so a regular `open(O_CREAT)` returning `EXDEV` on that filesystem shouldn't be physically possible. That tells me the `EXDEV` isn't coming from a plain create at all. The one thing I didn't faithfully reproduce earlier is your *exact* invocation: an **absolute** `--one-top-level` against an archive with **multiple** top-level dirs (`rust/`, `src/`, `types/`), which forces tar to synthesize a wrapper dir. Let me strace that specific case.Then both of my theories are dead, and that's actually informative. Let me be straight about where that leaves us: I just straced your *exact* invocation — absolute `--one-top-level` against a multi-top-level archive (`rust/`, `src/`, `types/`) — on ext4, and GNU tar 1.35 does nothing but `mkdirat` + `openat(O_WRONLY|O_CREAT|O_EXCL)`. No `rename`, no `link`, no `linkat`. It succeeds.

That matters because `openat(O_CREAT)` on a plain single ext4 with 54 GB free **cannot** return `EXDEV` on its own. `EXDEV` is only ever raised by `link()`/`rename()` crossing a filesystem, and tar isn't calling those here. So tar is not generating this errno itself — **something underneath tar is injecting `EXDEV` in response to the `openat`.** GNU tar just faithfully reports whatever errno the kernel (or a shim standing in for it) handed back, hence "Cannot open: Invalid cross-device link."

The usual thing that intercepts `openat` and hands back a non-obvious errno is a **sandbox or an interposed filesystem**: gVisor/`runsc` (Google's own sandbox — it has a documented habit of returning `EXDEV` for operations that cross its gofer/overlay boundary), a seccomp filter with a custom return, or an overlay/9p/FUSE mount that the *CI execution* sees but your *interactive debug shell* does not. Your `findmnt` shows the tempdir on `/dev/sda1` ext4 — but that's the shell you're typing in now, which may not be the same mount namespace the failing tar ran in (e.g. if the pyarmor step executes inside a Docker container or a nested sandbox).

So the two decisive questions are: does it still fail when *you* run it by hand, and which syscall actually returns the errno. Run these right there in that tempdir:

```bash
tar --version | head -1        # confirm it's GNU tar, and which version
rm -rf code
tar --one-top-level="$PWD/code" -xzf code.tar.gz ; echo "interactive rc=$?"
```

If that *succeeds* interactively, the archive and the filesystem are fine and the fault lives in the CI execution wrapper (container/sandbox) — the extraction and the debug shell aren't running in the same environment. If it still *fails* here, strace it to pin the exact syscall and path:

```bash
strace -f -e trace=openat,open,link,linkat,rename,renameat,renameat2 \
  tar --one-top-level="$PWD/code" -xzf code.tar.gz 2>&1 | grep -i EXDEV | head
```

That one line will tell us definitively whether it's `openat` returning `EXDEV` (→ interposer/sandbox, not tar) or some `rename`/`link` I haven't accounted for.

Two things that would help me a lot: what does `tar --version` say on the runner, and **does the pyarmor step run inside a container or sandbox** (a `container:` in the CI job, a `docker run`, gVisor, anything nested), or directly on the GCE VM? If it's containerized, the answer is almost certainly that tar's `/tmp` in that context is an overlay or gofer mount, not the ext4 you're looking at now.