#!/usr/bin/env python3
"""Exercise a real ML-DSA-65 spend on one disposable, offline MAZA research node."""
import argparse
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import time
from decimal import Decimal

# Use the upstream address encoder only for the v0 mining fixture.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "test/functional/test_framework"))
from segwit_addr import encode

GENESIS = "6e5c0cd5e370314129f612184fb999b4a2a41e3e6f1c5e5aa3b9a404570cb099"
CONTEXT = "MAZA/pqregtest/v1/" + GENESIS
COIN = 100_000_000
FEE = 50_000
SPKI = bytes.fromhex("308207b2300b0609608648016503040312038207a100")
u32 = struct.Struct("<I").pack
u64 = struct.Struct("<Q").pack
ZERO = bytes(32)


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def h(data):
    return hashlib.sha256(data).digest()


def h2(data):
    return h(h(data))


def sized(data):
    size = len(data)
    prefix = bytes([size]) if size < 253 else b"\xfd" + struct.pack("<H", size)
    return prefix + data


class FixtureSpend:
    """One input, one output, fixed SIGHASH_ALL. Amounts are integer payus."""
    def __init__(self, previous_id, amount, destination, script_sig=b""):
        self.outpoint = bytes.fromhex(previous_id)[::-1] + u32(0)
        self.input = self.outpoint + sized(script_sig) + u32(0xffffffff)
        self.output = u64(amount) + sized(destination)

    def encode(self, witness=None):
        body = b"\1" + self.input + b"\1" + self.output
        if witness is None:
            return u32(2) + body + u32(0)
        return (u32(2) + b"\0\1" + body + bytes([len(witness)]) +
                b"".join(sized(x) for x in witness) + u32(0))

    def digest(self, prev_script, prev_amount):
        return h2(u32(2) + h2(self.outpoint) + h2(u32(0xffffffff)) + self.outpoint +
                  sized(prev_script) + u64(prev_amount) + u32(0xffffffff) +
                  h2(self.output) + u32(0) + u32(1))


class RpcError(Exception):
    pass


class PrivateNode:
    def __init__(self, binary, directory):
        self.data = directory / "chain"
        self.data.mkdir(mode=0o700)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.args = [binary, "-pqregtest", "-datadir=" + str(self.data),
                     "-rpcport=" + str(self.port), "-assumevalid=" + GENESIS, "-listen=0", "-connect=0",
                     "-dnsseed=0", "-listenonion=0", "-upnp=0", "-par=1", "-printtoconsole=0"]

    def start(self):
        self.process = subprocess.Popen(self.args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        try:
            for _ in range(180):
                check(self.process.poll() is None, "private node exited during startup")
                try:
                    if self.rpc("getblockhash", 0) == GENESIS:
                        check(self.rpc("getblockchaininfo")["chain"] == "pqregtest", "wrong chain")
                        check(self.rpc("getnetworkinfo")["networkactive"] is False, "P2P active")
                        log = (self.data / "pqregtest/debug.log").read_text()
                        check("Validating signatures for all blocks." in log, "assumevalid override was honored")
                        self.rpc("setnetworkactive", True)
                        check(self.rpc("getnetworkinfo")["networkactive"] is False, "P2P reactivation")
                        return
                except (OSError, RpcError):
                    pass
                time.sleep(0.2)
            raise RuntimeError("private node readiness timed out")
        except BaseException:
            self.stop()
            raise

    def stop(self):
        if self.process.poll() is None:
            self.process.terminate()
        try:
            self.process.wait(30)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()

    def rpc(self, method, *params):
        cookie = (self.data / "pqregtest/.cookie").read_bytes().strip()
        auth = "Basic " + base64.b64encode(cookie).decode()
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            conn.request("POST", "/", json.dumps(dict(method=method, params=params, id=1)),
                         {"Authorization": auth, "Content-Type": "application/json"})
            data = json.loads(conn.getresponse().read(), parse_float=Decimal)
        finally:
            conn.close()
        if data["error"]:
            raise RpcError(data["error"]["code"], data["error"]["message"])
        return data["result"]


def changed_block(original, signed, invalid, txid):
    """Remine the fixture with a wrong signature and otherwise correct commitments."""
    check(original[80] == 2 and original.endswith(signed), "expected exactly two transactions")
    cb = original[81:-len(signed)]
    def commitment(tx):
        return h2(h2(ZERO + h2(tx)) + ZERO)
    old = b"\x6a\x24\xaa\x21\xa9\xed" + commitment(signed)
    check(cb.count(old) == 1 and cb[4:6] == b"\0\1" and cb[-38:-4] == b"\1\x20"+ZERO,
          "unexpected coinbase witness layout")
    cb = cb.replace(old, old[:6] + commitment(invalid))
    cbid = h2(cb[:4] + cb[6:-38] + cb[-4:])
    prefix = original[:36] + h2(cbid + txid) + original[68:76]
    check(original[72:76] == u32(0x207fffff), "private PoW target required")
    for nonce in range(10000):
        header = prefix + u32(nonce)
        if nonce != 192 and int.from_bytes(h2(header), "little") <= (0x7fffff << 232):
            return header + b"\2" + cb + invalid
    raise RuntimeError("private PoW fixture exhausted")


def exercise(node, openssl, directory):
    keyfile = directory / "one-use.pem"
    def ssl(*args):
        return subprocess.check_output([openssl, *args], stdin=subprocess.DEVNULL)
    ssl("genpkey", "-algorithm", "ML-DSA-65", "-out", str(keyfile))
    der = ssl("pkey", "-in", str(keyfile), "-pubout", "-outform", "DER")
    check(der.startswith(SPKI) and len(der) == len(SPKI) + 1952, "unexpected ML-DSA-65 public key")
    pk = der[len(SPKI):]
    pq_script = b"\x52\x20" + h(pk)
    def sign(digest, context=CONTEXT):
        msg = directory / "digest.bin"
        msg.write_bytes(digest)
        return ssl("pkeyutl", "-sign", "-rawin", "-inkey", str(keyfile), "-in", str(msg),
                   "-pkeyopt", "context-string:" + context)
    rpc = node.rpc
    simple = b"\x51"
    address = encode("pqmaza", 0, h(simple))
    blocks = rpc("generatetoaddress", 101, address)
    check(len(blocks) == 101, "mining fixture failed")
    coinbase = rpc("getblock", blocks[0], 2)["tx"][0]
    value = int(coinbase["vout"][0]["value"] * COIN)
    check(value > FEE * 2, "fixture output too small")
    funding = FixtureSpend(coinbase["txid"], value - FEE, pq_script)
    funding_id = rpc("sendrawtransaction", funding.encode([simple]).hex())
    rpc("generatetoaddress", 1, address)
    check(rpc("gettxout", funding_id, 0)["scriptPubKey"]["hex"] == pq_script.hex(), "funding script mismatch")
    spend = FixtureSpend(funding_id, value - 2 * FEE, b"\0\x20" + h(simple))
    digest = spend.digest(pq_script, value - FEE)
    signature = sign(digest)
    check(len(signature) == 3309, "unexpected signature length")
    bad_sig = bytes([signature[0] ^ 1]) + signature[1:]
    wrong_key = bytes([pk[0] ^ 1]) + pk[1:]
    cases = {
        "modified signature": [bad_sig, pk],
        "wrong public key": [signature, wrong_key],
        "wrong chain context": [sign(digest, "MAZA/other-test"), pk],
        "wrong input value": [sign(spend.digest(pq_script, value)), pk],
        "short signature": [signature[:-1], pk],
        "short key": [signature, pk[:-1]],
        "missing witness": None,
        "extra item": [signature, pk, b"x"],
    }
    changed = FixtureSpend(funding_id, value - 2 * FEE - 1, b"\0\x20" + h(simple))
    def reject(raw, name):
        try:
            rpc("sendrawtransaction", raw.hex())
        except RpcError as err:
            check(err.args[0] == -26 and "script" in err.args[1].lower(), "unexpected rejection for "+name+": "+str(err))
        else:
            raise RuntimeError("invalid spend accepted: "+name)
    for name, witness in cases.items():
        reject(spend.encode(witness), name)
    reject(changed.encode([signature, pk]), "altered payment")
    # The rule supports native outputs only. A 160-bit script-hash wrapper is excluded.
    second = rpc("getblock", blocks[1], 2)["tx"][0]
    second_value = int(second["vout"][0]["value"] * COIN)
    wrapped_script = b"\xa9\x14" + hashlib.new("ripemd160", h(pq_script)).digest() + b"\x87"
    wrap_funding = FixtureSpend(second["txid"], second_value - FEE, wrapped_script)
    wrap_id = rpc("sendrawtransaction", wrap_funding.encode([simple]).hex())
    rpc("generatetoaddress", 1, address)
    wrapped = FixtureSpend(wrap_id, second_value - 2 * FEE, b"\0\x20" + h(simple), sized(pq_script))
    wrap_sig = sign(wrapped.digest(pq_script, second_value - FEE))
    reject(wrapped.encode([wrap_sig, pk]), "P2SH-wrapped v2")
    signed = spend.encode([signature, pk])
    txid = h2(spend.encode())
    check(rpc("sendrawtransaction", signed.hex()) == txid[::-1].hex(), "mempool txid mismatch")
    tip = rpc("generatetoaddress", 1, address)[0]
    check(txid[::-1].hex() in rpc("getblock", tip)["tx"], "spend missing from mined block")
    original = bytes.fromhex(rpc("getblock", tip, 0))
    rpc("invalidateblock", tip)
    bad_block = changed_block(original, signed, spend.encode([bad_sig, pk]), txid)
    result = rpc("submitblock", bad_block.hex())
    check(isinstance(result, str) and "script" in result.lower(), "invalid block rejection: "+str(result))
    rpc("reconsiderblock", tip)
    check(rpc("getbestblockhash") == tip and rpc("verifychain", 4, 0), "reorg or verification failed")
    return tip, len(cases)+2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daemon", required=True, type=Path)
    parser.add_argument("--openssl", default="openssl", help="OpenSSL 3.5+ executable")
    args = parser.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="maza-pqregtest-") as tmp:
        directory = Path(tmp)
        node = PrivateNode(str(args.daemon.resolve(strict=True)), directory)
        # A misdirected invocation must refuse an existing wallet/config before startup.
        for marker in ("maza.conf", "wallet.dat"):
            path = node.data / marker
            path.write_bytes(b"fixture")
            refusal = subprocess.run(node.args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=6)
            check(refusal.returncode != 0 and b"separate data directory" in refusal.stdout, "shared directory accepted")
            check(path.read_bytes() == b"fixture", "shared marker changed")
            path.unlink()
        node.start()
        try:
            tip, rejected = exercise(node, args.openssl, directory)
        finally:
            node.stop()
        node.start()
        try:
            check(node.rpc("getbestblockhash") == tip, "restart tip mismatch")
        finally:
            node.stop()
    print(f"PASS: funded, signed, mined; {rejected} invalid spends and one invalid block rejected; reorg and restart verified.")


if __name__ == "__main__":
    main()
