# G0: model-free API qualification

Temporary qualification fixture, not the production simulator or research verifier.
The same e2e test must pass in reference mode and fail specifically with
`G0_DUPLICATE_COMMIT_DETECTED` in duplicate_commit mode. Both runs start a
fresh loopback server. The test independently checks bytes and committed effect count.
No UI, agent fixture, model configuration, provider SDK, external action or credential is used.
Live inference remains disabled by scope: no provider adapter or inference entry point exists.
Before any live inference, implement and qualify an explicit fail-closed budget guard.

From this directory, with RECOURSE_PYTHON pointing to the project venv:

- `npm.cmd install --save-dev --save-exact e2e @e2e-dev/web`
- `npm.cmd run test:e2e` with `RECOURSE_SMOKE_MODE=reference`
- `npm.cmd run test:e2e` with `RECOURSE_SMOKE_MODE=duplicate_commit`

Commit the resolved package lock. Keep `.e2e`, node_modules and raw evidence local.
A runner/setup failure is not a killed mutant. Preserve report.json for both runs and
check that the mutant failure is the named assertion, not a startup error.
