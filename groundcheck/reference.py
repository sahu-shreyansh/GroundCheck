"""Load policy text from a local document or an HTTP(S) resource."""

from contextlib import closing
import csv
from html.parser import HTMLParser
from http.client import HTTPConnection, HTTPSConnection, HTTPException
from ipaddress import ip_address, ip_network
from io import BytesIO, StringIO
from pathlib import Path
import socket
import stat
from urllib.parse import quote, urljoin, urlsplit
from zipfile import ZipFile


class _PageText(HTMLParser):
    blocks = set("p div section article main h1 h2 h3 h4 h5 h6 li tr ul ol blockquote br".split())
    excluded = {"head", "script", "style", "template", "noscript", "nav"}
    void = set("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self):
        super().__init__()
        self.parts = []
        self.paragraphs = []
        self.ignored = []

    def flush(self):
        paragraph = " ".join("".join(self.parts).split())
        if paragraph:
            self.paragraphs.append(paragraph)
        self.parts.clear()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        navigation = (attributes.get("role") or "").lower() == "navigation"
        if tag in self.excluded or navigation or "hidden" in attributes or tag in self.ignored:
            if tag not in self.void:
                self.ignored.append(tag)
            return
        if not self.ignored and tag in self.blocks:
            self.flush()
        if not self.ignored and tag in {"th", "td"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.ignored:
            if self.ignored[-1] == tag:
                self.ignored.pop()
        elif tag in self.blocks:
            self.flush()

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)


def _row_text(cells):
    return " ".join(str(value).strip() for value in cells if value is not None and str(value).strip())


def _table_rows(rows):
    """Attach multi-column table headers to their original column positions."""
    headers = None
    for row in rows:
        values = ["" if cell is None else str(cell).strip() for cell in row]
        if not any(values):
            continue
        if headers is None:
            headers = values if sum(bool(v) for v in values) >= 2 else []
            if headers:
                yield " | ".join(headers)
                continue
        if headers:
            fields = []
            for i, value in enumerate(values):
                if value:
                    label = headers[i] if i < len(headers) and headers[i] else f"Column {i + 1}"
                    # Embedded line breaks belong to the field, not a new row.
                    fields.append(f"{' '.join(label.split())}: {' '.join(value.split())}")
            yield " | ".join(fields)
        else:
            yield _row_text(values)


def _join_paragraphs(paragraphs):
    # Repeated spreadsheet labels and shared strings can expand during rendering.
    output = StringIO()
    for paragraph in paragraphs:
        if not paragraph:
            continue
        if output.tell() + len(paragraph) + 2 > _MAX_TEXT:
            raise ValueError("Extracted reference exceeds the text size limit.")
        if output.tell():
            output.write("\n\n")
        output.write(paragraph)
    return output.getvalue()


def _pdf(stream):
    from pypdf import PdfReader

    reader = PdfReader(stream)
    if reader.is_encrypted:
        raise ValueError("Export an unlocked copy of the PDF.")
    text = _join_paragraphs(page.extract_text() for page in reader.pages)
    if not text.strip():
        raise ValueError("No extractable PDF text. Run OCR on scanned pages first.")
    return text


def _word(stream):
    from docx import Document
    from docx.table import Table

    def paragraphs():
        for block in Document(stream).iter_inner_content():
            if isinstance(block, Table):
                yield from (_row_text(cell.text for cell in row.cells) for row in block.rows)
            else:
                yield block.text

    return _join_paragraphs(paragraphs())


def _excel(stream):
    from openpyxl import DEFUSEDXML, load_workbook

    if not DEFUSEDXML:
        raise ValueError("Install requirements-documents.txt and enable defusedxml for Excel input.")

    workbook = load_workbook(stream, read_only=True, data_only=True)

    def rows():
        for sheet in workbook.worksheets:
            if sheet.sheet_state == "visible":
                sheet.reset_dimensions()
                yield from _table_rows(sheet.values)

    try:
        return _join_paragraphs(rows())
    finally:
        workbook.close()


_DOCUMENTS = {".pdf": _pdf, ".docx": _word, ".xlsx": _excel}
_MIME_TYPES = {
    "text/html": ".html",
    "application/xhtml+xml": ".html",
    "text/plain": ".txt",
    "text/csv": ".csv",
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
}
_WEB_SUFFIXES = set(_MIME_TYPES.values()) | {".htm"}
_MAX_INPUT = 20 * 1024 * 1024
_MAX_TEXT = 20 * 1024 * 1024
_MAX_OFFICE_EXPANDED = 64 * 1024 * 1024
_SOCKET_TIMEOUT = 15


def _bounded_read(stream):
    data = stream.read(_MAX_INPUT + 1)
    if len(data) > _MAX_INPUT:
        raise ValueError("Input exceeds the 20 MiB size limit.")
    return data


def read_local_input(path):
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Expected a regular input file.")
    if info.st_size > _MAX_INPUT:
        raise ValueError("Input exceeds the 20 MiB size limit.")
    with path.open("rb") as stream:
        return _bounded_read(stream)


def _connect_public(address, timeout, source_address=None):
    # HTTPConnection keeps the hostname for Host and TLS. Dial only a vetted
    # numeric address from this DNS lookup, including after a redirect.
    records = socket.getaddrinfo(*address, type=socket.SOCK_STREAM)
    if not records:
        raise ValueError("Website hostname has no network address.")
    for _, _, _, _, endpoint in records:
        ip = ip_address(endpoint[0])
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if (not ip.is_global or ip.is_multicast or ip.is_reserved
                or (ip.version == 6 and (ip.sixtofour or ip.teredo or ip.is_site_local))
                or ip in ip_network("192.0.0.0/24")):
            raise ValueError("Website references require a public network destination.")
    last_error = None
    for family, kind, proto, _, endpoint in records:
        sock = socket.socket(family, kind, proto)
        try:
            sock.settimeout(timeout)
            sock.connect(endpoint)
            return sock
        except OSError as error:
            sock.close()
            last_error = error
    raise last_error


def _download(url):
    try:
        for _ in range(6):
            site = urlsplit(url)
            if site.scheme not in {"http", "https"} or not site.hostname or site.username is not None:
                raise ValueError("Supply an HTTP or HTTPS URL with a host and no embedded credentials.")
            transport = HTTPSConnection if site.scheme == "https" else HTTPConnection
            with closing(transport(site.hostname, site.port, timeout=_SOCKET_TIMEOUT)) as connection:
                connection._create_connection = _connect_public
                target = quote(site.path or "/", safe="/%:@!$&'()*+,;=-._~")
                if site.query:
                    target += "?" + quote(site.query, safe="/?%:@!$&'()*+,;=-._~")
                connection.request("GET", target, headers={"User-Agent": "GroundCheck/1.0"})
                with connection.getresponse() as response:
                    if response.status in {301, 302, 303, 307, 308}:
                        location = response.getheader("Location")
                        if not location:
                            raise ValueError("Website redirect has no destination.")
                        url = urljoin(url, location)
                        if site.scheme == "https" and urlsplit(url).scheme == "http":
                            raise ValueError("HTTPS reference cannot redirect to HTTP.")
                        continue
                    if response.status != 200:
                        raise ValueError(f"Website returned HTTP {response.status}.")
                    length = response.getheader("Content-Length")
                    if length is not None and int(length) > _MAX_INPUT:
                        raise ValueError("Input exceeds the 20 MiB size limit.")
                    mime = response.headers.get_content_type()
                    suffix = Path(site.path).suffix.lower()
                    if mime == "application/vnd.ms-excel" and suffix == ".csv":
                        mime = "text/csv"
                    if mime in _MIME_TYPES:
                        suffix = _MIME_TYPES[mime]
                    elif mime != "application/octet-stream" or suffix not in _WEB_SUFFIXES:
                        raise ValueError(f"Unsupported website content type: {mime}.")
                    data = _bounded_read(response)
                    if length is not None and len(data) != int(length):
                        raise ValueError("Incomplete website response.")
                    return data, suffix, response.headers.get_content_charset() or "utf-8-sig"
        raise ValueError("Website exceeded five redirects.")
    except (OSError, HTTPException) as error:
        raise ValueError(f"Could not download the reference: {error}") from error


def load_reference(source: str | Path) -> str:
    """Extract reference text in reading order for use with evaluate()."""
    name = str(source)
    if "://" in name:
        if urlsplit(name).scheme.lower() not in {"http", "https"}:
            raise ValueError("Website references must use HTTP or HTTPS.")
        data, suffix, encoding = _download(name)
    else:
        path = Path(source)
        suffix = path.suffix.lower()
        data = read_local_input(path)
        encoding = "utf-8-sig"

    if suffix in _DOCUMENTS:
        try:
            if suffix in {".docx", ".xlsx"}:
                with ZipFile(BytesIO(data)) as archive:
                    if sum(item.file_size for item in archive.infolist()) > _MAX_OFFICE_EXPANDED:
                        raise ValueError("Office document exceeds the 64 MiB expanded size limit.")
            text = _DOCUMENTS[suffix](BytesIO(data))
        except ImportError as error:
            raise ValueError("Install the document readers with python -m pip install -r requirements-documents.txt.") from error
        except Exception as error:
            # The three external parsers expose different malformed-file exceptions.
            raise ValueError(f"Could not read {suffix} reference: {error}") from error
    elif suffix in {".doc", ".xls"}:
        modern = {".doc": ".docx", ".xls": ".xlsx"}[suffix]
        raise ValueError(f"Save the legacy {suffix} document as {modern} and try again.")
    else:
        try:
            text = data.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")
        except (UnicodeError, LookupError) as error:
            raise ValueError(f"Cannot decode the reference using {encoding}.") from error
        if "\x00" in text:
            raise ValueError("Unsupported binary reference. Supply a text or supported document file.")
        if suffix in {".html", ".htm"}:
            parser = _PageText()
            parser.feed(text)
            parser.close()
            parser.flush()
            text = "\n\n".join(parser.paragraphs)
        elif suffix == ".csv":
            try:
                rows = csv.reader(StringIO(text, newline=""), strict=True)
                text = _join_paragraphs(_table_rows(rows))
            except csv.Error as error:
                raise ValueError(f"Invalid CSV reference: {error}") from error
    if not any(c.isalnum() for c in text):
        raise ValueError("Expected at least one statement of extractable reference text.")
    return text
