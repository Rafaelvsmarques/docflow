"""Regression tests for bounded helper output and optional actual OCR."""
import io
import shutil
import sys
import unittest
from docflow.extract import _external,read_text,ProcessingError,MAX_TEXT

class ParserLimits(unittest.TestCase):
    def test_bad_format(self):
        with self.assertRaises(ProcessingError):read_text("fake.pdf",b"not a pdf")
    def test_bounded_output(self):
        self.assertEqual(_external([sys.executable,"-c","print('hello')"]).strip(),"hello")
        with self.assertRaises(ProcessingError):
            _external([sys.executable,"-c",f"print('x'*{MAX_TEXT*4+1})"])
    def test_nonzero_exit(self):
        with self.assertRaises(ProcessingError):_external([sys.executable,"-c","raise SystemExit(1)"])
    @unittest.skipUnless(shutil.which("tesseract"),"Tesseract not installed")
    def test_real_synthetic_ocr(self):
        try:
            from PIL import Image,ImageDraw,ImageFont
        except ImportError: self.skipTest("Pillow unavailable")
        image=Image.new("RGB",(900,180),"white")
        draw=ImageDraw.Draw(image)
        try:font=ImageFont.truetype("DejaVuSans.ttf",44)
        except OSError:self.skipTest("Test font unavailable")
        draw.text((30,50),"INVOICE 12345",fill="black",font=font)
        raw=io.BytesIO();image.save(raw,format="PNG")
        text,method=read_text("synthetic.png",raw.getvalue())
        self.assertEqual(method,"ocr");self.assertIn("12345",text)
if __name__=="__main__":unittest.main()
