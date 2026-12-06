import json
import os
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.pipeline import TaskFactoryPipeline

app = FastAPI(title="Coding Task Factory API")
app.mount("/static", StaticFiles(directory="static"), name="static")

OUTPUT_FILE = "outputs/verified_tasks.jsonl"


class GenerateRequest(BaseModel):
    repo_source: str
    num_tasks: int = 2
    custom_prompt: Optional[str] = None


@app.get("/")
def serve_frontend():
    return FileResponse("static/index.html")


@app.post("/api/generate")
def generate_tasks(req: GenerateRequest):
    try:
        pipeline = TaskFactoryPipeline(output_file=OUTPUT_FILE)
        result = pipeline.run(
            repo_source=req.repo_source.strip(),
            num_tasks=req.num_tasks,
            custom_prompt=req.custom_prompt,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/tasks")
def get_verified_tasks():
    if not os.path.exists(OUTPUT_FILE):
        return {"tasks": []}
    tasks = []
    with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                tasks.append(json.loads(line))
    return {"tasks": list(reversed(tasks))}