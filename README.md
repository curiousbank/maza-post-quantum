# MAZAQR research test network

**Live explorer** · [maza.cash](https://maza.cash/) · [ZAQ blocks](https://maza.cash/#zaq-blocks) · [ZAP blocks](https://maza.cash/#zap-blocks)

This branch preserves the earlier test network. The explorer shows the current CPU networks.

This branch runs an independent MAZA-derived ledger using disposable test coins. Start it with `-mazaqr` and a dedicated data directory. Its genesis is `1bd6ecee3e82ac0bad0ef2e8919dd0dafd6447e2441403f0e2acbc2f712e2af6`. Wallet addresses begin with `mazaqr1`. The default loopback RPC port is 29443, and the optional Tor v3 P2P port is 29444. Supply has no peg or redemption against MAZA. Blocks are generated on demand and the test proof of work offers no economic finality.

This Pinball Protocols experiment by Whalebone and **#HAPPYTIMEDEPT** adds a dedicated, offline-by-default research chain to [MAZA Core 0.16.4](https://github.com/MazaCoin/maza/tree/03e8f72746757b603d9855d3130cbffcd5100430). A terminal wallet creates encrypted keys, receives test coins, and signs payments. The research node validates those payments using ML-DSA. Public MAZA and existing balances continue to use their original rules.

## Join the test network

With a local Tor SOCKS listener, run the built daemon with `-mazaqr -pqtor -pqpeer=xd5yl62qoywwyfzsdf2xmuxafbozv4kgev7gzg24wspmusuqzslf3aqd.onion` and a dedicated data directory. Verify the genesis above with `getblockhash 0`. [Setup and wallet commands](doc/pqregtest.md).

## Choose a signature profile

Choose when creating a key. Its address commits to the required profile. Each new payment can go to an address at any of the three levels. Choosing a new level creates a new key and address. The passphrase encrypting the key file is a separate setting.

| Wallet choice | NIST target category | Public key | Signature | Bytes carried per input¹ |
| --- | ---: | ---: | ---: | ---: |
| ML-DSA-44 · compact | 2 | 1,312 | 2,420 | 3,732 |
| **ML-DSA-65 · balanced (default)** | **3** | **1,952** | **3,309** | **5,261** |
| ML-DSA-87 · highest ML-DSA category | 5 | 2,592 | 4,627 | 7,219 |

¹ Raw witness key plus signature, before encoding overhead. A transaction with several inputs pays this cost for each. ML-DSA-87 costs about 37% more bytes per input than 65. The category describes the signature primitive. Key commitments and transaction digests in this experiment are 256-bit hashes. [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) · [Encoding sizes](https://www.rfc-editor.org/rfc/rfc9881.html#appendix-B)

## Run it locally

[Build the headless node, create a key and send an offline payment](doc/pqregtest.md). The C++ node uses the vendored mldsa-native verifier. The Python wallet signs with OpenSSL 3.5 or later. Each public test vector includes the address, digest, signature and transaction identifiers. [Public vectors](contrib/pqregtest/vectors.json)

The earlier combined lab with Tor v3, messages and inscriptions remains available as [pq-lab-v0.2.0](https://github.com/curiousbank/maza-post-quantum/releases/tag/pq-lab-v0.2.0). Development of those features and the Rust port belongs in the separate development fork. This reference targets reproducible comparison with 0.16.4.

## Upstream project notes

We are reorganizing this code so that it:
1) is directly forked from it's bitcoin source
2) produces proper gitian-builds
3) moves all significant deviations from bitcoin out of the main code so differences betwee MAZA and BTC are clear
4) provides a proper testnet environment


Maza Core integration/staging tree
=====================================

What is MAZA?
----------------------

MAZA Core is the full node software that makes up the backbone of the MAZA network.

License
-------

MAZA Core is released under the terms of the MIT license. See [COPYING](COPYING) for more
information or see https://opensource.org/licenses/MIT.

Development Process
-------------------

The `master` branch is regularly built and tested, but is not guaranteed to be
completely stable. [Tags](https://github.com/mazacoin/maza/tags) are created
regularly to indicate new official, stable release versions of MAZA Core.

The contribution workflow is described in [CONTRIBUTING.md](CONTRIBUTING.md).

The developer [mailing list](https://groups.google.com/forum/#!forum/maza-dev)
should be used to discuss complicated or controversial changes before working
on a patch set.

Developer IRC can be found on Freenode at #maza-dev.

Testing
-------

Testing and code review is the bottleneck for development; we get more pull
requests than we can review and test on short notice. Please be patient and help out by testing
other people's pull requests, and remember this is a security-critical project where any mistake might cost people
lots of money.

### Automated Testing

Developers are strongly encouraged to write [unit tests](src/test/README.md) for new code, and to
submit new unit tests for old code. Unit tests can be compiled and run
(assuming they weren't disabled in configure) with: `make check`. Further details on running
and extending unit tests can be found in [/src/test/README.md](/src/test/README.md).

There are also [regression and integration tests](/test), written
in Python, that are run automatically on the build server.
These tests can be run (if the [test dependencies](/test) are installed) with: `test/functional/test_runner.py`

The Travis CI system makes sure that every pull request is built for Windows, Linux, and OS X, and that unit/sanity tests are run automatically.

### Manual Quality Assurance (QA) Testing

Changes should be tested by somebody other than the developer who wrote the
code. This is especially important for large or high-risk changes. It is useful
to add a test plan to the pull request description if testing the changes is
not straightforward.

Translations
------------

Any translation corrections or expansions are welcomed as GitHub pull requests.
