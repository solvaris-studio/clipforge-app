# entrypoints/web/request_body.py
#
# 29.12.2026: גוף JSON של בקשה, ותשובות לשגיאות שאף route לא תפס. קודם גוף שבור, או מערך במקום אובייקט, הפיל את ה-route
# ב-500 בלי הסבר (כ-50 מקומות), והדף הציג "Internal Server Error".
import json
import re
import sqlite3
import traceback
from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

BAD_REQUEST = "הבקשה לא תקינה."
TOO_BIG = "המספר שנשלח גדול מדי."
DB_BUSY = "מסד הנתונים תפוס כרגע. נסה שוב בעוד רגע."
DB_DAMAGED = "מסד הנתונים פגום. סגור את ClipForge והפעל אותו מחדש - הוא יתוקן מהגיבוי האחרון."
SERVER_ERROR = "משהו השתבש בשרת. הפרטים נשמרו ביומן."
_SURROGATE = re.compile(rb"\\u[dD][89a-fA-F]")


class BadBody(ValueError):
    """יורש מ-ValueError: route שעוטף את הקריאה בעצמו ממשיך להחזיר את ההודעה שלו."""


async def read_json(request: Request) -> Dict[str, Any]:
    """האובייקט שנשלח. BadBody (400) כשזה לא JSON, לא אובייקט, או כולל חצי תו שאי אפשר לשמור בקובץ."""
    body = await request.body()
    try:
        value = json.loads(body)
        if _SURROGATE.search(body):
            json.dumps(value, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError) as e:
        raise BadBody(BAD_REQUEST) from e
    if not isinstance(value, dict):
        raise BadBody(BAD_REQUEST)
    return value


def _answer(message: str, status: int) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


def _log(request: Request, error: Exception) -> None:
    print(f"[web_app] שגיאה ב-{request.method} {request.url.path}:\n" + "".join(traceback.format_exception(error)), flush=True)


def _bad_body(_request: Request, _error: Exception) -> JSONResponse:
    return _answer(BAD_REQUEST, 400)


def _too_big(_request: Request, _error: Exception) -> JSONResponse:
    return _answer(TOO_BIG, 400)


def _database(request: Request, error: Exception) -> JSONResponse:
    _log(request, error)
    if isinstance(error, sqlite3.OperationalError):
        return _answer(DB_BUSY if "locked" in str(error) or "busy" in str(error) else SERVER_ERROR, 500)
    damaged = type(error) is sqlite3.DatabaseError   # תתי-סוגים (IntegrityError וכו') הם באג, לא קובץ פגום
    return _answer(DB_DAMAGED if damaged else SERVER_ERROR, 500)


def _unexpected(_request: Request, _error: Exception) -> JSONResponse:
    return _answer(SERVER_ERROR, 500)   # Starlette מעלה את השגיאה גם אחרי התשובה, ו-uvicorn כותב אותה ליומן


def install(app: FastAPI) -> None:
    app.add_exception_handler(BadBody, _bad_body)
    app.add_exception_handler(OverflowError, _too_big)
    app.add_exception_handler(sqlite3.DatabaseError, _database)
    app.add_exception_handler(Exception, _unexpected)
