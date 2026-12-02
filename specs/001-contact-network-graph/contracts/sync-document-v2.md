# Contract: Cloud Sync Document, Format Version 2

This is the external contract between the application and the cloud store. Any store implementing
`RemoteStore` (`read()`, `write()`) stores and returns this document unchanged. It is opaque to the
store: the store never sees plaintext.

Revision 2 changes: connection endpoints renamed to `first_contact_sync_id` and
`second_contact_sync_id`; `relation_key` is recomputed by readers, not trusted from the file; a receiver
verifies each connection's `sync_id`; the write guard is stated explicitly (research R3, R5).

## Envelope (what is stored in the cloud file)

```json
{
  "format": "contact-manager-sync",
  "version": 2,
  "kdf": {
    "name": "scrypt",
    "n": 131072,
    "r": 8,
    "p": 1,
    "salt": "<base64, 16 bytes>"
  },
  "wraps": [
    {
      "method": "passphrase",
      "nonce": "<base64, 12 bytes>",
      "ciphertext": "<base64, AES-256-GCM of the 32-byte data key>"
    },
    {
      "method": "recovery-key",
      "nonce": "<base64, 12 bytes>",
      "ciphertext": "<base64, AES-256-GCM of the 32-byte data key>"
    }
  ],
  "payload": {
    "nonce": "<base64, 12 bytes>",
    "ciphertext": "<base64, AES-256-GCM of the plaintext document below>"
  }
}
```

**Associated data**: every AES-GCM call binds `format` and `version`. The `payload` call also binds the
serialized `wraps` list.

**Rules**:
- `version` MUST be `2`. Any other value raises `UnsupportedSyncVersion`, and the file is not overwritten.
- `kdf` parameters are stored so they can change in a later version without ambiguity.
- A fresh nonce MUST be used for every encryption. Nonce reuse under one key is forbidden.
- `wraps` MUST contain exactly one `passphrase` entry and one `recovery-key` entry.

## Plaintext document (decrypted payload)

```json
{
  "format": "contact-manager-sync",
  "version": 2,
  "contacts": [
    {
      "sync_id": "<hex>",
      "updated_at": "<UTC ISO-8601>",
      "photo": "<base64 or null>",
      "full_name": "...", "first_name": "...", "last_name": "...",
      "title": "...", "company": "...", "role": "...", "category": "...",
      "location": "...", "country": "...", "linkedin": "...", "github": "...", "notes": "...",
      "phone": ["..."], "email": ["..."], "website": ["..."]
    }
  ],
  "connections": [
    {
      "sync_id": "<hex, SHA-256 identity>",
      "first_contact_sync_id": "<hex, byte-order lower>",
      "second_contact_sync_id": "<hex, byte-order higher>",
      "relation": "colleague",
      "note": "",
      "updated_at": "<UTC ISO-8601>"
    }
  ],
  "tombstones": {
    "<sync_id>": "<UTC ISO-8601 of deletion>"
  }
}
```

**Rules**:
- `first_contact_sync_id` MUST sort before `second_contact_sync_id` in byte order.
- Readers compute `relation_key = " ".join(relation.split()).casefold()` and
  `sync_id = sha256(first + "|" + second + "|" + relation_key)`. A connection whose stored `sync_id`
  differs is rejected as corrupt and is not applied (it is not silently repaired).
- Each connection MUST reference two contacts present in `contacts`, or tombstoned. Readers drop
  connections whose endpoints are missing or tombstoned before writing (research R4).
- A version 1 plaintext document (contacts only) is accepted for migration only (research R8).

## Write guard (research R5)

A writer MUST NOT replace the remote file when any of the following holds. The write is skipped and the
error is raised:

| Condition | Error |
|-----------|-------|
| The secret does not unwrap the data key | `WrongSecret` |
| A ciphertext fails authentication | `CloudIntegrityError` |
| The envelope or document version is unknown | `UnsupportedSyncVersion` |
| The file's revision changed and three retries did not converge | `SyncError` |

## Error contract (summary)

| Condition | Behavior |
|-----------|----------|
| Wrong passphrase | `WrongSecret`. The message "The passphrase does not match" is shown. The file is unchanged. |
| Integrity failure (tampering or corruption) | `CloudIntegrityError`. The file is unchanged. |
| Unknown envelope or document version | `UnsupportedSyncVersion`. The file is unchanged. |
| Revision changed during write | Re-read, re-merge, retry up to 3 times, then `SyncError`. |
| Store unreachable | `SyncError`, shown in the status indicator (spec FR-020). Automatic retry. |
