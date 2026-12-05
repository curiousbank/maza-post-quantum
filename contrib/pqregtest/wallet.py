#!/usr/bin/env python3
"""MAZA research wallet. Choose a signature profile, receive test coins and sign a payment."""
import argparse
import getpass
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from protocol import (COIN, KEY_BYTES, SIGNATURE_BYTES, SingleInputSpend, address, destination,
                      receiving_program, signature_context, spki_prefix)
from rpc import LocalRPC, RpcError, private_bytes


def openssl(executable, args, password, data=None):
    # An inherited pipe keeps the passphrase out of arguments, files and the environment.
    read_end, write_end = os.pipe()
    try:
        with os.fdopen(write_end, "wb") as stream:
            stream.write(password + b"\n")
        command = [executable, *[f"fd:{read_end}" if x == "{passfd}" else x for x in args]]
        result = subprocess.run(command, input=data or b"", capture_output=True, pass_fds=(read_end,), timeout=30)
        if result.returncode:
            raise ValueError("OpenSSL operation failed. Check the key, passphrase and OpenSSL 3.5+ provider.")
        return result.stdout
    finally:
        os.close(read_end)


def new_key(exe, path, level, password):
    if path.exists():
        raise ValueError("Key file already exists")
    # Convert in memory; only the encrypted PKCS#8 bytes reach disk.
    plain = subprocess.run([exe, "genpkey", "-algorithm", f"ML-DSA-{level}"], stdin=subprocess.DEVNULL,
                           capture_output=True, check=True, timeout=30).stdout
    encrypted = openssl(exe, ["pkcs8", "-topk8", "-v2", "aes-256-cbc", "-v2prf", "hmacWithSHA256",
                              "-iter", "600000", "-passout", "{passfd}"], password, plain)
    # Publish a complete file atomically without replacing another key.
    with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
        tmp.write(encrypted)
        tmp.flush()
        os.fsync(tmp.fileno())
        os.link(tmp.name, path)
        parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)


def public_identity(exe, encrypted, password):
    if not encrypted.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----\n"):
        raise ValueError("Expected an encrypted PKCS#8 research key")
    der = openssl(exe, ["pkey", "-passin", "{passfd}", "-pubout", "-outform", "DER"], password, encrypted)
    for level, size in KEY_BYTES.items():
        prefix = spki_prefix(level)
        if len(der) == len(prefix)+size and der.startswith(prefix):
            pub = der[len(prefix):]
            return level, pub, address(receiving_program(level, pub))
    raise ValueError("Unsupported public key encoding")


def passphrase(args):
    if args.passphrase_stdin:
        password = sys.stdin.buffer.readline(1025).removesuffix(b"\n")
    else:
        if not sys.stdin.isatty():
            raise ValueError("Use a terminal, or supply the passphrase through a private stdin pipe")
        password = getpass.getpass("Key passphrase: ").encode()
        if args.cmd == "new" and password != getpass.getpass("Repeat passphrase: ").encode():
            raise ValueError("Passphrases differ")
    if not 1 <= len(password) <= 512 or any(c in password for c in (b"\x00", b"\n", b"\r")):
        raise ValueError("Use a nonempty passphrase of at most 512 bytes on one line")
    if args.cmd == "new" and len(password) < 12:
        raise ValueError("Use a passphrase of at least 12 bytes for this new key")
    return password


def txid(value):
    if not re.fullmatch("[0-9a-fA-F]{64}", value):
        raise argparse.ArgumentTypeError("expected a 64-digit hexadecimal transaction or block ID")
    return value.lower()


def spend_output(args, node, encrypted, password, level, pub, sender):
    if args.vout < 0 or args.fee_payus <= 0:
        raise ValueError("Provide a nonnegative output index and a positive fee in payus")
    output = node.rpc("gettxout", args.txid, args.vout)
    if not output or output["scriptPubKey"]["hex"] != destination(sender).hex():
        raise ValueError("Selected unspent output must belong to this research key")
    if output.get("coinbase") and output["confirmations"] < 100:
        raise ValueError("Coinbase output is still maturing")
    value = int(output["value"] * COIN)
    if args.fee_payus >= value:
        raise ValueError("Fee must be smaller than the selected output")
    spend = SingleInputSpend(args.txid, value - args.fee_payus, destination(args.to), vout=args.vout)
    digest = spend.digest(destination(sender), value)
    # OpenSSL's one-shot ML-DSA signer needs a seekable digest input.
    with tempfile.NamedTemporaryFile() as message:
        message.write(digest)
        message.flush()
        signature = openssl(args.openssl, ["pkeyutl", "-sign", "-rawin", "-in", message.name,
                                          "-inkey", "/dev/stdin", "-passin", "{passfd}",
                                          "-pkeyopt", "context-string:" + signature_context(level)], password, encrypted)
    if len(signature) != SIGNATURE_BYTES[level]:
        raise ValueError("Unexpected signature size")
    raw = spend.encode([signature, pub]).hex()
    return node.rpc("sendrawtransaction", raw) if args.submit else raw


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--openssl", default="openssl")
    p.add_argument("--passphrase-stdin", action="store_true", help="read from a private pipe instead of prompting")
    sub = p.add_subparsers(dest="cmd", required=True)
    new = sub.add_parser("new", help="create an encrypted key and print its receiving address")
    new.add_argument("--level", type=int, choices=KEY_BYTES, help="signature profile; default 65")
    receive = sub.add_parser("receive", help="derive the receiving address from an existing or restored key")
    pay = sub.add_parser("spend", help="send one entire output minus an explicit fee; prints signed hex unless --submit")
    for cmd in (new, receive, pay):
        cmd.add_argument("--key", required=True, type=Path)
    pay.add_argument("--datadir", required=True, type=Path, help="parent of the local pqregtest directory")
    pay.add_argument("--rpcport", type=int, default=28443)
    pay.add_argument("--txid", required=True, type=txid)
    pay.add_argument("--vout", type=int, required=True)
    pay.add_argument("--to", required=True)
    pay.add_argument("--fee-payus", required=True, type=int)
    pay.add_argument("--submit", action="store_true", help="broadcast to the verified local research chain")
    args = p.parse_args()
    if args.cmd == "spend":
        node = LocalRPC(args.datadir, args.rpcport)
        node.verify_chain()
    if args.cmd == "new" and args.level is None:
        if sys.stdin.isatty() and not args.passphrase_stdin:
            print("Signing profile: 44 compact | 65 balanced | 87 highest ML-DSA category", file=sys.stderr)
            print("Profile [65]: ", file=sys.stderr, end="", flush=True)
            args.level = int(sys.stdin.readline().strip() or "65")
        else:
            args.level = 65
    password = passphrase(args)
    if args.cmd == "new":
        if args.level not in KEY_BYTES:
            raise ValueError("Choose profile 44, 65 or 87")
        new_key(args.openssl, args.key, args.level, password)
    encrypted = private_bytes(args.key, 16384)
    level, pub, addr = public_identity(args.openssl, encrypted, password)
    if args.cmd == "spend":
        print(spend_output(args, node, encrypted, password, level, pub, addr))
    else:
        print(addr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RpcError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
