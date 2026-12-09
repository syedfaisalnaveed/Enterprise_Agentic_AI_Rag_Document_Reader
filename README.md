

## Local Development URLs

The following URLs are available when the FastAPI development server is running.

| Purpose | URL |
|---|---|
| API Welcome | http://127.0.0.1:8000/ |
| API Health Check | http://127.0.0.1:8000/api/v1/health |
| Swagger Documentation | http://127.0.0.1:8000/docs |
| ReDoc Documentation | http://127.0.0.1:8000/redoc |


## PDF Extraction and OCR

The platform supports PDF text extraction using PyMuPDF and OCR-based text recognition using RapidOCR.

### OCR Engine

The current production OCR implementation uses:

| Component | Configuration |
|---|---|
| OCR Engine | RapidOCR |
| RapidOCR Version | 3.10.1 |
| Detection Model | PP-OCRv6 SMALL |
| Recognition Model | PP-OCRv6 SMALL |
| Text Direction Classifier | PP-OCRv4 Mobile |
| Inference Runtime | ONNX Runtime |
| ONNX Runtime Version | 1.32.0 |
| Execution Provider | CPU |

The SMALL configuration was selected after benchmarking it against the MEDIUM configuration. It provides substantially faster processing with only a small difference in measured confidence on the tested furnace manual.

### PDF Extraction Workflow

The PDF extraction process follows these steps:

1. The uploaded PDF is validated.
2. PyMuPDF attempts to extract existing embedded text.
3. Pages requiring OCR are rendered as images.
4. RapidOCR processes the rendered page images.
5. Extracted text and OCR confidence information are retained in the extraction results.
6. The extracted content is passed to the downstream document processing and RAG ingestion pipeline.

OCR is used as a fallback when usable embedded text is unavailable.

### Installation

The OCR dependencies are included in the project's `requirements.txt` file.

Install the project dependencies from the project root using:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The current OCR dependencies are:

```text
rapidocr==3.10.1
onnxruntime==1.32.0
```

### OCR Validation and Limitations

The selected OCR configuration was tested against the 45-page furnace instruction manual.

The production extractor successfully processed all 45 pages and returned:

- 45 pages processed.
- 45 pages using OCR.
- No pages without extracted text.
- Average OCR confidence of 98.02%.
- 56,320 extracted characters.

OCR confidence is an indicator of recognition confidence, not a guarantee of factual accuracy. Technical diagrams, complex tables, symbols, and Japanese labels may require additional verification.

For safety-critical technical values and machine operating instructions, the original technical manual remains the authoritative source. OCR-generated content should be checked against the original document when accuracy is critical.




### Start the Backend

Run this command from the project root:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Note:** These URLs are available locally only while the development server is running.

