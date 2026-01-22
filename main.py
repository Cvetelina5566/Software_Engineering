from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
import os
from pathlib import Path
from datetime import datetime
from abc import ABC, abstractmethod

app = FastAPI(title="File Storage API", version="1.0.0")

# Directory where files will be stored
STORAGE_DIR = Path("storage")
STORAGE_DIR.mkdir(exist_ok=True)

# Strategy pattern for file storage
class StorageStrategy(ABC):
    @abstractmethod
    def save(self, filename: str, content: bytes):
        pass

    @abstractmethod
    def list_files(self):
        pass

    @abstractmethod
    def get_file(self,filename: str):
        pass

class LocalStorageStrategy(StorageStrategy):
    def save(self, filename:str, content: bytes):
        filename=os.path.basename(filename)
        if not filename or filename in (".", ".."):
            raise ValueError("Invalid filename")
        path=STORAGE_DIR / filename
        with open(path,"wb") as f:
            f.write(content)
        return filename
    
    def list_files(self):
        return [f.name for f in STORAGE_DIR.iterdir() if f.is_file()]

    def get_file(self, filename: str):
        path = STORAGE_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"File '{filename}' not found")
        return path
    
storage=LocalStorageStrategy()

# Counter for files stored (initialize with existing files count)
def get_files():
    return [f for f in STORAGE_DIR.iterdir() if f.is_file()]

def get_file_count():
    return len([f for f in STORAGE_DIR.iterdir() if f.is_file()])

files_stored_counter = get_file_count()


@app.get("/")
async def root():
    return {
        "message": "File Storage API",
        "endpoints": [
            "GET /files/{filename}",
            "POST /files",
            "GET /files",
            "GET /health",
            "GET /metrics"
        ]
    }


@app.get("/files/{filename}")
async def get_file(filename: str):
    """
    Retrieve a file by filename.
    
    Args:
        filename: Name of the file to retrieve
        
    Returns:
        FileResponse with the requested file
        
    Raises:
        HTTPException: If file is not found
    """
    try:
        file_path = storage.get_file(filename)
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type="application/octet-stream"
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"File '{filename}' not found")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid filename")
    file_path = STORAGE_DIR / filename
    
    # Security check: prevent directory traversal
    if not file_path.resolve().is_relative_to(STORAGE_DIR.resolve()):
        raise HTTPException(status_code=400, detail="Invalid filename")
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"File '{filename}' not found")
    
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="application/octet-stream"
    )


@app.post("/files")
async def store_file(file: UploadFile = File(...)):
    """
    Store a file locally on the filesystem.
    
    Args:
        file: The file to upload
        
    Returns:
        JSON response with file information
        
    Raises:
        HTTPException: If file storage fails
    """
    """
    Store a file locally using the selected storage strategy.
    """
    try:
        content = await file.read()
        filename = storage.save(file.filename, content)
        return {
            "message": "File stored successfully",
            "filename": filename,
            "size": len(content),
            "content_type": file.content_type
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to store file: {str(e)}")



@app.get("/files")
async def list_files():
    """
    List all stored files.
    
    Returns:
        JSON response with list of filenames
    """
    files = storage.list_files()
    return {"files": files, "count": len(files)}


@app.get("/health")
async def health_check():
    """
    Health check endpoint.
    
    Returns:
        JSON response indicating server health status
    """
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "File Storage API"
    }


@app.get("/metrics")
async def metrics():
    """
    Metrics endpoint providing server statistics.
    
    Returns:
        JSON response with various metrics
    """
    files = storage.list_files()
    total_size = sum((STORAGE_DIR / f).stat().st_size for f in files)
    return {
        "files_stored_total": len(files),
        "files_current": len(files),
        "total_storage_bytes": total_size,
        "total_storage_mb": round(total_size / (1024 * 1024), 2),
        "timestamp": datetime.utcnow().isoformat()
        }