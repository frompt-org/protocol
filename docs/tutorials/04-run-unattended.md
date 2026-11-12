# Tutorial 4 — run unattended

**You end with:** agents that resolve frompts by id from a catalog you registered once, with no digest
typed — and that refuse anything that does not verify.

## 1. Choose where this client keeps its trust

```
export FPA_WORKSPACE=~/.config/frompt
```

The **workspace** holds what this client trusts: its `allowed_signers`, the registrations in
`fpa.registered`, the pins in `fpa.lock`, and the freshness floors and adoption record in `.fpa/`.
Without `FPA_WORKSPACE` it is the tool checkout itself. One workspace per set of agents that should
share a consent record: per user, per machine (provisioned by your fleet tooling), or per project.

## 2. Register the catalog, once

```
fp-register https://raw.githubusercontent.com/frompt-org/catalog/main \
  --key SHA256:x4Z+wsX1wVrBt5SV/NWWgPfapXlpcmSk3rqZ36Y/rKY --pin version
```

`--key` is the publisher's fingerprint, obtained from somewhere other than the catalog. The
publisher's key is read from the catalog and trusted only if it matches it (FPA.md M7a). If you
received the key itself, `--trust <file>` takes it instead: a file with that one key, which
must be the key that signs. Either way the key goes into the trust root under a name the
workspace derives from the address you registered,
`at://raw.githubusercontent.com/frompt-org/catalog/main` here, not under the name the catalog
serves: `fp-register` shows that as the catalog's claim and does not use it. The `http` and
`https` forms of one address share a name on purpose, so a different key for the other scheme is
refused like any other new key at a registered address.

A key keeps its name. Unregistered and registered again at an address this workspace already
binds to that name, it gets back the line it had, options included, so the floors and bindings
recorded under it still apply; at any other address it is named after that address. A publisher that really rotates its key is
unregistered and registered again with the new key at the same address, and the new key takes
the name. A new key at an address whose catalog is bound to another name is refused, and
`fp-register` prints the binding and floor entries the pilot would clear (FPA.md M6b).
`fp-register --check-names` lists every trust-root name, the addresses its key is registered at,
the bindings kept for unregistered keys and the kept lines, which live in `.fpa/key-names.json`
(delete an entry there to forget one), and changes nothing. The registration line in
`fpa.registered` records the catalog, the key's fingerprint, the pin mode, when, and who. That line
is the consent.

## 3. Pin, then resolve by id

```
fp-lock --update pr-review --from https://raw.githubusercontent.com/frompt-org/catalog/main
fp-resolve pr-review --from https://raw.githubusercontent.com/frompt-org/catalog/main
```

The manifest is verified first — signature against your key, the registered fingerprint, expiry,
the freshness floor — and only then is the document fetched and checked against the digest it
names.

`--pin latest` floats to each new version. `version` and `digest` require a matching line in
`fpa.lock`, so a bump arrives only as a re-pin somebody reviews: `fp-lock --update <id> --from
<catalog>`, which pins the latest version after verifying it.

## 4. The managed path

```
fp-verify pr-review --from https://raw.githubusercontent.com/frompt-org/catalog/main
```

No human at all: a signature authorizes, and anything that cannot be verified fails closed.

## Why each check is there

Ceremony is for a human at a keyboard. Two other contexts have no human at use time, so each replaces the phrase with something an agent can check by itself.

**`registered`** — consent given once, bounded by a pin. `fpa.lock` records id, version, digest and URL; `fp-resolve --lock` refuses bytes that are not the pinned ones:

```
$ bin/fp-resolve pr-review --lock
fp-resolve: pr-review has moved since it was pinned
  pinned  1.2.0 7f364c1f8cd4…
  fetched 6c0aaea5c2f3…
Re-pin deliberately with 'fp-lock --update pr-review' if that is what you want.
```

Pinning is not safer than floating by itself. It makes the choice **a line somebody reviews** instead of an event nobody sees.

And the registration itself is recorded, in `fpa.registered` — one line per catalog, the shape `sources.list` has had for thirty years:

```
<base> <signer-fingerprint> <pin-mode> <registered-on> <who>
```

That file is the consent. A lock says what is pinned; it never says anybody agreed to it. Once the file exists, this workspace has opted into the model and `fp-verify` refuses a catalog absent from it — and refuses one whose signing key has changed since it was recorded, which catches a substitution even when the new key is in `allowed_signers`.

**`managed`** — no human at all. `index.json` is a deterministic manifest carrying a monotonic serial, signed with `ssh-keygen -Y`. `fp-verify --from <publisher>` **fetches the manifest and the document from the publisher** and checks both against a trust root held locally:

```
$ bin/fp-verify repo-recon --from https://prompts.example.org
manifest verified: index.json signed by foreign-prompts-publisher
authorized: repo-recon v1.1.0 digest 31c1785acb46 contexts [interactive, registered, managed] serial 6
```

Four things have to hold, and each one closes an attack that the others do not:

- **The manifest expires.** A serial floor is a memory, and a client that has never seen a newer manifest has none — a fresh agent, a wiped store, a clean container. All of them would accept an arbitrarily old signed bundle, and every signature on it verifies. `not_after` needs no memory: a replay dies on its own. This is apt's `Valid-Until`, and the reason WebPKI shortened certificate lifetimes instead of trusting revocation.

- **The trust root is local.** `allowed_signers` is never fetched from the host it is used to check — a signer list taken from the same place as the signature proves only that the two agree with each other.
- **The serial is monotonic.** Every signature on last month's manifest is still perfectly valid, so replaying one is a rollback that needs no key. A client refuses a serial below the highest it has accepted from that catalog under that key — keyed by both, so another publisher the client trusts cannot sign its way into raising this catalog's floor.
- **Digests cover bytes.** Reading a document as text first normalizes line endings, and a CRLF copy then hashes identical to its LF original while differing byte for byte.

**A digest proves the bytes are the bytes you expected; only a signature proves who expected them.** That is why the manifest is signed and the documents are not — one signature covers the set, and revocation is dropping an entry rather than reaching every agent.

The private key never enters the repository. What ships is the manifest, its signature, and the public key: enough to verify, not enough to forge. And `fp-verify` exits 2 — not 0 — when it cannot check at all, because an agent that falls back to an unsigned fetch has turned a policy boundary into a suggestion.

