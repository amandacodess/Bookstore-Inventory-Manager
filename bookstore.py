from fastapi import FastAPI, HTTPException, Path, Query, Request, Form, File, UploadFile, Cookie, status, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import Optional, List
import os

app = FastAPI()

async def verify_session(session_token: Optional[str] = Cookie(None)):
    if not session_token or session_token != "secure_admin_token_xyz":
        # For an API, we raise an unauthorized exception.
        # For a webpage UI, you could raise a custom exception or redirect.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated or invalid session token"
        )
    return session_token

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# -----------------------------
# RESPONSE MODEL
# -----------------------------
class Author(BaseModel):
    name: str
    bio: Optional[str] = "No bio available."
    nationality: Optional[str] = "Unknown"

class Book(BaseModel):
    title: str
    author: str
    pages: int
    available: bool = True

class BookResponse(BaseModel):
    id: int
    title: str
    author: str
    pages: int
    available: bool
    cover_url: Optional[str] = None

class User(BaseModel):
    username: str
    password: str

# -----------------------------
# MOCK DATABASE
# -----------------------------
books_db = {
    1: {
        "title": "The Hobbit", 
        "author": {
            "name": "J.R.R. Tolkien", 
            "bio": "English writer, poet, philologist, and academic.", 
            "nationality": "British"
        }, 
        "pages": 310, 
        "available": True, 
        "cover_url": None
    },
    2: {
        "title": "Neuromancer", 
        "author": {
            "name": "William Gibson", 
            "bio": "American-Canadian speculative fiction writer who coined 'cyberspace'.", 
            "nationality": "American"
        }, 
        "pages": 271, 
        "available": False, 
        "cover_url": None
    },
    3: {
        "title": "Harry Potter and the Half Blood Prince", 
        "author": {
            "name": "J.K. Rowling", 
            "bio": "British author and philanthropist.", 
            "nationality": "British"
        }, 
        "pages": 450, 
        "available": True, 
        "cover_url": None
    },
    4: {
        "title": "Call Me By Your Name", 
        "author": {
            "name": "André Aciman", 
            "bio": "American writer, memoirist, and scholar of prose fiction.", 
            "nationality": "Italian-American"
        }, 
        "pages": 300, 
        "available": True, 
        "cover_url": None
    },
    5: {
        "title": "My Policeman", 
        "author": {
            "name": "Bethan Roberts", 
            "bio": "English novelist and short story writer.", 
            "nationality": "British"
        }, 
        "pages": 350, 
        "available": True, 
        "cover_url": None
    }
}
# =====================================================
# LOGIN  & LOGOUT PAGE
# =====================================================
@app.get("/logout")
async def logout():
    redirect = RedirectResponse(url="/login", status_code=303)
    redirect.delete_cookie(key="session_token")
    return redirect

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html"
    )

# =====================================================
# LOGIN HANDLER (FIXED)
# =====================================================
@app.post("/login")
async def login(username: str = Form(...), password: str = Form(...)):
    if username == "admin" and password == "1234":
        redirect = RedirectResponse(url="/index", status_code=303)
        redirect.set_cookie(
            key="session_token", 
            value="secure_admin_token_xyz",
            httponly=True,
            max_age=1800,
            samesite="lax"
        )
        return redirect
    return HTMLResponse("Invalid credentials", status_code=401)

# =====================================================
# INDEX PAGE
# =====================================================
@app.get("/index", response_class=HTMLResponse)
async def index(
    request: Request, 
    session_token: Optional[str] = Cookie(None)  # FastAPI automatically looks for a cookie with this name
):
    # Check if the cookie exists and is valid
    if not session_token or session_token != "secure_admin_token_xyz":
        return RedirectResponse(url="/login", status_code=303)

    return templates.TemplateResponse(
        request=request, 
        name="index.html", 
        context={"books": books_db}
    )

# Create an uploads folder path
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

@app.post("/books/{book_id}/upload-cover")
async def upload_book_cover(book_id: int, file: UploadFile = File(...)):
    # 1. Check if the book exists
    if book_id not in books_db:
        raise HTTPException(status_code=404, detail="Book not found")
        
    # 2. Validate file extension
    _, ext = os.path.splitext(file.filename.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Invalid image type.")
    
    # 3. Create a unique filename based on the book ID
    filename = f"book_{book_id}{ext}"
    file_location = os.path.join(UPLOAD_DIR, filename)
    
    # 4. Save file to disk
    with open(file_location, "wb") as buffer:
        buffer.write(await file.read())
        
    # 5. Update the path in your database pointing to the static folder
    books_db[book_id]["cover_url"] = f"/static/covers/{filename}"
    
    # 6. Redirect back to the main index page to show the changes
    return RedirectResponse(url="/index", status_code=303)

# =====================================================
# BOOK REST API
# =====================================================
@app.get("/books")
def get_books(
    author: Optional[str] = Query(
        None,
        min_length=3,
        max_length=50
    )
):
    if not author:
        return books_db

    return {
        book_id: book
        for book_id, book in books_db.items()
        if author.lower() in book["author"].lower()
    }


@app.get("/books/{book_id}")
def get_book(book_id: int = Path(..., gt=0)):
    if book_id not in books_db:
        raise HTTPException(status_code=404, detail="Book not found")
    return books_db[book_id]


@app.post("/books", status_code=201, response_model=BookResponse)
def create_book(book: Book):
    new_id = max(books_db.keys(), default=0) + 1
    books_db[new_id] = book.model_dump()
    books_db[new_id]["cover_url"] = None 
    return {"id": new_id, **books_db[new_id]}


@app.put("/books/{book_id}")
def update_book(book_id: int, updated_book: Book):
    if book_id not in books_db:
        raise HTTPException(status_code=404, detail="Book not found")

    books_db[book_id] = updated_book.model_dump()
    return {"message": "Book updated successfully", "book": books_db[book_id]}


@app.delete("/books/{book_id}", dependencies=[Depends(verify_session)])
def delete_book(book_id: int):
    if book_id not in books_db:
        raise HTTPException(status_code=404, detail="Book not found")

    deleted = books_db.pop(book_id)
    return {"message": "Book deleted successfully", "book": deleted}