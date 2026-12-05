# MAZA post-quantum research fork

This community fork of [MAZA Core 0.16.4](https://github.com/MazaCoin/maza/releases/tag/0.16.4) adds a private research chain called `pqregtest`. On that chain, a node verifies an ML-DSA-65 signature before it accepts a spend of the new output type. The signing demo uses OpenSSL; the node independently verifies signatures with the vendored portable mldsa-native implementation.

**Use disposable test coins only.** Public MAZA still uses its existing consensus rules. The experimental output type offers no PQ protection on public MAZA or on older nodes. Existing MAZA balances, addresses and tokenized assets have not migrated. This repository is an independent experiment, not an official wallet release.

[Build and run the private spending demo](doc/pqregtest.md) · [Protocol and migration limits](doc/pqregtest.md#before-a-public-network-could-adopt-this)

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
