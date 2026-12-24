import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from resume_import import read_resume, ResumeError


class ResumeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_docx(self):
        file = self.folder / "Профиль.DOCX"
        with ZipFile(file, "w") as archive:
            archive.writestr("word/document.xml", """
            <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
            <w:body>
              <w:p><w:r><w:t>Разра</w:t></w:r><w:r><w:t>ботчик</w:t></w:r></w:p>
              <w:tbl><w:tr><w:tc><w:p><w:r><w:t>Python</w:t><w:br/>
              <w:t>PostgreSQL</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
            </w:body></w:document>""")
        self.assertEqual(read_resume(file), "Разработчик\nPython\nPostgreSQL")

    def test_pdf(self):
        file = self.folder / "cv.pdf"
        writer = PdfWriter()
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        for phrase in ("Developer", "Python"):
            page = writer.add_blank_page(500, 700)
            page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F"): font})
            stream = DecodedStreamObject()
            stream.set_data(f"BT /F 12 Tf 10 600 Td ({phrase}) Tj ET".encode())
            page[NameObject("/Contents")] = writer._add_object(stream)
        writer.write(file)
        self.assertEqual(read_resume(file), "Developer\nPython")

    def test_errors(self):
        file = self.folder / "blank.pdf"
        writer = PdfWriter()
        writer.add_blank_page(500, 700)
        writer.write(file)
        with self.assertRaisesRegex(ResumeError, "OCR"):
            read_resume(file)
        file.write_bytes(b"bad")
        with self.assertRaises(ResumeError):
            read_resume(file.with_suffix(".doc"))
        with self.assertRaises(ResumeError):
            read_resume(file)
