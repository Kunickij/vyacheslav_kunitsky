
from dotenv import load_dotenv

load_dotenv()
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.routers.auth import router as auth_router
from app.routers.categories import router as categories_router
from app.routers.tickets import router as tickets_router


BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="Система поддержки заявок",
    description="Сервис для создания и обработки заявок пользователей",
    version="1.0.0",
)

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static",
)

templates = Jinja2Templates(directory=BASE_DIR / "templates")


app.include_router(auth_router)
app.include_router(categories_router)
app.include_router(tickets_router)


@app.get("/")
def read_root():
    return {"message": "Сервис поддержки заявок работает!"}


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/login-page")
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={},
    )


@app.get("/tickets-page")
def tickets_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="tickets.html",
        context={},
    )


@app.get("/create-ticket-page")
def create_ticket_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="create_ticket.html",
        context={},
    )


@app.get("/tickets-page/{ticket_id}")
def ticket_detail_page(ticket_id: int, request: Request):
    return templates.TemplateResponse(
        request=request,
        name="ticket_detail.html",
        context={"ticket_id": ticket_id},
    )


@app.get("/summary-page")
def summary_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="summary.html",
        context={},
    )
