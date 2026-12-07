"""Optional local IMAP adapter for user's own Suchauftrag email alerts (hybrid mode).

Never scrapes external sites; only reads email notifications from the user's own
mailbox when explicitly configured via environment variables.
"""

import email
import imaplib
import logging
import re
from dataclasses import dataclass
from email.header import decode_header
from email.message import Message

from orunly.ingestion.listing_parser import ParsedListing, parse_listing_text

logger = logging.getLogger(__name__)

_URL_RE = re.compile(r"https?://[^\s<>\"']+")
_KNOWN_PORTAL_SENDERS = (
    "immobilienscout24",
    "immowelt",
    "kleinanzeigen",
    "wg-gesucht",
)


@dataclass(frozen=True, slots=True)
class EmailAlertConfig:
    host: str
    username: str
    password: str
    folder: str = "INBOX"
    limit: int = 20


@dataclass(frozen=True, slots=True)
class ImportedEmailListing:
    subject: str
    sender: str
    url: str | None
    parsed: ParsedListing


def _decode_header_value(raw: str | None) -> str:
    if not raw:
        return ""
    parts = decode_header(raw)
    decoded: list[str] = []
    for chunk, charset in parts:
        if isinstance(chunk, bytes):
            decoded.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(chunk)
    return "".join(decoded)


def _extract_plain_text(msg: Message) -> str:
    if msg.is_multipart():
        chunks: list[str] = []
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                payload = part.get_payload(decode=True)
                if isinstance(payload, bytes):
                    charset = part.get_content_charset() or "utf-8"
                    chunks.append(payload.decode(charset, errors="replace"))
        return "\n".join(chunks)
    payload = msg.get_payload(decode=True)
    if isinstance(payload, bytes):
        charset = msg.get_content_charset() or "utf-8"
        return payload.decode(charset, errors="replace")
    return ""


def parse_email_message(raw_bytes: bytes) -> ImportedEmailListing | None:
    """Parse one RFC822 email alert if it comes from a supported property alert sender."""
    msg = email.message_from_bytes(raw_bytes)
    sender = _decode_header_value(msg.get("From"))
    subject = _decode_header_value(msg.get("Subject"))
    if not any(token in sender.lower() for token in _KNOWN_PORTAL_SENDERS):
        return None
    body = _extract_plain_text(msg)
    full_text = f"{subject}\n{body}"
    url_match = _URL_RE.search(full_text)
    url = url_match.group(0) if url_match else None
    parsed = parse_listing_text(full_text, url=url)
    return ImportedEmailListing(subject=subject, sender=sender, url=url, parsed=parsed)


def fetch_suchauftrag_emails(config: EmailAlertConfig) -> list[ImportedEmailListing]:
    """Connect over IMAP SSL to the user's mailbox and parse recent property alerts."""
    imported: list[ImportedEmailListing] = []
    with imaplib.IMAP4_SSL(config.host) as mailbox:
        mailbox.login(config.username, config.password)
        mailbox.select(config.folder, readonly=True)
        status, data = mailbox.search(None, "ALL")
        if status != "OK" or not data or not data[0]:
            return imported
        ids = data[0].split()[-config.limit :]
        for msg_id in reversed(ids):
            fetch_status, fetched = mailbox.fetch(msg_id, "(RFC822)")
            if fetch_status != "OK" or not fetched:
                continue
            first = fetched[0]
            if isinstance(first, tuple):
                item = parse_email_message(first[1])
                if item is not None:
                    imported.append(item)
    logger.info("Imported %d Suchauftrag listing emails from %s", len(imported), config.host)
    return imported
