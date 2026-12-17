
const token = localStorage.getItem("access_token");

const summaryContent = document.getElementById("summaryContent");

function escapeHtml(value) {
    const div = document.createElement("div");
    div.textContent = value ?? "";
    return div.innerHTML;
}

async function loadSummary() {
    if (!token) {
        window.location.href = "/login-page";
        return;
    }

    try {
        const response = await fetch("/tickets/summary/categories", {
            headers: {
                Authorization: `Bearer ${token}`
            }
        });

        if (response.status === 403) {
            summaryContent.textContent =
                "У вас нет прав для просмотра сводки.";
            return;
        }

        if (!response.ok) {
            throw new Error("Не удалось загрузить статистику.");
        }

        const categories = await response.json();

        if (categories.length === 0) {
            summaryContent.textContent = "Данные пока отсутствуют.";
            return;
        }

        const rows = categories.map(category => `
            <tr>
                <td>${escapeHtml(category.category_name)}</td>
                <td>${category.open_tickets_count}</td>
                <td>${category.overdue_tickets_count}</td>
                <td>${Number(category.overdue_percentage).toFixed(2)}%</td>
            </tr>
        `).join("");

        summaryContent.innerHTML = `
            <table>
                <thead>
                    <tr>
                        <th>Категория</th>
                        <th>Открытые заявки</th>
                        <th>Нарушения норматива</th>
                        <th>Доля нарушений</th>
                    </tr>
                </thead>
                <tbody>
                    ${rows}
                </tbody>
            </table>
        `;

    } catch (error) {
        summaryContent.textContent = error.message;
    }
}

loadSummary();
    