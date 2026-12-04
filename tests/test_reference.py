from contextlib import redirect_stdout
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import find_spec
from io import StringIO
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from threading import Event, Thread
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from groundcheck import evaluate, load_reference
from groundcheck import reference
from groundcheck.__main__ import main


ROOT = Path(__file__).resolve().parents[1]
RULE = "Returns are accepted within 30 days."
ANSWER = "Returns are accepted within 14 days."
MIXED = f"{RULE} {ANSWER} Guests get free delivery."


class QuietHandler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".csv": "application/vnd.ms-excel"}

    def do_GET(self):
        if self.path == "/slow":
            Event().wait(0.4)
            return
        if self.path == "/no-length":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"Test policy")
            return
        if self.path in {"/redirect", "/wrong-scheme"}:
            self.send_response(302)
            self.send_header("Location", "/policy.html" if self.path == "/redirect" else "file:///unused")
            self.end_headers()
        else:
            super().do_GET()

    def log_message(self, *args):
        pass


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.answer = self.folder / "answer.txt"
        self.answer.write_text(MIXED, encoding="utf-8")

    def cli(self, source):
        return subprocess.run(
            [sys.executable, "-m", "groundcheck", "--reference", str(source),
             "--answer", str(self.answer)], cwd=ROOT, capture_output=True, text=True,
        )

    def assert_deadline(self, source):
        run = self.cli(source)
        self.assertEqual(0, run.returncode, run.stderr)
        self.assertEqual(evaluate(RULE, MIXED), json.loads(run.stdout))

    def test_fixture_and_plain_text_equivalence(self):
        plain = self.folder / "policy.txt"
        plain.write_text(RULE, encoding="utf-8-sig")
        self.assert_deadline(plain)
        fixture = self.folder / "example.json"
        fixture.write_text(json.dumps(dict(reference=RULE, answer=MIXED)), encoding="utf-8-sig")
        run = subprocess.run([sys.executable, "-S", "-m", "groundcheck", "--case", str(fixture)],
                             cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(evaluate(RULE, MIXED), json.loads(run.stdout))

    def test_plain_files_keep_universal_newlines(self):
        path = self.folder / "policy.txt"
        for doc in (path, self.answer):
            doc.write_bytes(b"Pickup is\r\nfree.")
        item, = json.loads(self.cli(path).stdout)["claims"]
        self.assertEqual(("Pickup is\nfree.", "Pickup is\nfree."), (item["claim"], item["evidence"]))

    def test_csv(self):
        path = self.folder / "rules.csv"
        path.write_text('Policy,Notes\n"One, two",Three\n' + RULE, encoding="utf-8-sig")
        self.assertEqual(f"Policy | Notes\n\nPolicy: One, two | Notes: Three\n\nPolicy: {RULE}",
                         load_reference(path))
        path.write_text(RULE, encoding="utf-8-sig")
        self.assert_deadline(path)
        path.write_text('"Unclosed quote', encoding="utf-8")
        self.assertEqual(2, self.cli(path).returncode)

    @unittest.skipUnless(find_spec("docx"), "Install the optional Word reader")
    def test_word_paragraphs_and_table_in_order(self):
        from docx import Document

        path = self.folder / "policy.DOCX"
        doc = Document()
        doc.add_heading("Café returns", 1)
        doc.add_paragraph("First paragraph without punctuation")
        row = doc.add_table(rows=1, cols=2).rows[0]
        row.cells[0].text = "Gold"
        row.cells[1].text = "membership"
        row = doc.tables[0].add_row()
        row.cells[0].text, row.cells[1].text = "Silver", "rewards"
        doc.add_paragraph(RULE)
        doc.save(path)
        self.assertEqual(f"Café returns\n\nFirst paragraph without punctuation\n\nGold membership\n\nSilver rewards\n\n{RULE}", load_reference(path))
        self.assert_deadline(path)

    @unittest.skipUnless(find_spec("openpyxl"), "Install the optional Excel reader")
    def test_excel_visible_sheets_and_rows(self):
        from openpyxl import Workbook

        path = self.folder / "policy.xlsx"
        book = Workbook()
        book.active.append(["Plan", "Grace period", "Fee"])
        book.active.append(["Café", None, 0])
        book.create_sheet("Returns").append([RULE])
        hidden = book.create_sheet("Draft")
        hidden.sheet_state = "hidden"
        hidden.append([ANSWER])
        book.save(path)
        book.close()
        self.assertEqual(f"Plan | Grace period | Fee\n\nPlan: Café | Fee: 0\n\n{RULE}", load_reference(path))
        self.assert_deadline(path)

    @unittest.skipUnless(find_spec("pypdf"), "Install the optional PDF reader")
    def test_pdf_text_and_image_only_error(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        path = self.folder / "policy.pdf"
        writer = PdfWriter()
        page = writer.add_blank_page(width=300, height=100)
        writer.write(path)
        run = self.cli(path)
        self.assertEqual(2, run.returncode)
        self.assertIn("OCR", run.stderr)
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
            NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 10 50 Td ({RULE}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = stream
        second = writer.add_blank_page(width=300, height=100)
        second[NameObject("/Resources")] = page[NameObject("/Resources")]
        second_stream = DecodedStreamObject()
        second_stream.set_data(b"BT /F1 12 Tf 10 50 Td (Caf\xe9 page) Tj ET")
        second[NameObject("/Contents")] = second_stream
        writer.write(path)
        pages = load_reference(path).split("\n\n")
        self.assertEqual([RULE, "Café page"], [part.strip() for part in pages])
        self.assert_deadline(path)

    def test_web_page_and_downloaded_csv(self):
        (self.folder / "policy.html").write_text(
            f"<html><head><title>{ANSWER}</title></head><body><h1>Returns</h1>"
            f"<p>Returns are <b>accepted</b> within 30 days.</p><script>{ANSWER}</script>"
            f"<nav>{ANSWER}</nav><div role='navigation'>{ANSWER}</div><style>{ANSWER}</style>"
            "</body></html>", encoding="utf-8",
        )
        (self.folder / "policy.csv").write_text(RULE, encoding="utf-8")
        (self.folder / "empty.html").write_text("<script>renderPolicy()</script>", encoding="utf-8")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=self.folder))
        with server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                # The production client rejects loopback. Only the test transport
                # connects to our fixture server, including during CLI handling.
                denied = self.cli(base + "/policy.html")
                self.assertEqual(2, denied.returncode)
                self.assertIn("public network", denied.stderr)
                with patch.object(reference, "_connect_public", socket.create_connection):
                    self.assertEqual(f"Returns\n\n{RULE}", load_reference(base + "/policy.html"))
                    for path in ("/policy.html", "/policy.csv", "/redirect"):
                        args = ["groundcheck", "--reference", base + path, "--answer", str(self.answer)]
                        output = StringIO()
                        with patch.object(sys, "argv", args), redirect_stdout(output):
                            main()
                        self.assertEqual(evaluate(RULE, MIXED), json.loads(output.getvalue()))
                    with patch.object(reference, "_MAX_INPUT", 4):
                        for path in ("/policy.html", "/no-length"):
                            with self.assertRaisesRegex(ValueError, "size limit"):
                                load_reference(base + path)
                    with patch.object(reference, "_SOCKET_TIMEOUT", 0.1), self.assertRaisesRegex(ValueError, "timed out"):
                        load_reference(base + "/slow")
                    with self.assertRaisesRegex(ValueError, "HTTP 404"):
                        load_reference(base + "/missing")
                    with self.assertRaisesRegex(ValueError, "extractable reference text"):
                        load_reference(base + "/empty.html")
                    with self.assertRaisesRegex(ValueError, "HTTP or HTTPS"):
                        load_reference(base + "/wrong-scheme")
            finally:
                server.shutdown()
                thread.join()

    def test_table_claim_cannot_discard_row_scope(self):
        path = self.folder / "rules.csv"
        path.write_text("Membership,Pickup fee\nGold,Free\nSilver,10 credits", encoding="utf-8")
        policy = load_reference(path)
        item, = evaluate(policy, "Pickup fee is free.")["claims"]
        self.assertEqual(("unsupported", None), (item["verdict"], item["evidence"]))
        row = "Membership: Gold | Pickup fee: Free"
        item, = evaluate(policy, row)["claims"]
        self.assertEqual(("supported", row), (item["verdict"], item["evidence"]))

        path.write_text('Plan,Benefit\nStaff,"Shipping is free.\n\nPickup is free."', encoding="utf-8")
        item, = evaluate(load_reference(path), "Pickup is free.")["claims"]
        self.assertEqual(("unsupported", None), (item["verdict"], item["evidence"]))

    def test_hidden_subtree_never_becomes_evidence(self):
        path = self.folder / "policy.html"
        path.write_text("<p>Parking is free.</p><div hidden><div>Pickup is free.</div>"
                        "<p hidden='false'>Repairs are free.</p></div><input hidden>"
                        "<p><span hidden='until-found'>Discounted </span>Delivery is free.</p>",
                        encoding="utf-8")
        policy = load_reference(path)
        self.assertEqual("Parking is free.\n\nDelivery is free.", policy)
        items = evaluate(policy, "Pickup is free. Repairs are free. Delivery is free.")["claims"]
        self.assertEqual([("unsupported", None), ("unsupported", None), ("supported", "Delivery is free.")],
                         [(c["verdict"], c["evidence"]) for c in items])

    def test_empty_and_unicode_tables(self):
        path = self.folder / "rules.csv"
        path.write_text("Plan,Fee,Notes\nGold,0,\nCafé,,Crédit", encoding="utf-8-sig")
        self.assertEqual(["Plan | Fee | Notes", "Plan: Gold | Fee: 0", "Plan: Café | Notes: Crédit"],
                         load_reference(path).split("\n\n"))
        for content in (b"", b"   ", b",,\r\n", b"\xff", b"\x00", b"!?"):
            with self.subTest(content=content):
                path.write_bytes(content)
                self.assertEqual(2, self.cli(path).returncode)

    def test_local_and_office_sizes(self):
        path = self.folder / "policy.txt"
        path.write_bytes(b"Large input")
        with patch.object(reference, "_MAX_INPUT", 4), self.assertRaisesRegex(ValueError, "size limit"):
            load_reference(path)
        csv = self.folder / "policy.csv"
        csv.write_text("First,Second\nA,B", encoding="utf-8")
        with patch.object(reference, "_MAX_TEXT", 15), self.assertRaisesRegex(ValueError, "text size limit"):
            load_reference(csv)
        path = self.folder / "policy.xlsx"
        with ZipFile(path, "w") as archive:
            archive.writestr("test.txt", "small test entry")
        with patch.object(reference, "_MAX_OFFICE_EXPANDED", 4), self.assertRaisesRegex(ValueError, "expanded size"):
            load_reference(path)

    def test_missing_optional_readers(self):
        for suffix in (".pdf", ".docx", ".xlsx"):
            path = self.folder / ("policy" + suffix)
            with ZipFile(path, "w"):
                pass
            run = subprocess.run([sys.executable, "-S", "-m", "groundcheck", "--reference",
                                  str(path), "--answer", str(self.answer)], cwd=ROOT,
                                 capture_output=True, text=True)
            self.assertEqual(2, run.returncode)
            self.assertIn("requirements-documents.txt", run.stderr)
            self.assertFalse(run.stdout)

    def test_public_destination_and_timeout(self):
        # Inspect transport choices without contacting any network destination.
        endpoint = ("8.8.8.8", 443)
        records = [(socket.AF_INET, socket.SOCK_STREAM, 0, "", endpoint)]
        with patch.object(socket, "getaddrinfo", return_value=records) as lookup, patch.object(socket, "socket") as dial:
            reference._connect_public(("example.org", 443), 15)
            lookup.assert_called_once()
            dial.return_value.connect.assert_called_once_with(endpoint)
            dial.return_value.settimeout.assert_called_once_with(15)
            for ip in ("127.0.0.1", "10.0.0.1", "169.254.1.1", "::1", "::ffff:127.0.0.1", "224.0.0.1"):
                lookup.return_value = records + [(socket.AF_INET, socket.SOCK_STREAM, 0, "", (ip, 443))]
                with self.subTest(ip=ip), self.assertRaisesRegex(ValueError, "public network"):
                    reference._connect_public(("example.org", 443), 15)
            self.assertEqual(1, dial.call_count)
        with patch.object(reference, "_connect_public", side_effect=socket.timeout("timed out")) as dial:
            with self.assertRaisesRegex(ValueError, "timed out"):
                load_reference("http://example.org")
            self.assertEqual(15, dial.call_args.args[1])

    def test_redirect_revalidates_destination(self):
        from unittest.mock import MagicMock

        redirect = MagicMock()
        redirect.status = 302
        redirect.getheader.return_value = "http://127.0.0.1/policy"
        next_connection = reference.HTTPConnection("127.0.0.1", timeout=15)
        with patch.object(reference, "HTTPConnection", wraps=reference.HTTPConnection) as factory:
            first = MagicMock()
            first.getresponse.return_value.__enter__.return_value = redirect
            factory.side_effect = [first, next_connection]
            with self.assertRaisesRegex(ValueError, "public network"):
                load_reference("http://example.org")
            self.assertEqual(2, factory.call_count)

    def test_unreadable_document_and_scheme(self):
        for suffix in (".pdf", ".docx", ".xlsx", ".doc", ".xls"):
            with self.subTest(suffix=suffix):
                path = self.folder / ("bad" + suffix)
                path.write_bytes(b"unreadable")
                run = self.cli(path)
                self.assertEqual(2, run.returncode)
                self.assertFalse(run.stdout)
                self.assertNotIn("Traceback", run.stderr)
        with self.assertRaisesRegex(ValueError, "HTTP or HTTPS"):
            load_reference("ftp://example.invalid/policy")
