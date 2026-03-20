from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
import psycopg2
import psycopg2.extras
import os
from datetime import datetime

app = FastAPI(title="Simple Library System")

DB_URL = os.getenv("DATABASE_URL", "postgresql://library:library123@db:5432/librarydb")


def get_conn():
    return psycopg2.connect(DB_URL)


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id SERIAL PRIMARY KEY,
            title VARCHAR(255) NOT NULL,
            author VARCHAR(255) NOT NULL,
            isbn VARCHAR(50),
            total_copies INT NOT NULL DEFAULT 1,
            available_copies INT NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT NOW()
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS borrow_records (
            id SERIAL PRIMARY KEY,
            book_id INT NOT NULL REFERENCES books(id),
            borrower_name VARCHAR(100) NOT NULL,
            borrow_date TIMESTAMP DEFAULT NOW(),
            return_date TIMESTAMP
        )
    """)
    conn.commit()
    cur.close()
    conn.close()


@app.on_event("startup")
def startup():
    import time
    for _ in range(10):
        try:
            init_db()
            return
        except Exception:
            time.sleep(2)


# ── Models ────────────────────────────────────────────────────────────────────

class BookCreate(BaseModel):
    title: str
    author: str
    isbn: Optional[str] = None
    total_copies: int = 1


class BorrowRequest(BaseModel):
    book_id: int
    borrower_name: str


# ── Books ─────────────────────────────────────────────────────────────────────

@app.get("/api/books")
def list_books():
    conn = get_conn()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM books ORDER BY created_at DESC")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


@app.post("/api/books", status_code=201)
def add_book(book: BookCreate):
    if book.total_copies < 1:
        raise HTTPException(400, "數量至少為 1")
    conn = get_conn()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute(
        "INSERT INTO books (title, author, isbn, total_copies, available_copies) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING *",
        (book.title, book.author, book.isbn, book.total_copies, book.total_copies)
    )
    row = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()
    return row


@app.delete("/api/books/{book_id}")
def delete_book(book_id: int):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT available_copies, total_copies FROM books WHERE id = %s", (book_id,))
    book = cur.fetchone()
    if not book:
        raise HTTPException(404, "書籍不存在")
    if book[0] != book[1]:
        raise HTTPException(400, "有未歸還的借閱記錄，無法刪除")
    cur.execute("DELETE FROM borrow_records WHERE book_id = %s", (book_id,))
    cur.execute("DELETE FROM books WHERE id = %s", (book_id,))
    conn.commit()
    cur.close()
    conn.close()
    return {"message": "刪除成功"}


# ── Borrow / Return ───────────────────────────────────────────────────────────

@app.post("/api/borrow", status_code=201)
def borrow_book(req: BorrowRequest):
    conn = get_conn()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM books WHERE id = %s FOR UPDATE", (req.book_id,))
    book = cur.fetchone()
    if not book:
        raise HTTPException(404, "書籍不存在")
    if book["available_copies"] < 1:
        raise HTTPException(400, "目前無可借庫存")
    cur.execute("UPDATE books SET available_copies = available_copies - 1 WHERE id = %s", (req.book_id,))
    cur.execute(
        "INSERT INTO borrow_records (book_id, borrower_name) VALUES (%s, %s) RETURNING *",
        (req.book_id, req.borrower_name)
    )
    record = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()
    return record


@app.post("/api/return/{record_id}")
def return_book(record_id: int):
    conn = get_conn()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM borrow_records WHERE id = %s", (record_id,))
    record = cur.fetchone()
    if not record:
        raise HTTPException(404, "借閱記錄不存在")
    if record["return_date"] is not None:
        raise HTTPException(400, "該書已歸還")
    cur.execute(
        "UPDATE borrow_records SET return_date = NOW() WHERE id = %s",
        (record_id,)
    )
    cur.execute(
        "UPDATE books SET available_copies = available_copies + 1 WHERE id = %s",
        (record["book_id"],)
    )
    conn.commit()
    cur.close()
    conn.close()
    return {"message": "還書成功"}


@app.get("/api/borrows")
def list_borrows(active_only: bool = False):
    conn = get_conn()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    if active_only:
        cur.execute("""
            SELECT r.*, b.title, b.author
            FROM borrow_records r JOIN books b ON r.book_id = b.id
            WHERE r.return_date IS NULL
            ORDER BY r.borrow_date DESC
        """)
    else:
        cur.execute("""
            SELECT r.*, b.title, b.author
            FROM borrow_records r JOIN books b ON r.book_id = b.id
            ORDER BY r.borrow_date DESC
        """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


# ── Static frontend ───────────────────────────────────────────────────────────

app.mount("/static", StaticFiles(directory="/app/static"), name="static")

@app.get("/")
def index():
    return FileResponse("/app/static/index.html")
