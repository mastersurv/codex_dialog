"""Read a local resume without sending the document to a service."""
from pathlib import Path
from zipfile import ZipFile


class ResumeError(ValueError):
    pass


def docx_lines(path):
    from defusedxml.ElementTree import fromstring

    with ZipFile(path) as archive:
        document = archive.getinfo("word/document.xml")
        if document.file_size > 16 * 1024**2:
            raise ResumeError("Слишком большой документ Word. Сохраните только страницы резюме.")
        root = fromstring(archive.read(document))
    # Traverse the body in document order, including paragraphs inside tables.
    word = root.tag.split("}")[0] + "}"
    parts = []
    for node in root.find(word + "body").iter():
        if node.tag == word + "p":
            if parts:
                yield "".join(parts)
            parts = []
        elif node.tag == word + "t":
            parts.append(node.text or "")
        elif node.tag in (word + "tab", word + "br", word + "cr"):
            parts.append("\n" if node.tag != word + "tab" else " ")
    yield "".join(parts)


def pdf_pages(path):
    from pypdf import PdfReader

    with path.open("rb") as stream:
        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise ResumeError("PDF защищён. Выберите копию без пароля.")
        for page in reader.pages:
            yield page.extract_text() or ""


def read_resume(filename):
    path = Path(filename)
    parser = {".pdf": pdf_pages, ".docx": docx_lines}.get(path.suffix.lower())
    if not parser:
        raise ResumeError("Выберите резюме в формате PDF или DOCX.")
    try:
        if path.stat().st_size > 25 * 1024**2:
            raise ResumeError("Размер файла превышает 25 МБ. Выберите уменьшенную копию.")
        lines = []
        for part in parser(path):
            for line in part.replace("\x00", "").splitlines():
                line = " ".join(line.split())
                if line:
                    lines.append(line)
    except ResumeError:
        raise
    except ImportError:
        raise ResumeError("Обновите зависимости через Setup.cmd или ./setup.sh.") from None
    except Exception:
        raise ResumeError("Не удалось прочитать резюме. Проверьте файл или сохраните его заново.") from None
    if not lines:
        raise ResumeError("Текст не найден. Для скана сначала выполните распознавание текста (OCR).")
    return "\n".join(lines)
