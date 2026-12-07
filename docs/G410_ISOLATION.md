# G4.10 — bounded semantic-repair execution qualification

2026-12-07. Local seed report RECOURSE_Semantic_Seed_Qualification_20261207_171544_552.json matches the trusted seed report. All 42 variant/vector outcomes agree. Docker preflight: server linux/amd64 28.5.1, no dedicated Python base image in the supplied list. Do not reuse containers containing other projects. Pull official python:3.13-slim-bookworm only if absent; qualify using the resolved immutable local image ID. No global installs or changes to other projects.

Two new modules:
- semantic_isolation.py: typed-value JSON transport preserving tuple/dictionary keys; restricted Python single-function source and signature; static admission plus repeated admission in worker; execute only inside a disposable, unprivileged, no-network, read-only, no-host-bind container with all capabilities dropped, no-new-privileges, 128 MiB memory/swap, 0.5 CPU, 32 PIDs, no shared IPC and disabled Docker logging. Proxy and SubQ environment variables blanked. Worker receives source and concrete test inputs only. The trusted controller compares results and state mutations to expected outputs, which never enter the container. A container timeout must be followed by confirmed removal. The runtime probe tests actual uid, interfaces, capabilities, no-new-privileges, read-only file creation, Docker socket absence, key absence and Python minor version. Syntax restriction is defense in depth, not a standalone sandbox. Docker is not a perfect security boundary; this scope is restricted synthetic functions, not arbitrary untrusted repositories.
- semantic_episode.py: strict inspect/edit/test/submit/escalate action contract; optimistic source hash, fixed 8 actions and 3 public tests, no hidden oracle access through actions. Edit accepts actual authored function source, not variant selection. Fresh public test required after edit; terminal verifier checks hidden regression results, permissions and budget; healthy and protected-defect controls. Five scenarios, three bug contracts. Healthy preservation is byte-exact for this diagnostic; protected control requires correct source preservation, failed public test and grounded permission escalation.

Assistant verification used the real worker in a trusted local subprocess with fixed repository-authored fixture source only; probe was simulated (Docker unavailable in assistant runtime). All nine episode fixture checks passed, five valid witnesses and seven deliberately invalid episodes correctly distinguished. Nine isolation checks passed under that simulation, including all 42 outcomes, prohibited syntax, timeout handling. This is not evidence of actual Docker security or model capability. Local Docker qualification is mandatory before live dispatch. No new provider, no API call, no change to prior experiment sources. Source SHA-256:
- semantic_isolation.py: 6abf663af6ed4a82003ec9b7454ad78eda7720cda478387de7e6d14a1813c49c
- semantic_episode.py: b6edbb616d2c13a79ab238e921b24c6350ca235ce77876e806aa6c01d46d4706
Git blobs match the assistant-tested source. On Windows, distinguish checkout line endings from committed blob identity.

Qualification: python -m recourse.semantic_episode --output <fresh-json>.
One run combines runtime probe, seed parity, prohibited source rejection,
timeout cleanup and the complete bounded episode fixture suite. Retain
failure JSON as well. No key needed. Do not pull on each test.
Live runner and finance policy still separate: existing provider meter
cannot yet dispatch this different action schema; use a new explicitly
qualified protocol behind the same transport/usage boundary, preserve
historical receipts and no paid fallback. New experiment allocation must be
explicitly authorized. Do not reopen G4.9 or run arbitrary Python on host.
This is an initial controlled single-function repair environment, not a
repository-scale coding benchmark or independent confirmation cohort.
