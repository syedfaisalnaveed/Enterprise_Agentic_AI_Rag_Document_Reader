

## Local Development URLs

The following URLs are available when the FastAPI development server is running.

| Purpose | URL |
|---|---|
| API Welcome | http://127.0.0.1:8000/ |
| API Health Check | http://127.0.0.1:8000/api/v1/health |
| Swagger Documentation | http://127.0.0.1:8000/docs |
| ReDoc Documentation | http://127.0.0.1:8000/redoc |

### Start the Backend

Run this command from the project root:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Note:** These URLs are available locally only while the development server is running.

