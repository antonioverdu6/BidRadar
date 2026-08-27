import io
from pypdf import PdfWriter
from src.ingestion.pdf_parser import PdfParser

def test_pdf_parser_empty_bytes():
    assert PdfParser.extract_text_from_bytes(b"") == ""

def test_pdf_parser_valid_pdf():
    # Generate an in-memory PDF with pypdf for testing
    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=200)
    
    # Write sample PDF bytes
    buffer = io.BytesIO()
    writer.write(buffer)
    pdf_bytes = buffer.getvalue()
    
    # Plain text extraction from a blank page returns empty string without error
    extracted = PdfParser.extract_text_from_bytes(pdf_bytes)
    assert isinstance(extracted, str)
