# Stage 7: one-container compatibility probe

[Evidence and decision](../../docs/harness/stage-7-container-probe.md) · [Plan](../../docs/harness/plan.md#stage-7--prove-the-single-container-deployment)

This is not `smat run`. Build locally from a trusted checkout, using Python 3.12
and a Linux Docker engine with cgroup v2. The build downloads packages, including
[the integrity-checked Copilot CLI](../copilot/build.py). Keep the image local.

```sh
python3 -m probes.harness.build  # optionally: --archive /path/to/copilot.tgz
python3 -m probes.harness.probe
```

The runner pins the local image ID, uses two disposable Docker volumes, starts
one offline application container, removes it, and starts its replacement.
No database, account, model service or host repository is required. It removes
both volumes on exit. After a hard interruption inspect containers named
`smat-stage7-*` and volumes labelled `smat.probe=true` before removing anything.

### Optional host-disk test

Point `--bind-root` at a private directory containing `smat-home/` and `work/`.
The runner creates and removes a fresh temporary **subdirectory** in each.
It never mounts the parents or existing sign-ins. The subdirectories must be
writable as container UID:GID 10001:10001. On native Linux, run this option as
the matching user with Docker access, or use the default volumes. Do not open
home permissions to other users. The home must support loading native modules
from `.cache/copilot/`; a `noexec` mount can prevent CLI startup.

```sh
python3 -m probes.harness.probe --bind-root /path/to/dedicated-parent
```

If running this launcher **inside a development container**, the daemon sees
the host's source path, not the development container's path. For a dedicated
bind at `/smat-volume`, use:

```sh
root=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/smat-volume"}}{{.Source}}{{end}}{{end}}' "$(hostname)")
test -n "$root" && python3 -m probes.harness.probe --bind-root /smat-volume --daemon-root "$root"
```

### Optional online checks (no model prompts)

Run only with permission. Use a **fresh, dedicated** home and an empty work
directory outside your checkout. These checks mount the actual directories,
not temporary children. Set `root` to the absolute path on the **daemon host**.
Both must be private, accessible to 10001:10001 and writable. Start with empty
mounts, not the host home, a normal CLI profile or untrusted files. Never pass
credentials, SSH agents, Docker sockets, host networking or published ports.

```sh
root=/absolute/path/to/dedicated-parent
image=$(docker image inspect --format '{{.Id}}' smat-harness-probe:1.0.129)
start_login() {
  docker run -d --rm --name smat-stage7-login --init --read-only \
    --network=bridge --security-opt=no-new-privileges --cap-drop=ALL \
    --cpus=2 --memory=2g --pids-limit=256 --tmpfs=/tmp:rw,size=256m,mode=1777 \
    --mount "type=bind,src=$root/smat-home,dst=/smat-home" \
    --mount "type=bind,src=$root/work,dst=/work" \
    --entrypoint sleep "$image" 7200
}
start_login
docker exec smat-stage7-login python -m probes.harness.access paper
```

`paper` checks the title on the public SMAT abstract over HTTPS. **Sign-in is
separate.** The image has no desktop keyring. `gh` may automatically store its
OAuth token in plaintext; Copilot may ask about file storage. The wrapper requires
consent before either login. Decline if unsuitable. Keep device codes in your
own terminal, review requested scopes and check the account in the browser.
Never paste codes, tokens, config contents or CLI logs into a task or chat.

```sh
docker exec -it smat-stage7-login python -m probes.harness.access copilot
docker exec -it smat-stage7-login python -m probes.harness.access github
docker exec smat-stage7-login python -m probes.harness.access check
# After both commands finish, replace the container, not the mounts.
docker stop smat-stage7-login
start_login
docker exec smat-stage7-login python -m probes.harness.access check
# Only when explicitly authorized to read microsoft/FreeHand#734:
docker exec smat-stage7-login python -m probes.harness.access issue
docker stop smat-stage7-login
```

`check` runs `copilot sessions list --remote --limit 1 --json` with an empty
GitHub CLI configuration directory, then `gh auth status` against github.com.
Results are discarded; only success/failure is printed. The `issue` check asks
`gh issue view` for the number only. No model prompt, publication or automatic
login retry. An unsuccessful remote list can mean a missing service grant or
network problem, not just a bad login. Resolve access explicitly; don't switch
accounts. The two-hour container expires; files and grants persist. To retire a
test account connection revoke the grants in GitHub, then remove only dedicated
test data if no longer needed. Stopping the container is not logout.
