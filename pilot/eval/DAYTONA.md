# Attach an isolated verifier

The CLI requires an operator-managed, private Daytona sandbox. Offline statistics and prompt preparation need no sandbox. These instructions describe the tested backend. Never run the setup script on the host.

1. Install the optional host SDK with `python -m pip install 'daytona==0.242.0'`. Keep `DAYTONA_API_KEY` in the operator environment only.
2. Check the matching organization's [wallet](https://app.daytona.io/dashboard/billing/wallet), expirations, pending usage, other reservations, [rates](https://www.daytona.io/pricing) and [credit rules](https://www.daytona.io/docs/billing/). Require at least $1 of uncommitted free credit covering the entire lifetime plus a margin. Stop if coverage is uncertain. Record the check time in Unix seconds before provisioning.
3. In a cleanup-protected operator session, create one new private ephemeral Ubuntu 22.04 x86-64 sandbox, 4 vCPUs, 8 GiB RAM, 10 GiB disk, zero GPUs. Use `public=False`, `ephemeral=True`, `auto_stop_interval=10` and `ttl_minutes=18`. Record its ID, organization and hard destruction deadline immediately. Never mount the repository or credentials.
4. Upload only `src/leanadapt/assets/setup_daytona.sh` and run it with Bash as root **inside the new sandbox**. This downloads and checks Lean 4.33.1 and prepares the pinned Mathlib cache. Stop if setup fails or too little time remains. The worker runs Lean under a dedicated unprivileged user with a restricted filesystem, syscall filter and resource limits.
5. On the host set `LEANADAPT_DAYTONA_CHECK` to a private temporary JSON file containing your checked values. Replace every placeholder below. The example deliberately fails the guard.

```json
{"organization_id":"","sandbox_id":"","checked_at":0,"free_usd_available":0}
```

6. Run `leanadapt --data ../DECEMBER-1.0.0.zip evaluate gpt.jsonl -o gpt.scores.jsonl`. Only active Lean jobs, fixed declarations and the isolated worker go to the sandbox. The CLI checks the organization, instance, shape, sandbox state, wallet record age and lifetime before each upload. At least 390 seconds must remain and the deadline must fall within 20 minutes of the wallet check. This operator attestation is not a billing cap.
7. On success, failure or interruption, delete the sandbox in the provisioning session's cleanup path. Confirm it is absent and reconcile usage against the free balance. Discard the temporary check file. The hard TTL backs up cleanup. For a partial run repeat the checks with a fresh sandbox before using `--resume`.
