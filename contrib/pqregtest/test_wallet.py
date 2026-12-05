#!/usr/bin/env python3
"""Exercise the public wallet commands against disposable native research nodes."""
import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile

from demo import PrivateNode, check
from protocol import (COIN, GENESIS, SingleInputSpend, address, destination, h, h2,
                      receiving_program, signature_context, spki_prefix)
from rpc import RpcError, private_bytes, research_cookie


def check_vectors(exe, lab):
    fixtures = json.loads(Path(__file__).with_name("vectors.json").read_text())
    check(fixtures["genesis"] == GENESIS, "vector genesis")
    check([v["level"] for v in fixtures["vectors"]] == [44, 65, 87], "vector profiles")
    for case in fixtures["vectors"]:
        level = case["level"]
        pub = bytes.fromhex(case["public_key_hex"])
        sig = bytes.fromhex(case["signature_hex"])
        addr = address(receiving_program(level, pub))
        check(addr == case["address"] and signature_context(level) == case["context"], "vector identity")
        tx = SingleInputSpend(case["prev_txid"], case["input_payus"]-case["fee_payus"],
                              destination(case["destination"]), vout=case["vout"])
        digest = tx.digest(destination(addr), case["input_payus"])
        check(digest.hex() == case["digest_hex"] and h2(tx.encode())[::-1].hex() == case["txid"] and
              h2(tx.encode([sig, pub]))[::-1].hex() == case["wtxid"], "vector serialization mismatch")
        (lab/"public.der").write_bytes(spki_prefix(level) + pub)
        (lab/"sig").write_bytes(sig)
        (lab/"digest").write_bytes(digest)
        subprocess.run([exe, "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER",
                        "-inkey", str(lab/"public.der"), "-sigfile", str(lab/"sig"), "-in", str(lab/"digest"),
                        "-pkeyopt", "context-string:"+case["context"]], check=True, stdout=subprocess.DEVNULL)


def check_private_files(lab):
    data = lab / "file-check"
    data.mkdir()
    chain = data / "pqregtest"
    chain.mkdir()
    cookie = chain / ".cookie"
    cookie.write_bytes(b"__cookie__:" + b"0"*64)
    check(research_cookie(data) == cookie.read_bytes(), "valid cookie")
    outside = data / "fixture-file"
    cookie.rename(outside)
    cookie.symlink_to(outside)
    for reader in (lambda: research_cookie(data), lambda: private_bytes(cookie, 16384)):
        try:
            reader()
        except OSError:
            pass
        else:
            raise RuntimeError("symlink accepted")
    cookie.unlink()
    for content, mode in ((b"invalid", 0o600), (b"x"*76, 0o600), (outside.read_bytes(), 0o644)):
        cookie.write_bytes(content)
        cookie.chmod(mode)
        try:
            research_cookie(data)
        except ValueError:
            pass
        else:
            raise RuntimeError("unsafe or malformed cookie accepted")


def exercise(args, lab, origin):
    password = secrets.token_hex(24).encode() + b"\n"

    def wallet(*argv, fail=False, secret=password):
        command = [sys.executable, "-B", str(Path(__file__).with_name("wallet.py")), "--openssl", args.openssl,
                   "--passphrase-stdin", *map(str, argv)]
        result = subprocess.run(command, input=secret, capture_output=True, timeout=40)
        if fail:
            check(result.returncode != 0 and not result.stdout, "expected wallet refusal")
        elif result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace"))
        return result.stdout.decode().strip()

    keys, addresses = {}, {}
    for level in (44, 65, 87):
        key = lab / f"key-{level}.pem"
        options = [] if level == 65 else ["--level", level]
        addr = wallet("new", "--key", key, *options)
        check(key.stat().st_mode & 0o777 == 0o600, "private key permissions")
        original = key.read_bytes()
        wallet("new", "--key", key, "--level", 87, fail=True)
        check(key.read_bytes() == original, "existing key replaced")
        # Recover using a backup alone, in a separate directory.
        restored = lab / "restored" / key.name
        shutil.copy2(key, restored)
        key.unlink()
        check(wallet("receive", "--key", restored) == addr, "restored address differs")
        wallet("receive", "--key", restored, secret=b"wrong passphrase\n", fail=True)
        check(origin.rpc("validateaddress", addr)["scriptPubKey"] == destination(addr).hex(), "native address mismatch")
        keys[level], addresses[level] = restored, addr

    # Old checksums and unrecognized profiles must not produce payable addresses.
    from segwit_addr import encode
    program = destination(addresses[87])[2:]
    for invalid in (encode("pqmaza", 2, program), address(bytes([65])+h(b"x")), address(bytes([99])+h(b"x"))):
        check(not origin.rpc("validateaddress", invalid)["isvalid"], "invalid receiving address accepted")
    for payer, recipient in ((44, 65), (65, 87), (87, 44)):
        block = origin.rpc("generatetoaddress", 101, addresses[payer])[0]
        funding = origin.rpc("getblock", block, 2)["tx"][0]
        args_spend = ["spend", "--datadir", origin.data, "--rpcport", origin.port, "--txid", funding["txid"],
                      "--vout", 0, "--to", addresses[recipient], "--fee-payus", 50000]
        wallet(*args_spend, "--key", keys[recipient], fail=True)
        signed = wallet(*args_spend, "--key", keys[payer])
        parsed = origin.rpc("decoderawtransaction", signed)
        check(parsed["vout"][0]["scriptPubKey"]["hex"] == destination(addresses[recipient]).hex(), "wrong destination")
        fee = (funding["vout"][0]["value"] - parsed["vout"][0]["value"]) * COIN
        check(fee == 50000, "fee mismatch")
        # The signature must bind the chosen receiving address.
        changed = SingleInputSpend(funding["txid"], int(parsed["vout"][0]["value"] * COIN),
                                   destination(addresses[payer]))
        witness = [bytes.fromhex(item) for item in parsed["vin"][0]["txinwitness"]]
        try:
            origin.rpc("sendrawtransaction", changed.encode(witness).hex())
        except RpcError as error:
            check(error.args[0] == -26 and "script" in error.args[1].lower(), "unexpected payment refusal")
        else:
            raise RuntimeError("Altered destination accepted")
        check(parsed["txid"] not in origin.rpc("getrawmempool"), "sign-only submitted a transaction")
        txid = wallet(*args_spend, "--key", keys[payer], "--submit")
        check(txid == parsed["txid"], "signed and submitted outputs differ")
        tip = origin.rpc("generatetoaddress", 1, addresses[payer])[0]
        check(txid in origin.rpc("getblock", tip)["tx"], "wallet payment missing from block")
        received = origin.rpc("gettxout", txid, 0)
        check(received["scriptPubKey"]["hex"] == destination(addresses[recipient]).hex(), "wrong confirmed script")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--daemon", required=True, type=Path)
    p.add_argument("--openssl", default="openssl")
    args = p.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="maza-profile-test-") as tmp:
        lab = Path(tmp)
        check_vectors(args.openssl, lab)
        check_private_files(lab)
        (lab/"restored").mkdir()
        origin = PrivateNode(str(args.daemon.resolve(strict=True)), lab)
        origin.start()
        try:
            exercise(args, lab, origin)
        finally:
            origin.stop()
    print("PASS: three offline wallet profiles, backup, recovery, signing and mined payments.")


if __name__ == "__main__":
    main()
