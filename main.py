from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import gzip
import tarfile
import tempfile
import os

app = FastAPI(
    title="Log Analyzer API",
    description="API for analyzing log files",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "message": "Log Analyzer API",
        "status": "running",
        "endpoints": {
            "health": "/health",
            "upload": "/upload",
            "docs": "/docs"
        }
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.post("/upload")
async def upload_log_file(file: UploadFile = File(...)):
    """Upload and process a log file."""
    content = await file.read()
    filename = file.filename.lower()
    
    result = {
        "filename": file.filename,
        "size_bytes": len(content),
        "files_extracted": []
    }
    
    try:
        if filename.endswith('.tar.gz') or filename.endswith('.tgz'):
            # Extract tar.gz
            with tempfile.TemporaryDirectory() as tmpdir:
                tar_path = os.path.join(tmpdir, "archive.tar.gz")
                with open(tar_path, "wb") as f:
                    f.write(content)
                
                with tarfile.open(tar_path, "r:gz") as tar:
                    for member in tar.getmembers():
                        if member.isfile():
                            result["files_extracted"].append({
                                "name": member.name,
                                "size": member.size
                            })
        
        elif filename.endswith('.gz'):
            # Decompress gz
            decompressed = gzip.decompress(content)
            result["files_extracted"].append({
                "name": filename.replace('.gz', ''),
                "size": len(decompressed)
            })
        
        else:
            # Plain log file
            lines = content.decode('utf-8', errors='ignore').split('\n')
            result["files_extracted"].append({
                "name": file.filename,
                "lines": len(lines)
            })
        
        result["status"] = "success"
    
    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
    
    return result

