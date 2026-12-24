import cv2
import numpy as np

class BillQRScanner:

    def decode_qr(self, image_bytes):
        image_array = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

        if image is None:
            return []

        detector = cv2.QRCodeDetector()
        results = []

        try:
            success, decoded_info, points, straight_qr = detector.detectAndDecodeMulti(image)

            if success:
                results = [
                    text for text in decoded_info
                    if text and text.strip()
                ]

        except cv2.error:
            pass

        if not results:
            decoded_text, points, straight_qr = detector.detectAndDecode(image)

            if decoded_text:
                results.append(decoded_text)

        return results

    def decode_pdf(self, pdf_bytes):
        import fitz
        import numpy as np
        import cv2

        document = fitz.open(stream=pdf_bytes, filetype="pdf")
        results = []

        try:
            for page in document:
                pix = page.get_pixmap(
                    matrix=fitz.Matrix(4, 4),
                    alpha=False
                )

                image = np.frombuffer(
                    pix.samples, dtype=np.uint8
                ).reshape(pix.height, pix.width, pix.n)

                image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
                detector = cv2.QRCodeDetector()

                page_results = []

                try:
                    success, decoded, points, straight = (
                        detector.detectAndDecodeMulti(image)
                    )

                    if success:
                        page_results.extend(
                            text for text in decoded if text
                        )

                except cv2.error:
                    pass

                if not page_results:
                    text, points, straight = detector.detectAndDecode(image)

                    if text:
                        page_results.append(text)

                results.extend(page_results)

        finally:
            document.close()

        return results