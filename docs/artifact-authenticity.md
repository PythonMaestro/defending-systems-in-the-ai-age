# What the release artifacts do and do not prove

A SHA-256 checksum is the only integrity mechanism this repository ships. It is a
useful mechanism and it is not the same thing as authenticity. This document states
which property each artifact actually provides, so that no reader mistakes a verified
checksum for a verified publisher.

**This project claims none of the following: SLSA compliance at any level, a signed
release, build provenance attestation, notarization, third-party audit, or production
certification.** No such control is implemented, and none should be inferred from a
green CI badge or a matching hash.

---

## 1. Five distinct properties

| Property | Question it answers | Shipped here? |
|---|---|---|
| **Integrity** | Did these bytes change after the hash was recorded? | **Yes** — SHA-256 |
| **Publisher authentication** | Who produced this artifact? | **No** |
| **Signature** | Can the producer's identity be cryptographically verified, offline, by anyone? | **No** |
| **Provenance** | What source, builder and process produced it? | **Partial** — the source commit is recorded, not attested |
| **Reproducible build** | Can an independent party rebuild and get the same result? | **Partial** — content-reproducible, not bit-reproducible (§4) |

### Integrity — what a checksum does

`SHA256SUMS.txt` and the detached `*.zip.sha256` let you detect that a file differs
from what was recorded. This catches truncated downloads, mirror corruption and
accidental modification.

### What a checksum does *not* do

A checksum obtained from the same place as the artifact proves only internal
consistency. An adversary who can replace the archive can replace the `.sha256`
beside it, and both will verify. **The hash binds the file to a published value; it
does not bind either one to a publisher.** That gap is closed by signatures and a
trusted key distribution path, neither of which this project has.

So: verifying the checksum tells you the download was not corrupted. It does not tell
you the archive came from the author.

### Publisher authentication and signatures

There is no release signing key, no `.asc`/`.sig`, no Sigstore entry and no
notarization. If you need to establish origin rather than integrity, the strongest
available signals are external to the artifact: the GitHub repository and release
page under the author's account, and the commit history. Judge those on their own
terms — they are transport-level trust, not cryptographic proof of authorship.

### Provenance

`scripts/build_release.sh` prints the exact source commit it built from, and since
the IR-06 correction it reads file **content** with `git show <commit>:<path>` rather
than copying from the working tree, and refuses to build from a dirty tree unless
`ALLOW_DIRTY=1` is set explicitly. That makes the commit→artifact relationship
reliable *for anyone who runs the build themselves*.

It is **not** attested provenance. Nothing cryptographically binds a downloaded
archive to that commit or to the builder. A third party cannot verify the claim
without rebuilding.

---

## 2. Verifying what is actually verifiable

Use `scripts/verify_release.sh`, which selects one checksum utility, fails closed and
never extracts an archive that did not verify. It does **not** delegate the decision
to `sha256sum -c`: it parses the checksum file, requires exactly one record naming
the requested archive, computes that archive's digest itself, and compares. A
checksum file that lists only unrelated files is refused rather than reported as a
pass (finding IR-02A):

```sh
bash scripts/verify_release.sh defending-systems-in-the-ai-age-companion-v1.0.0-rc.1.zip --extract
```

Exit codes: `0` verified, `1` digest mismatch, `2` cannot verify (usage error,
missing archive or `.sha256`, no valid record for the requested archive, more than
one such record, a checksum file with no usable record at all, or refusal to
overwrite an existing directory), `3` no SHA-256 utility available. A non-zero exit
means **do not use the archive** — see `README.md` §18.

The verifier requires exactly one valid checksum record matching the requested
archive. It independently computes and compares the archive's SHA-256 digest.
Verification fails if no valid matching record exists, multiple valid matching
records exist, or the computed digest differs. Malformed unrelated records may be
ignored with a diagnostic message.

Extraction begins only after successful checksum verification. The helper refuses
extraction when the expected destination directory already exists. If extraction
itself fails after verification, partial files may remain. Do not use a partially
extracted directory; remove it safely and repeat the verified extraction procedure.

Its behaviour is pinned by `scripts/verify_release_tests.sh`, 22 regression cases
built from synthetic local archives, run in CI.

Interpret the result precisely:

- **Verification passed** → the bytes match the recorded hash. Nothing more.
- **Verification failed** → the bytes differ from the record. Could be a corrupt
  download or a substituted file; you cannot distinguish the two from the hash alone.
  Delete it and re-download. If it fails again, stop and do not use it.

---

## 3. The manifest is self-excluding

`SHA256SUMS.txt` cannot contain its own hash. When you run
`sha256sum -c SHA256SUMS.txt` inside an extracted payload, you are checking every
*other* file against that manifest — the manifest itself is the trust anchor of that
check, not one of its subjects. Verify the manifest through the detached archive
checksum, or against `evidence/V4G12_Source_SHA256SUMS.txt` for the original package
payload.

`SHA256SUMS.txt` is **copied from the commit, not regenerated at build time**. That is
deliberate: a build that regenerated the manifest would happily certify whatever it
had just packaged, including unintended working-tree content. Because it is copied,
the committed manifest acts as an independent check on the build — during the IR-06
investigation, an injected working-tree line was caught by exactly this mechanism
(`README.md: FAILED`).

---

## 4. Reproducibility: content, not bytes

Two independent clean builds from the same commit produce:

- **Different ZIP archive hashes.** The ZIP container stores a modification time per
  entry, so the archive bytes differ between builds even when every payload file is
  identical. The archive hash is therefore **not** a reproducibility criterion.
- **Identical payload manifests.** `SHA256SUMS.txt` covers file content only. It is
  byte-identical across builds, and is the **stable build identity** this project uses.

Accordingly the claim made is: **the payload is content-reproducible from a given
commit; the archive is not bit-reproducible.** Anyone comparing archive hashes between
two builds should expect them to differ, and should compare manifest hashes instead.

Making the archive bit-reproducible would require normalizing entry timestamps and
ordering (for example a fixed `SOURCE_DATE_EPOCH` and a deterministic file order).
That is not implemented. Measured evidence is recorded in the V4G15 reports.

---

## 5. Honest summary

- A matching checksum means **the file is intact**.
- It does **not** mean the file is authentic, the build is trusted, the code is
  secure, or the release is certified.
- Passing tests, detected mutations and a green CI run are evidence about **the
  conditions that were tested**. They are not proof of security. See
  `docs/postgresql-tenant-trust-boundary.md` §8 for the same reasoning applied to the
  database lab.
- This is a teaching repository. Treat every artifact as unsigned content from the
  internet, because that is exactly what it is.
