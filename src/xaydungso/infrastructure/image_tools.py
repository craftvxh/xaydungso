"""Image reading and OCR behind one object; OpenCV and models load on first use."""

from xaydungso.core.paths import ocr_models


class LazyImageTools:
    def __init__(self):
        self._extractor = None

    def load(self, path):
        from xaydungso.infrastructure.image_preprocessing import load_image

        return load_image(path)

    def decode(self, data):
        from xaydungso.infrastructure.image_preprocessing import decode_image

        return decode_image(data)

    def rotate(self, image, turns):
        from xaydungso.infrastructure.image_preprocessing import rotate_quarter

        return rotate_quarter(image, turns)

    def extract(self, image):
        # One engine for the whole session, created on the first extraction.
        if self._extractor is None:
            from xaydungso.infrastructure.ocr import OcrEngine, TableExtractor

            self._extractor = TableExtractor(OcrEngine(ocr_models()))
        return self._extractor.extract(image)
