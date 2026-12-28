# HarborDesk Chapter 9 — Delivery control and evidence plan

*Defending Systems in the AI Age* | Ajeet Kumar Chakrawarty | December 22, 2026

**Status:** proposed architecture and verification plan; 33 local policy cases observed. No actual package installation, build, repository policy, CI service, cloud deployment, vulnerability scan or admission enforcement was executed.

## 1. Threat and requirement mapping

B10 (delivery/control plane), T-13, ADR-SEC-09, CTRL-11 and BUILD-001 retain their established meanings. Related boundaries B9 (key custody), B7 (evidence) and B12 (recovery) remain separate. BF-26, BF-27 and BF-28 are book-wide dependency, delivery and supplier families; BF-08, BF-24 and BF-38 apply to exposure, secrets and unauthorized change. The coverage is partial, not proof that any real-system family has been closed.

## 2. Candidate repository policy

| Protected item | Proposed rule | Accountable role | Evidence to retain |
|---|---|---|---|
| Main source | Approved review and required checks for the exact revision; contributor cannot approve their own bypass | Application owner | Effective policy, accepted/rejected test change |
| Workflow definitions and build config | Delivery-specific review; approved immutable workflow dependencies | Delivery owner | Review and workflow version |
| Dependency lock and sources | Approved sources, pinned versions and hashes using ecosystem tooling; reviewed updates | Component owner | Lock revision, selected distribution hashes and material inventory |
| IaC, IAM, network and tool configuration | Resource-appropriate independent approval | Platform and AI owners | Changes, review and effective policy |
| Privileged repository settings | Restricted administrative role; independent event review | Platform owner | Configuration audit and role tests |
| Secrets | No production secrets for untrusted validation; scoped short-lived identities for authorized work | Key custodian | Credential scope and issuance/revocation evidence |

A reviewer must validate the actual feature set of the selected repository platform. These are proposed requirements rather than platform-specific settings which have been applied.

## 3. Candidate pipeline stages

1. Validate untrusted changes in isolated environment, no production secrets, no release publication or deployment authority.
2. Establish an exact approved source revision and build definition.
3. Resolve materials from approved sources under reviewed lock; check hashes, inventory and findings.
4. Build with restricted identity; produce immutable artifact and independently generated build provenance.
5. Produce relevant actual artifact-derived SBOM and vulnerability evidence; retain limitations and scoped exception records.
6. Verify artifact, provenance, builder and source expectations with trusted verification configuration.
7. Obtain independent, current approval bound to artifact digest, release record and environment.
8. Admit only verified immutable artifact to the authorized target; prevent unauthorized alternative deployment paths.
9. Emit protected decision event; retain a scoped rollback and evidence recovery procedure.

A real CI workflow needs platform-specific identity, storage, isolation and deployment choices. Do not use a demonstration script as the actual enforcement mechanism. This chapter intentionally avoids generating a ready-to-deploy workflow with unverified settings.

## 4. Synthetic locked material manifest

The following records are the approved synthetic fixture inputs generated from the literal blobs used by the local test file. Their names and versions do not refer to real packages and must not be placed in a package manager. They illustrate exact identity, version, origin and byte integrity only.

```json
{
  "dependencies": [
    {
      "name": "fixture-a",
      "version": "1.0",
      "origin": "approved-fixture-registry",
      "sha256": "3b0a7ca3a01569f4af07368009f9b6480354618beb93b7241df7c3dcf22619f5"
    },
    {
      "name": "fixture-b",
      "version": "1.0",
      "origin": "approved-fixture-registry",
      "sha256": "11ae3038c1fe627502b6596d5598808bb5339e26b1bfed1924adec0458cc1b26"
    }
  ]
}
```

The local gate's expected manifest is generated from its fixed trusted test constants, not loaded from this document. No actual lockfile, package resolver or SBOM extraction was used. For a real lock, record supported package distribution digests and transitive resolution using reviewed ecosystem tooling.

## 5. BUILD-001 evidence decomposition

| Test ID | Proposed requirement | Local evidence from Chapter 9 | Actual environment verification still required |
|---|---|---|---|
| BUILD-001-A | Only approved actor/environment with policy available | 4 cases including authorized path | Authenticate actual release identity; policy and environment enforcement |
| BUILD-001-B | Approved locked material identities and digest | 6 cases | Use actual lock and resolver, account for all materials, prevent unapproved install/build components |
| BUILD-001-C | Provenance authentic under approved verifier | 3 cases | Trust-root policy, signing key custody, authentic builder-generated evidence and revocation procedures |
| BUILD-001-D | Bind release and evidence to exact artifact, source and build | 9 cases | Actual repository, commit, workflow, builder, subject digest, inventory provenance and final artifact admission |
| BUILD-001-E | Independent current approval for exact release and target | 7 cases | Actual reviewer/deployer role; protect approval data, time, updates and concurrent deployment |
| BUILD-001-F | Current relevant risk evidence | 4 cases | Actual vulnerability scan and reviewed exceptions, evidence age and artifact identity |
| BUILD-001-G | Untrusted changes have no privileged delivery effect | Not run | Test disposable contributor and build identities against repository and environment policy |
| BUILD-001-H | Denied actual release leaves previous runtime unchanged | In-memory list only; no deployment | Representative deployment and alternative-route denial tests |
| BUILD-001-I | Protected events, containment and recovery | Fixed reason categories only | Independent event access/health, scoped suspension, rebuild and rollback/recovery exercise |

Local cases total 33 (A–F). BUILD-001 remains open: all representative deployment evidence is pending. Actual results should be linked in the existing unified evidence ledger at the next controlled consolidation. INV-03 remains a separate business sensitive-write feature gate, not proven by deployment-review fixture.

## 6. Observed execution record

- Python 3.12.16, Cryptography 50.0.0.
- File: HarborDesk_Chapter09_Release_Policy_Lab_v0.1.py.
- Actual run: 33 tests passed.
- SHA-256: 79ba99f7e1f758dfcd90f5712716b873ab629b95e64210cb56b19b3555a5efb9.
- All test records use synthetic identities and bytes. No samples from production or real credentials.
- Recorded cumulative cases: prior 120 across chapters 4–8 and composition model + 33 newly executed = 153. The prior tests were not rerun. None of these counts is a count of fixed vulnerabilities.

## 7. Release decision record template

Record release artifact digest, provenance verification identity/result, reviewed source, lock and inventory revision, vulnerability evidence scope and timestamp, approval identity and target, policy version, admission decision, deployment identity, observed result, safe event ID, exception/expiry if applicable, remaining risk and accountable reviewer. Capture authorized positive and negative outcomes. Do not store real credentials or sensitive customer content in the test transcript.

Next chapter: AI-Generated Code and Developer Agents.
