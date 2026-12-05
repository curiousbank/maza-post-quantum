# MAZA ML-DSA-65 research chain

The new spend rule is selected only by `-pqregtest`. The four-byte P2P identifier, genesis, RPC port (28443), chain directory and human-readable prefix distinguish it from public MAZA and ordinary regtest. The experiment disables peer networking and discovery, rejects external RPC configuration and disables skipping historical signature checks. Selection is explicit on the command line. The experiment disables the embedded wallet, refuses an existing node configuration and leaves the ordinary node’s data directory alone. Use the demo to start the correct binary with its own temporary data directory and cookie. It never looks up a production wallet or RPC endpoint.

## Build and run

Use a clean clone of the experimental branch. The verifier and upstream license are included in the repository. The demo requires Python 3 and **OpenSSL 3.5 or newer** with ML-DSA-65 support. On a machine with older system OpenSSL, pass an independently installed OpenSSL executable using `--openssl /path/to/openssl`. The node's new verification code does not require an OpenSSL 3.5 runtime.

On Linux, install the upstream headless build prerequisites (a C/C++ compiler, autoconf, automake, libtool, pkg-config, OpenSSL and libevent development packages, and Boost system, filesystem, thread, chrono and program-options development libraries). From the repository root:

```sh
./autogen.sh
mkdir build-pq
cd build-pq
../configure --disable-wallet --without-gui --disable-bench --disable-tests --without-miniupnpc --without-zmq --disable-shared
make -j2 -C src mazad maza-cli
cd ..
python3 contrib/pqregtest/demo.py --daemon build-pq/src/mazad
```

The standalone demo mines disposable coins, constructs a funding output, signs a payment using a fresh ML-DSA-65 key and checks mempool and block acceptance. It exercises incorrect payment amounts, signatures, keys, witness shapes and signature contexts. It also tests block rejection, a chain reorganization and restart. Keys and chain data are held in a private temporary directory and cleaned up on exit. No desktop or embedded wallet is required. This release uses raw experimental output scripts; no receiving address or seed-backup format is offered to users.

## What validators check

| Field | Value on pqregtest |
| --- | --- |
| Output | Native witness version 2, exactly `OP_2 PUSH32 SHA256(public_key)` |
| Spending witness | Exactly two elements, raw FIPS 204 signature (3,309 bytes) then raw ML-DSA-65 public key (1,952 bytes) |
| Signed message | The 32 raw bytes of the existing witness-v0/BIP143 signature hash with fixed SIGHASH_ALL, the output script above as scriptCode and the actual spent amount. No sighash byte is appended to the signature. |
| Domain separation | Pure FIPS 204 ML-DSA-65 with the ASCII context `MAZA/pqregtest/v1/6e5c0cd5e370314129f612184fb999b4a2a41e3e6f1c5e5aa3b9a404570cb099`, without a trailing NUL. The final component is this chain's genesis hash. |
| Validation budget | The node charges 64 existing block sigop-cost units per version-2 input. Normal transaction weight and block limits also apply. This provisional budget needs hardware benchmarks before a public proposal. |
| Implementation | [mldsa-native v2.1.0](https://github.com/pq-code-package/mldsa-native/tree/c9999d77599a9f0f0281ad745ad59a83f177b22c). The node compiles a portable verification-only configuration. The test signer is a separate implementation. |

Only native v2 outputs are supported. The validator rejects P2SH-wrapped v2 programs to avoid introducing a 160-bit outer commitment. It checks the native commitment and exact lengths before invoking the verifier. Mempool and block validation use the same signature check. Mainnet, public testnet and ordinary regtest retain their existing spend rules. The external consensus library offers a separate explicit PQ research flag alongside the witness and P2SH flags; the legacy public-network flag set stays unchanged. The generic upstream address encoder predates Bech32m. Do not interpret an address it prints for an unknown witness version as evidence of protection or interoperability.

## Before a public network could adopt this

Maintainers and network participants would need a reviewed deployment mechanism with activation and rollback criteria. An older node does not enforce the new witness rule. Wallets and exchanges would need interoperable addresses, key storage and tested backup/restore and fee handling for the larger witnesses. Consensus reviews should cover mixed-version nodes, reorgs, anti-replay domains, signature cost limits, cross-platform test vectors and relay policy. Moving existing funds or tokenized ownership would be a separate owner-authorized migration after activation. A signed Pinball approval or an encrypted network connection cannot change what an existing MAZA output accepts.

References: [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), [BIP 143](https://github.com/bitcoin/bips/blob/master/bip-0143.mediawiki), [BIP 350](https://github.com/bitcoin/bips/blob/master/bip-0350.mediawiki).
