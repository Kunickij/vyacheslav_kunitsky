
const token = localStorage.getItem("access_token");

const form = document.getElementById("createTicketForm");
const categorySelect = document.getElementById("category");
const message = document.getElementById("message");

function showMessage(text) {
    message.textContent = text;
}

async function loadCategories() {
    try {
        const response = await fetch("/categories/", {
            headers: {
                Authorization: `Bearer ${token}`
            }
        });

        if (!response.ok) {
            throw new Error("Не удалось загрузить категории");
        }

        const categories = await response.json();

        categorySelect.innerHTML = `
            <option value="">Выберите категорию</option>
        `;

        categories.forEach(category => {
            const option = document.createElement("option");
            option.value = category.id;
            option.textContent = category.name;
            categorySelect.appendChild(option);
        });

    } catch (error) {
        showMessage(error.message);
    }
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const title = document.getElementById("title").value.trim();
    const description = document.getElementById("description").value.trim();
    const categoryId = Number(categorySelect.value);

    if (!title || !description || !categoryId) {
        showMessage("Заполните все поля");
        return;
    }

    try {
        const response = await fetch("/tickets/", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`
            },
            body: JSON.stringify({
                title: title,
                description: description,
                category_id: categoryId
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Не удалось создать заявку");
        }

        showMessage("Заявка успешно создана!");

        form.reset();

        setTimeout(() => {
            window.location.href = "/tickets-page";
        }, 1000);

    } catch (error) {
        showMessage(error.message);
    }
});

if (!token) {
    window.location.href = "/login-page";
} else {
    loadCategories();
}
