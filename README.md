# Mynx Flavoured Workbench

Mynx Flavoured Workbench is the authoritative Minecraft Java 26.2 Fabric workspace for Mynx-flavoured modding, compatibility, resource-pack integration, and private validation.

`main` is the only durable source of truth. Bounded work happens on temporary branches or worktrees, then a coherent checkpoint is reconciled and integrated into `main`. Different projects may be developed and statically validated concurrently without sharing project ownership.

After a successful integration, reconcile the normal primary checkout as part of completion: if it is clean, fast-forward it to current `origin/main`; if it is dirty, first classify and preserve any legitimate work in an appropriate branch, worktree, or local recovery location. Do not leave the primary checkout on a task branch or silently behind `main`; confirm it is clean, current, and contains any newly tracked artifacts before reporting reconciliation complete.

Every official project—including one whose lifecycle is only `PLANNED`—has an immutable UUID and a directory under `projects/` or `resourcepacks/`. Its canonical controls are:

- `WORKBENCH_STATUS.json` for structured identity, scope, current state, evidence, and artifact provenance;
- `TESTING.md` for the current useful runtime procedure;
- `CODEX_LOG.md` for concise append-only task history.

The lifecycle vocabulary is `PLANNED`, `ACTIVE`, `BLOCKED`, `ACCEPTED`, and `PARKED`. Runtime testing is user-directed evidence, not a lifecycle transition: an ACTIVE project may await, pass, fail, or partially complete runtime testing while it remains ACTIVE. `TESTING.md` is lifecycle-neutral. Codex never inspects or manipulates the retired 26.2 Workbench testing profile.

The protected Matcha Flavoured 26.1.2 gameplay instance is permanently off-limits.

## Dashboard

### Windows desktop deployment

Double-click **Mynx Workbench** on the Windows desktop. **Deployment** opens with the actual client inventory and the server update estimate. **Dashboard** opens the shared project and resource-pack view.

For a first installation or an explicitly authorized change of gameplay instance, run the following in PowerShell from the primary checkout. Supply the absolute path of that gameplay instance when prompted. The installer needs Git, Python 3.12 or later, and Windows WebView2. Re-run it to install a newer desktop application from main. Ordinary refreshes fetch project records independently of application upgrades.

```powershell
.\tools\deployment\install.ps1 -Instance (Read-Host "Authorized Modrinth gameplay instance")
```

- **Update all eligible client artifacts** applies a single verified batch. Close Minecraft and Modrinth App first. Select project rows for a smaller batch. **Manage** controls client and server enrollment and historical pins independently. The initial policy enrolls exact installed client matches and applicable recorded server deployments. Ambiguous files remain available for review.
- **Reconcile server inventory** accepts a copied mods folder or a ZIP. Review observed identities, select actual record corrections and approve them. Alternatively, explicitly confirm the recorded baseline. An unresolved review keeps package generation provisional.
- **Prepare server package** writes a local folder with `Upload`, `REMOVE.txt`, `CHANGELOG.txt` and `deployment.json`. The full option includes enrolled Workbench artifacts. For an optional third-party replacement, first import its actual server baseline, then select a locally supplied JAR and confirm its applicability and permission. Keep private packages within their authorized deployment.
- After manually applying a package, choose **Mark as deployed** and check the exact changes that reached the server. Confirmation rechecks main and publishes only the approved server record through an isolated checkout. **Deployment history** can prepare reverse packages when the prior bytes are available.
- **Undo last client deployment** verifies the live files and restores the previous batch, including any changed pack selection. World saves are outside the transaction. On restart, the app checks interrupted transactions and restores their previous consistent state. Unexpected manual edits stop recovery for review.

Local settings, inventories, logs, packages and content-addressed backups live in the current user's LocalAppData folder under `Mynx Workbench`. Modrinth's instance database is read through a scoped read-only connection. Its content scanner imports external replacements. A managed disabled file keeps its disabled physical path because the launcher can restore a missing disabled store entry. Static HTML and Pages retain the read-only dashboard.

### Static dashboard

Generate the self-contained local project view with `python tools/workbench_dashboard.py`, or regenerate it and open it in the default browser with `python tools/workbench_dashboard.py --open`. The ignored output is `WORKBENCH_DASHBOARD.html`; it embeds the current canonical data and needs no server or network connection after generation.

Every finalized current release records its public Workbench Canary as an explicit positive integer in `WORKBENCH_STATUS.json`. Dashboard version labels come only from that field and are always rendered as compact `C<number>` values. Internal versions, embedded mod versions, filenames, hashes, project revisions, and development suffixes remain exact provenance data but never determine the displayed Canary. A genuinely new current release advances exactly once; unchanged bytes and lifecycle, acceptance, evidence, or administrative updates retain the existing ordinal.

Real-server implementation state is a separate human-owned deployed-release record stored by immutable project UUID in `WORKBENCH_SERVER_STATE.json`. A missing record means `NOT DEPLOYED`; a record matching the canonical current release and artifact is `CURRENT`; any differing recorded release/artifact is automatically `OUTDATED`. Set a project to its exact current release with `python tools/workbench_dashboard.py server <project-id-or-uuid> current` (the compatibility alias `yes` also works), or clear its deployment record with `no`; either command regenerates the dashboard. Project IDs, names, and aliases are lookup conveniences only—the durable key remains the UUID.

Each push to authoritative `main` also generates and publishes only the self-contained dashboard HTML through GitHub Pages. The repository remains private; the generated Pages site is intentionally public. Its subtle masthead source SHA identifies the exact deployed `main` commit, so a failed deployment is visible as a temporarily older dashboard rather than a different authority.

`main` and the canonical project controls remain authoritative. Both local and Pages dashboard generation are only convenience/view operations: when artifact work finalizes a new current release, regenerate it when practical; a generation or browser-opening problem must not prevent the project from being committed, integrated, or completed; and regenerating it never creates or advances a project revision. Pages is not a completion gate: ordinary tasks do not wait for, poll, retry, or reconcile deployments. If deployment N fails, `main` remains correct and the public site may show N-1 until the next successful `main` deployment or an explicit manual rerun replaces the site wholesale. No reconciliation database or special recovery state exists.

For a new or changed current JAR, record `built_at` as the RFC 3339 UTC timestamp from the exact finalized and SHA-256-verified bytes. It is durable dashboard/provenance metadata, not release/artifact identity or server deployment state; historical unchanged artifacts may omit it until exact timestamp evidence is available.

This repository begins with clean history. [Minecraft-26.2-Workbench](https://github.com/Resivore/Minecraft-26.2-Workbench) remains the historical archive and frozen import source; its Git and deployment history are intentionally not reproduced here. See `MIGRATION_FREEZE.md` for exact source checkpoints.
