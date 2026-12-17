
const token = localStorage.getItem("access_token");

const ticketDetails = document.getElementById("ticketDetails");
const commentsList = document.getElementById("commentsList");
const commentForm = document.getElementById("commentForm");
const commentText = document.getElementById("commentText");
const backButton = document.getElementById("backButton");
const statusControls = document.getElementById("statusControls");

// Получаем номер заявки из адреса страницы
const ticketId = window.location.pathname.split("/").pop();

// Защита от вставки HTML-кода
function escapeHtml(value) {
    const div = document.createElement("div");
    div.textContent = value ?? "";
    return div.innerHTML;
}

// Получение информации о текущем пользователе
async function loadCurrentUser() {
    const response = await fetch("/auth/me", {
        headers: {
            Authorization: `Bearer ${token}`
        }
    });

    if (!response.ok) {
        throw new Error("Не удалось определить пользователя");
    }

    return await response.json();
}

// Загрузка времени первой реакции сотрудника
async function loadResponseTime() {
    const response = await fetch(
        `/tickets/${ticketId}/response-time`,
        {
            headers: {
                Authorization: `Bearer ${token}`
            }
        }
    );

    if (!response.ok) {
        throw new Error("Не удалось загрузить время реакции");
    }

    return await response.json();
}

// Отображение управления статусом для администратора
function renderStatusControls(currentUser, currentStatus) {
    if (currentUser.role !== "admin") {
        statusControls.innerHTML = "";
        return;
    }

    statusControls.innerHTML = `
        <h3>Изменить статус заявки</h3>

        <select id="statusSelect">
            <option value="new" ${currentStatus === "new" ? "selected" : ""}>
                Новая
            </option>

            <option value="in_progress" ${currentStatus === "in_progress" ? "selected" : ""}>
                В работе
            </option>

            <option value="closed" ${currentStatus === "closed" ? "selected" : ""}>
                Закрыта
            </option>
        </select>

        <button id="saveStatusButton" class="button">
            Сохранить статус
        </button>
    `;

    const statusSelect = document.getElementById("statusSelect");
    const saveStatusButton = document.getElementById("saveStatusButton");

    saveStatusButton.addEventListener("click", async () => {
        try {
            const response = await fetch(
                `/tickets/${ticketId}/status`,
                {
                    method: "PATCH",
                    headers: {
                        "Content-Type": "application/json",
                        Authorization: `Bearer ${token}`
                    },
                    body: JSON.stringify({
                        status: statusSelect.value
                    })
                }
            );

            if (!response.ok) {
                throw new Error("Не удалось изменить статус заявки");
            }

            alert("Статус заявки успешно изменён!");

            await loadTicket(currentUser);

        } catch (error) {
            alert(error.message);
        }
    });
}

// Загрузка информации о заявке
async function loadTicket(currentUser) {
    try {
        const response = await fetch(`/tickets/${ticketId}`, {
            headers: {
                Authorization: `Bearer ${token}`
            }
        });

        if (!response.ok) {
            throw new Error("Не удалось загрузить заявку");
        }

        const ticket = await response.json();

        // Получаем время реакции
        const responseTime = await loadResponseTime();

        let responseTimeHtml;

        if (responseTime.response_time_minutes === null) {
            responseTimeHtml = `
                <p><strong>Время первой реакции:</strong> Ожидается ответ сотрудника</p>
            `;
        } else {
            const resultText = responseTime.within_limit
                ? "В нормативе"
                : "Норматив нарушен";

            responseTimeHtml = `
                <p><strong>Время первой реакции:</strong>
                    ${responseTime.response_time_minutes.toFixed(2)} мин.
                </p>
                <p><strong>Результат:</strong> ${resultText}</p>
            `;
        }

        ticketDetails.innerHTML = `
            <h2>${escapeHtml(ticket.title)}</h2>

            <p><strong>Номер:</strong> ${ticket.id}</p>

            <p><strong>Категория:</strong>
                ${escapeHtml(ticket.category?.name || "Неизвестная категория")}
            </p>

            <p><strong>Норматив реакции:</strong>
                ${ticket.category?.response_time_limit ?? "Не указан"} мин.
            </p>

            ${responseTimeHtml}

            <p><strong>Статус:</strong>
                ${escapeHtml(ticket.status)}
            </p>

            <p><strong>Описание:</strong></p>
            <p>${escapeHtml(ticket.description)}</p>

            <p><strong>Дата создания:</strong>
                ${new Date(ticket.created_at).toLocaleString("ru-RU")}
            </p>
        `;

        renderStatusControls(currentUser, ticket.status);

    } catch (error) {
        ticketDetails.textContent = error.message;
    }
}

// Загрузка комментариев
async function loadComments() {
    try {
        const response = await fetch(
            `/tickets/${ticketId}/comments`,
            {
                headers: {
                    Authorization: `Bearer ${token}`
                }
            }
        );

        if (!response.ok) {
            throw new Error("Не удалось загрузить комментарии");
        }

        const comments = await response.json();

        commentsList.innerHTML = "";

        if (comments.length === 0) {
            commentsList.textContent = "Комментариев пока нет.";
            return;
        }

        comments.forEach(comment => {
            const item = document.createElement("div");

            item.innerHTML = `
                <p>${escapeHtml(comment.content)}</p>

                <small>
                    ${new Date(comment.created_at).toLocaleString("ru-RU")}
                </small>

                <hr>
            `;

            commentsList.appendChild(item);
        });

    } catch (error) {
        commentsList.textContent = error.message;
    }
}

// Отправка нового комментария
commentForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const content = commentText.value.trim();

    if (!content) {
        return;
    }

    try {
        const response = await fetch(
            `/tickets/${ticketId}/comments`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`
                },
                body: JSON.stringify({ content })
            }
        );

        if (!response.ok) {
            throw new Error("Не удалось отправить комментарий");
        }

        commentForm.reset();

        await loadComments();

        // Обновляем время реакции после нового комментария
        const currentUser = await loadCurrentUser();
        await loadTicket(currentUser);

    } catch (error) {
        alert(error.message);
    }
});

// Возврат к списку заявок
backButton.addEventListener("click", () => {
    window.location.href = "/tickets-page";
});

// Запуск страницы
async function initPage() {
    if (!token) {
        window.location.href = "/login-page";
        return;
    }

    try {
        const currentUser = await loadCurrentUser();

        console.log("Текущий пользователь:", currentUser);

        await loadTicket(currentUser);
        await loadComments();

    } catch (error) {
        alert(error.message);
        window.location.href = "/login-page";
    }
}

initPage();
