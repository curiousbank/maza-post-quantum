# Running the Pinball Protocols MAZA experiment

Use a dedicated data directory. The native chain ID is `mazaqr` and the genesis hash is `1bd6ecee3e82ac0bad0ef2e8919dd0dafd6447e2441403f0e2acbc2f712e2af6`. The default mode has no peers. Start the node with `-pqtor` to opt into Tor v3 peering. The examples use loopback cookie RPC and disposable test coins.

## Build and run

Build prerequisites include a C/C++ compiler, autoconf, automake, libtool, pkg-config, libevent, OpenSSL development headers and the Boost system, filesystem, thread, chrono and program-options libraries. Use Python 3.9+ and OpenSSL 3.5+ with ML-DSA support for the terminal wallet. The node links the included [mldsa-native v2.1.0 verifier](https://github.com/pq-code-package/mldsa-native/tree/c9999d77599a9f0f0281ad745ad59a83f177b22c).

```sh
./autogen.sh
mkdir build-pq
(cd build-pq && ../configure --disable-wallet --without-gui --disable-bench --disable-tests --without-miniupnpc --without-zmq --disable-shared)
make -j2 -C build-pq/src mazad maza-cli
python3 contrib/pqregtest/demo.py --daemon build-pq/src/mazad
python3 contrib/pqregtest/test_network.py --daemon build-pq/src/mazad --cli build-pq/src/maza-cli
python3 contrib/pqregtest/test_wallet.py --daemon build-pq/src/mazad
```

The two tests create and clean up their own temporary data. Pass `--openssl /path/to/openssl` if you keep OpenSSL 3.5 alongside an older system version. The embedded upstream wallet stays disabled. The separate terminal wallet holds the signing keys.

### Create, receive and recover

Run from the repository root. Keep the value of `LAB` to reopen this lab later. Choose the **RPC port of your own daemon**. It must be exclusive to that node. The cookie authenticates requests to the loopback service at that port.

```sh
LAB=$(mktemp -d)
mkdir -m 700 "$LAB/node" "$LAB/keys"
build-pq/src/mazad -mazaqr -datadir="$LAB/node" -daemon
rpc() { build-pq/src/maza-cli -mazaqr -datadir="$LAB/node" -rpcwait "$@"; }
wallet() { python3 contrib/pqregtest/wallet.py "$@"; }
A=$(wallet new --key "$LAB/keys/a.pem" --level 65)
B=$(wallet new --key "$LAB/keys/b.pem" --level 87)
```

Run `wallet new --key my-key.pem` at a terminal to see the profile chooser. Type 44, 65 or 87, or press Enter for 65. Use a strong passphrase. Each key file is encrypted with PBES2, AES-256-CBC and PBKDF2-HMAC-SHA256 with 600,000 iterations. Back up the encrypted file and protect its passphrase separately. Restore a copy with mode 0600, run `wallet receive --key /path/to/restored.pem`, and compare the resulting address with the one originally recorded. One file recovers one key. Losing either the file or its passphrase can make its coins unspendable.

Mine a test balance and get a mature output’s transaction ID.

```sh
FIRST=$(rpc generatetoaddress 101 "$A" | python3 -c 'import json,sys; print(json.load(sys.stdin)[0])')
UTXO=$(rpc getblock "$FIRST" 2 | python3 -c 'import json,sys; print(json.load(sys.stdin)["tx"][0]["txid"])')
```

### Send a payment

The wallet spends one selected output and sends its full value minus the specified fee to one address. The fee is in payus (100,000,000 per MAZA). Omit `--submit` to print the signed transaction for inspection. To submit it to the verified local research chain, mine a block and inspect the resulting output, run

```sh
TX=$(wallet spend --key "$LAB/keys/a.pem" --datadir "$LAB/node" \
  --txid "$UTXO" --vout 0 --to "$B" --fee-payus 50000 --submit)
rpc generatetoaddress 1 "$A"
rpc gettxout "$TX" 0
rpc stop
```

## Tor v3 peering


Use the offline default for solo work. For a shared lab, have the host configure its own Tor service with a dedicated private directory and these entries. Adapt the directory for the Tor service account.

```text
HiddenServiceDir /var/lib/tor/mazaqr-test/
HiddenServiceVersion 3
HiddenServicePort 29444 127.0.0.1:29444
```

Start the host research node with `-mazaqr -pqtor -datadir=/path/to/host-lab`. Share only the `hostname` from the onion service directory. On a second machine, start the same release with the peer’s bare 56-character v3 name and suffix.

```sh
build-pq/src/mazad -mazaqr -pqtor -datadir=/path/to/peer-lab \
  -pqsocksport=9050 -pqpeer=xd5yl62qoywwyfzsdf2xmuxafbozv4kgev7gzg24wspmusuqzslf3aqd.onion
build-pq/src/maza-cli -mazaqr -datadir=/path/to/peer-lab getpeerinfo
```

Each node uses its own data directory. The client requires a local Tor SOCKS5 listener. Repeat `-pqpeer` for each permitted **outgoing** peer. The node validates the v3 checksum and passes the onion name directly to SOCKS. DNS seeding, clearnet fallback, automatic onion creation and public socket binding are disabled. Local TCP clients can reach the loopback P2P port. Anyone who learns the onion name can approach the host unless it enables Tor v3 client authorization. An onion service should forward the **P2P** port only. Keep wallet RPC on its own loopback port (default 29443). Tor service identities use Ed25519. Tor conceals the network location under its threat model; signed transactions still expose addresses, amounts and record bytes. [Tor onion service setup](https://community.torproject.org/onion-services/setup/) · [v3 address encoding](https://spec.torproject.org/rend-spec/encoding-onion-addresses.html)


Every non-genesis coinbase must start with the minimally encoded block height followed by a push of the ASCII chain ID. Mining clients can copy the exact prefix from `getblocktemplate.researchcoinbaseprefix` before appending their extra nonce. This separates the origin of spendable outputs on these two test chains. The ML-DSA wallet also binds signatures to the chain genesis. Other chains do not automatically inherit either rule.

## Consensus and portability

All three profiles use a native witness version 2 output. ML-DSA-65 retains its original 32-byte program `SHA256(raw_public_key)`. The programs for 44 and 87 contain a **decimal** byte 44 or 87 followed by that 32-byte commitment. A tagged 65, every other tag or length, and P2SH-wrapped v2 spends fail validation. Receiving addresses use HRP `mazaqr`, witness version 2 and Bech32m. Witness v0 keeps Bech32. These address changes apply only to the research chain. [BIP 350](https://bips.dev/350/)

The witness contains exactly the raw FIPS 204 signature and raw public key, in that order. The signed message is the 32 raw bytes of the witness-v0/BIP143 signature digest with fixed `SIGHASH_ALL`, the native output script as scriptCode and the actual input amount. Profile 65 uses the chain-specific ASCII context `MAZA/mazaqr/v1/<genesis>`. For 44 and 87 the context is `MAZA/mazaqr/v2/<decimal-profile>/<genesis>`. No trailing NUL or sighash byte is included. The provisional validation charges are 64 sigop-cost units for 44 and 65 and 128 for 87. These budgets need independent measurement on representative hardware. [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) · [BIP 143](https://bips.dev/143/)

The [public fixtures](../contrib/pqregtest/vectors.json) use synthetic outpoints. Each includes a signed single-output payment for one profile. Implementations can compare the address, signature context, digest, transaction ID and witness transaction ID. Signatures may differ on re-signing. Verification of the supplied bytes should be deterministic.

## Before a public network could adopt this

Public MAZA still uses its existing signature rules. The experimental chain has easy mining and no economic security. A public deployment needs a coordinated consensus upgrade, independently reviewed signing and recovery software, measured validation budgets, wallet and exchange interoperability, and a migration plan for existing outputs. Installing this fork cannot protect an existing mainnet balance. The tested surface is the headless node and terminal wallet. The prototype has received source review and functional tests, not a comprehensive security audit.
