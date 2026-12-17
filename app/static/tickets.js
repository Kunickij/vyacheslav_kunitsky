
const API_URL = "";

let currentPage = 1;
const pageSize = 10;
let totalLoaded = 0;

const ticketsTableBody = document.getElementById("ticketsTableBody");
const statusFilter = document.getElementById("statusFilter");
const categoryFilter = document.getElementById("categoryFilter");
const message = document.getElementById("message");
const pageInfo = document.getElementById("pageInfo");

function getToken() {
    return localStorage.getItem("access_token");
}

function showMessage(text) {
    message.textContent = text;
}

function statusName(status) {
    const statuses = {
        new: "Новая",
        in_progress: "В работе",
        closed: "Закрыта"
    };

    return statuses[status] || status;
}

// Защита от вставки HTML-кода
function escapeHtml(value) {
    const div = document.createElement("div");
    div.textContent = value ?? "";
    return div.innerHTML;
}

// Загрузка категорий
async function loadCategories() {
    try {
        const response = await fetch(`${API_URL}/categories/`, {
            headers: {
                Authorization: `Bearer ${getToken()}`
            }
        });

        if (!response.ok) {
            throw new Error("Не удалось загрузить категории");
        }

        const categories = await response.json();

        categories.forEach(category => {
            const option = document.createElement("option");
            option.value = category.id;
            option.textContent = category.name;
            categoryFilter.appendChild(option);
        });

    } catch (error) {
        showMessage(error.message);
    }
}

// Загрузка заявок
async function loadTickets() {
    showMessage("");

    ticketsTableBody.innerHTML = `
        <tr><td colspan="6">Загрузка...</td></tr>
    `;

    const params = new URLSearchParams({
        page: currentPage,
        page_size: pageSize
    });

    if (statusFilter.value) {
        params.append("status", statusFilter.value);
    }

    if (categoryFilter.value) {
        params.append("category_id", categoryFilter.value);
    }

    try {
        const response = await fetch(
            `${API_URL}/tickets/?${params.toString()}`,
            {
                headers: {
                    Authorization: `Bearer ${getToken()}`
                }
            }
        );

        if (response.status === 401) {
            throw new Error("Необходимо войти в систему");
        }

        if (!response.ok) {
            throw new Error("Не удалось загрузить заявки");
        }

        const tickets = await response.json();

        totalLoaded = tickets.length;
        ticketsTableBody.innerHTML = "";

        if (tickets.length === 0) {
            ticketsTableBody.innerHTML = `
                <tr>
                    <td colspan="6">Заявки не найдены</td>
                </tr>
            `;
        }

        tickets.forEach(ticket => {
            const row = document.createElement("tr");

            const createdAt = new Date(ticket.created_at)
                .toLocaleString("ru-RU");

            const category =
                ticket.category?.name ||
                categoryFilter.querySelector(
                    `option[value="${ticket.category_id}"]`
                )?.textContent ||
                "Неизвестная категория";

            row.innerHTML = `
                <td>${ticket.id}</td>
                <td>${escapeHtml(ticket.title)}</td>
                <td>${escapeHtml(category)}</td>
                <td>${statusName(ticket.status)}</td>
                <td>${createdAt}</td>
                <td>
                    <button class="button" data-ticket-id="${ticket.id}">
                        Открыть
                    </button>
                </td>
            `;

            row.querySelector("button").addEventListener("click", () => {
                openTicket(ticket.id);
            });

            ticketsTableBody.appendChild(row);
        });

        pageInfo.textContent = `Страница ${currentPage}`;

        document.getElementById("prevPageButton").disabled =
            currentPage === 1;

        document.getElementById("nextPageButton").disabled =
            tickets.length < pageSize;

    } catch (error) {
        showMessage(error.message);
        ticketsTableBody.innerHTML = "";
    }
}

// Переход к карточке заявки
function openTicket(ticketId) {
    window.location.href = `/tickets-page/${ticketId}`;
}

// Применение фильтров
document.getElementById("applyFiltersButton")
    .addEventListener("click", () => {
        currentPage = 1;
        loadTickets();
    });

// Предыдущая страница
document.getElementById("prevPageButton")
    .addEventListener("click", () => {
        if (currentPage > 1) {
            currentPage--;
            loadTickets();
        }
    });

// Следующая страница
document.getElementById("nextPageButton")
    .addEventListener("click", () => {
        if (totalLoaded === pageSize) {
            currentPage++;
            loadTickets();
        }
    });

// Выход из системы
document.getElementById("logoutButton")
    .addEventListener("click", () => {
        localStorage.removeItem("access_token");
        window.location.href = "/login-page";
    });

// Создание заявки
document.getElementById("createTicketButton")
    .addEventListener("click", () => {
        window.location.href = "/create-ticket-page";
    });

// Запуск страницы
if (!getToken()) {
    showMessage("Необходимо войти в систему");
} else {
    loadCategories().then(() => {
        loadTickets();
    });
}