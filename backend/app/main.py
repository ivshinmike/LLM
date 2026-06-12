"""FastAPI application for name analysis."""
import csv
import io
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from .ollama_client import OllamaClient, OllamaModelNotFoundError
from .config import OLLAMA_URL, OLLAMA_MODEL
from .validators import validate_name, ValidationError

app = FastAPI(
    title="Name Analyzer API",
    description="Локальный обработчик имён с использованием Ollama LLM",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ollama = OllamaClient(base_url=OLLAMA_URL, model=OLLAMA_MODEL)

# Путь к фронтенду (backend/app/main.py -> parent.parent = backend/ или /app/)
FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
if not FRONTEND_DIR.exists():
    FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


# --- Request/Response models ---

class NameAnalyzeRequest(BaseModel):
    name: str = Field(..., description="Имя для анализа", min_length=1)


class NameAnalyzeResponse(BaseModel):
    gender: str = Field(..., description="male | female | unknown")
    full_name: str = Field(..., description="Официальное имя")
    corrected_input: str = Field(..., description="Исправленное имя")


# --- API Endpoints ---

@app.get("/api/health")
async def health():
    """Проверка работоспособности сервиса."""
    models = []
    try:
        models = await ollama.list_models()
    except Exception:
        pass
    return {
        "status": "ok",
        "ollama_url": OLLAMA_URL,
        "model": OLLAMA_MODEL,
        "available_models": models,
        "hint": f"Модель не загружена? Выполните: ollama pull {OLLAMA_MODEL}" if not models else None,
    }


@app.post("/api/analyze-name", response_model=NameAnalyzeResponse)
async def analyze_name(data: NameAnalyzeRequest):
    """
    Анализ одного имени.
    Возвращает пол, официальное имя и исправленную форму.
    """
    try:
        validate_name(data.name)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail={"code": e.code, "message": e.message})
    
    try:
        result = await ollama.analyze_name(data.name.strip())
        return NameAnalyzeResponse(**result)
    except OllamaModelNotFoundError as e:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "MODEL_NOT_FOUND",
                "message": str(e),
                "hint": f"Список моделей: ollama list. Скачать: ollama pull {OLLAMA_MODEL}"
            }
        )
    except Exception as e:
        err_msg = str(e)
        hint = "Убедитесь, что Ollama запущен (ollama serve) и модель загружена."
        if "404" in err_msg:
            hint = f"Модель не найдена. Выполните: ollama pull {OLLAMA_MODEL}"
        elif "Connection" in err_msg or "refused" in err_msg.lower():
            hint = "Ollama не запущен. Запустите Ollama и выполните: ollama run " + OLLAMA_MODEL
        raise HTTPException(
            status_code=503,
            detail={
                "code": "OLLAMA_ERROR",
                "message": err_msg,
                "hint": hint
            }
        )


@app.post("/api/analyze-csv")
async def analyze_csv(file: UploadFile = File(...)):
    """
    Анализ CSV-файла со списком имён.
    Ожидает колонку 'name' или первую колонку с именами.
    Возвращает CSV с колонками: исходное_имя, gender, full_name, corrected_input.
    """
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Требуется CSV-файл")
    
    content = await file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")
    
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = reader.fieldnames or ["name"]
    
    # Определяем колонку с именами
    name_col = "name" if "name" in fieldnames else fieldnames[0]
    
    output_headers = list(fieldnames) + ["gender", "full_name", "corrected_input"]
    output_rows = []
    errors = []
    
    for i, row in enumerate(reader):
        raw_name = row.get(name_col, "").strip()
        
        # Валидация
        try:
            validate_name(raw_name) if raw_name else None
        except ValidationError as e:
            output_rows.append({
                **row,
                "gender": "error",
                "full_name": "",
                "corrected_input": e.message,
            })
            continue
        
        if not raw_name:
            output_rows.append({
                **row,
                "gender": "unknown",
                "full_name": "",
                "corrected_input": "",
            })
            continue
        
        try:
            result = await ollama.analyze_name(raw_name)
            output_rows.append({
                **row,
                "gender": result["gender"],
                "full_name": result["full_name"],
                "corrected_input": result["corrected_input"],
            })
        except Exception as e:
            output_rows.append({
                **row,
                "gender": "error",
                "full_name": "",
                "corrected_input": str(e),
            })
    
    # Формируем CSV ответ
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=output_headers, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(output_rows)
    
    return Response(
        content=output.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=analyzed_names.csv"},
    )


# --- Frontend ---

if FRONTEND_DIR.exists():
    @app.get("/")
    async def serve_index():
        return FileResponse(FRONTEND_DIR / "index.html")

    @app.get("/styles.css")
    async def serve_css():
        return FileResponse(FRONTEND_DIR / "styles.css")

    @app.get("/app.js")
    async def serve_js():
        return FileResponse(FRONTEND_DIR / "app.js")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
