"""Prüft SSH-Signaturen (Format SSHSIG, wie `ssh-keygen -Y sign` und Git sie erzeugen) – nur Ed25519.

Mit diesem Baustein prüft das Programm, ob ein Update wirklich vom Herausgeber stammt: Das Release enthält
`update.json` und `update.json.sig`. Die Signatur muss mit einem der im Programm eingebauten öffentlichen
Schlüssel gemacht sein und den vereinbarten Namensraum tragen (eine Git-Commit-Signatur – Namensraum
"git" – lässt sich so nicht als Update-Signatur missbrauchen).

Formatbeschreibung: https://github.com/openssh/openssh-portable/blob/master/PROTOCOL.sshsig
"""
import base64
import hashlib
import struct

MAGIC = b"SSHSIG"
ARMOR_BEGIN = "-----BEGIN SSH SIGNATURE-----"
ARMOR_END = "-----END SSH SIGNATURE-----"


class SignatureError(Exception):
    pass


def _read_string(buf, pos):
    if pos + 4 > len(buf):
        raise SignatureError("Signatur abgeschnitten")
    (n,) = struct.unpack(">I", buf[pos:pos + 4])
    pos += 4
    if pos + n > len(buf):
        raise SignatureError("Signatur abgeschnitten")
    return buf[pos:pos + n], pos + n


def _string(b):
    return struct.pack(">I", len(b)) + b


def parse_public_key(line):
    """'ssh-ed25519 AAAA… [Kommentar]' -> 32 Byte Schlüssel."""
    parts = line.strip().split()
    if len(parts) < 2 or parts[0] != "ssh-ed25519":
        raise SignatureError("nur ssh-ed25519-Schlüssel werden unterstützt")
    return _ed25519_from_blob(base64.b64decode(parts[1]))


def _ed25519_from_blob(blob):
    kind, pos = _read_string(blob, 0)
    key, pos = _read_string(blob, pos)
    if kind != b"ssh-ed25519" or len(key) != 32 or pos != len(blob):
        raise SignatureError("kein gültiger Ed25519-Schlüssel")
    return key


def _unarmor(text):
    text = text.strip()
    if not (text.startswith(ARMOR_BEGIN) and text.endswith(ARMOR_END)):
        raise SignatureError("keine SSH-Signatur")
    body = "".join(text[len(ARMOR_BEGIN):-len(ARMOR_END)].split())
    try:
        return base64.b64decode(body, validate=True)
    except ValueError as e:
        raise SignatureError("Signatur nicht lesbar") from e


def verify(data, signature_text, namespace, trusted_keys):
    """Prüft, ob `signature_text` eine gültige Signatur über `data` (bytes) im Namensraum `namespace` ist,
    gemacht mit einem der `trusted_keys` ('ssh-ed25519 AAAA…'). Gibt den passenden Schlüssel zurück,
    sonst SignatureError."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    blob = _unarmor(signature_text)
    if not blob.startswith(MAGIC):
        raise SignatureError("keine SSHSIG-Signatur")
    pos = len(MAGIC)
    if pos + 4 > len(blob) or struct.unpack(">I", blob[pos:pos + 4])[0] != 1:
        raise SignatureError("unbekannte SSHSIG-Version")
    pos += 4
    pubblob, pos = _read_string(blob, pos)
    ns, pos = _read_string(blob, pos)
    reserved, pos = _read_string(blob, pos)
    hash_alg, pos = _read_string(blob, pos)
    sigblob, pos = _read_string(blob, pos)
    if pos != len(blob):
        raise SignatureError("Daten hinter der Signatur")
    if ns != namespace.encode():
        raise SignatureError(f"falscher Namensraum ({ns.decode(errors='replace')})")
    if hash_alg not in (b"sha512", b"sha256"):
        raise SignatureError("unbekanntes Hashverfahren")

    key = _ed25519_from_blob(pubblob)
    matching = [k for k in trusted_keys if parse_public_key(k) == key]
    if not matching:
        raise SignatureError("Signatur stammt nicht vom Herausgeber (unbekannter Schlüssel)")

    sig_kind, p = _read_string(sigblob, 0)
    sig, p = _read_string(sigblob, p)
    if sig_kind != b"ssh-ed25519" or len(sig) != 64 or p != len(sigblob):
        raise SignatureError("keine Ed25519-Signatur")

    digest = (hashlib.sha512 if hash_alg == b"sha512" else hashlib.sha256)(data).digest()
    signed = MAGIC + _string(ns) + _string(reserved) + _string(hash_alg) + _string(digest)
    try:
        Ed25519PublicKey.from_public_bytes(key).verify(sig, signed)
    except InvalidSignature as e:
        raise SignatureError("Signatur ungültig – Datei verändert?") from e
    return matching[0]
