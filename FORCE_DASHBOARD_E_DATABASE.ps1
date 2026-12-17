$DatabaseFile = "E:\Python project for bot\MEPZDashboard\database.py"

$Patch = @'

# ---------- SERVER FINAL DATABASE OVERRIDE ----------
from pathlib import Path as _MEPZ_Path
import sqlite3 as _MEPZ_sqlite3

MEPZ_SERVER_DB_PATH = _MEPZ_Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")

def get_connection():
    conn = _MEPZ_sqlite3.connect(str(MEPZ_SERVER_DB_PATH), check_same_thread=False)
    conn.row_factory = _MEPZ_sqlite3.Row
    return conn
# ---------- END SERVER FINAL DATABASE OVERRIDE ----------
'@

Add-Content -Path $DatabaseFile -Value $Patch -Encoding UTF8

Write-Host "Dashboard database forced to:"
Write-Host "E:\Python project for bot\NewsExportImport\data\trade_news.db"