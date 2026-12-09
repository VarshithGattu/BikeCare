/* BikeCare Frontend JavaScript */

(function () {
    "use strict";

    // -----------------------------------------------------------------------
    // Shared Utilities
    // -----------------------------------------------------------------------

    function escapeHtml(value) {
        if (value === null || value === undefined) return "";
        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function formatCurrency(amount) {
        const num = Number(amount || 0);
        return "₹" + num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    function formatOdometer(km) {
        return Number(km || 0).toLocaleString("en-IN") + " km";
    }

    function getTodayISO() {
        return new Date().toISOString().split("T")[0];
    }

    function showAlert(message, type = "success") {
        const box = document.getElementById("alert-box");
        if (!box) return;
        box.className = `alert show alert-${type}`;
        box.innerHTML = `<span>${escapeHtml(message)}</span>`;
        window.scrollTo({ top: 0, behavior: "smooth" });
        if (type === "success") {
            setTimeout(() => {
                box.classList.remove("show");
            }, 4500);
        }
    }

    async function apiFetch(url, options = {}) {
        const response = await fetch(url, {
            headers: { "Content-Type": "application/json" },
            ...options,
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(data.error || `Request failed (${response.status})`);
        }
        return data;
    }

    function renderReminderBadge(status, daysRemaining) {
        if (status === "overdue") {
            const days = Math.abs(daysRemaining);
            return `<span class="badge badge-overdue">Overdue (${days}d)</span>`;
        }
        if (status === "due_soon") {
            if (daysRemaining === 0) {
                return `<span class="badge badge-due-soon">Due Today</span>`;
            }
            return `<span class="badge badge-due-soon">Due in ${daysRemaining}d</span>`;
        }
        return `<span class="badge badge-upcoming">In ${daysRemaining}d</span>`;
    }

    // -----------------------------------------------------------------------
    // Dashboard Page
    // -----------------------------------------------------------------------

    async function initDashboard() {
        const seedBtn = document.getElementById("seed-btn");
        if (seedBtn) {
            seedBtn.addEventListener("click", async () => {
                try {
                    const res = await apiFetch("/api/seed", { method: "POST" });
                    showAlert(res.message || "Sample data loaded.");
                    await loadDashboard();
                } catch (err) {
                    showAlert(err.message, "error");
                }
            });
        }
        await loadDashboard();
    }

    async function loadDashboard() {
        try {
            const data = await apiFetch("/api/dashboard");

            document.getElementById("stat-bikes").textContent = data.total_motorcycles;
            document.getElementById("stat-records").textContent = data.total_maintenance_records;
            document.getElementById("stat-expenses").textContent = formatCurrency(data.total_expenses);
            document.getElementById("stat-upcoming").textContent = data.upcoming_count;
            document.getElementById("stat-overdue").textContent = data.overdue_count;

            const dueSoonNote = document.getElementById("stat-due-soon-note");
            if (dueSoonNote) {
                dueSoonNote.textContent = `${data.due_soon_count} due within 14 days`;
            }

            const overdueNote = document.getElementById("stat-overdue-note");
            if (data.overdue_count > 0) {
                overdueNote.textContent = "Action needed immediately";
                overdueNote.classList.add("text-danger");
            } else {
                overdueNote.textContent = "All schedules on track";
                overdueNote.classList.remove("text-danger");
            }

            const seedBtn = document.getElementById("seed-btn");
            if (seedBtn) {
                seedBtn.style.display = data.total_motorcycles === 0 ? "inline-flex" : "none";
            }

            // Reminders table
            const remindersTbody = document.getElementById("reminders-tbody");
            if (!data.reminders.length) {
                remindersTbody.innerHTML = `
                    <tr><td colspan="4" class="muted">No upcoming service reminders set.</td></tr>
                `;
            } else {
                remindersTbody.innerHTML = data.reminders
                    .map((r) => `
                        <tr class="${r.status === "overdue" ? "row-overdue" : ""}">
                            <td>
                                <strong>${escapeHtml(r.motorcycle_label)}</strong><br>
                                <span class="muted">${escapeHtml(r.registration_number)}</span>
                            </td>
                            <td>${escapeHtml(r.service_type)}</td>
                            <td>${escapeHtml(r.next_service_date)}</td>
                            <td>${renderReminderBadge(r.status, r.days_remaining)}</td>
                        </tr>
                    `)
                    .join("");
            }

            // Expenses by motorcycle
            const expList = document.getElementById("bike-expenses-list");
            if (!data.expenses_by_bike.length) {
                expList.innerHTML = `<p class="muted">No motorcycles registered yet. <a href="/bikes">Add a bike</a>.</p>`;
            } else {
                expList.innerHTML = data.expenses_by_bike
                    .map((b) => `
                        <div class="expense-item">
                            <div>
                                <div class="expense-item-name">${escapeHtml(b.name)}</div>
                                <div class="expense-item-sub">${escapeHtml(b.registration_number)} · ${b.service_count} service(s)${b.next_service_date ? " · Next: " + escapeHtml(b.next_service_date) : ""}</div>
                            </div>
                            <div class="expense-item-amount">${formatCurrency(b.total_expense)}</div>
                        </div>
                    `)
                    .join("");
            }

            // Recent services table
            const recentTbody = document.getElementById("recent-tbody");
            if (!data.recent_services.length) {
                recentTbody.innerHTML = `
                    <tr><td colspan="6" class="muted">No maintenance records logged yet.</td></tr>
                `;
            } else {
                recentTbody.innerHTML = data.recent_services
                    .map((m) => `
                        <tr>
                            <td>${escapeHtml(m.service_date)}</td>
                            <td>${escapeHtml(m.motorcycle_label)}</td>
                            <td>${escapeHtml(m.service_type)}</td>
                            <td>${formatOdometer(m.odometer_reading)}</td>
                            <td>${formatCurrency(m.cost)}</td>
                            <td class="muted">${escapeHtml(m.notes || "-")}</td>
                        </tr>
                    `)
                    .join("");
            }
        } catch (err) {
            showAlert(err.message, "error");
        }
    }

    // -----------------------------------------------------------------------
    // My Bikes Page
    // -----------------------------------------------------------------------

    let cachedBikes = [];

    function initBikesPage() {
        const formPanel = document.getElementById("bike-form-panel");
        const toggleBtn = document.getElementById("toggle-bike-form-btn");
        const cancelBtn = document.getElementById("bike-cancel-btn");
        const bikeForm = document.getElementById("bike-form");

        toggleBtn.addEventListener("click", () => {
            resetBikeForm();
            formPanel.classList.toggle("open");
        });

        cancelBtn.addEventListener("click", () => {
            resetBikeForm();
            formPanel.classList.remove("open");
        });

        bikeForm.addEventListener("submit", handleBikeSubmit);

        const params = new URLSearchParams(window.location.search);
        if (params.get("action") === "add") {
            resetBikeForm();
            formPanel.classList.add("open");
        }

        loadBikes();
    }

    function resetBikeForm() {
        document.getElementById("bike-id").value = "";
        document.getElementById("bike-form").reset();
        document.getElementById("bike-purchase-date").value = getTodayISO();
        document.getElementById("bike-form-title").textContent = "Add New Motorcycle";
        document.getElementById("bike-submit-btn").textContent = "Save Motorcycle";
    }

    async function loadBikes() {
        try {
            cachedBikes = await apiFetch("/api/bikes");
            const tbody = document.getElementById("bikes-tbody");
            const countLabel = document.getElementById("bikes-count-label");
            countLabel.textContent = `${cachedBikes.length} motorcycle(s)`;

            if (!cachedBikes.length) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="9" class="empty-state">
                            <p>No motorcycles registered yet.</p>
                        </td>
                    </tr>
                `;
                return;
            }

            const todayStr = getTodayISO();
            tbody.innerHTML = cachedBikes
                .map((b) => {
                    let nextSvcHtml = `<span class="muted">-</span>`;
                    if (b.next_service_date) {
                        const isOverdue = b.next_service_date < todayStr;
                        nextSvcHtml = isOverdue
                            ? `<span class="badge badge-overdue">${escapeHtml(b.next_service_date)} (Overdue)</span>`
                            : `<span>${escapeHtml(b.next_service_date)}</span>`;
                    }
                    return `
                    <tr>
                        <td><strong>${escapeHtml(b.name)}</strong></td>
                        <td>${escapeHtml(b.brand)} ${escapeHtml(b.model)}</td>
                        <td><span class="badge badge-neutral">${escapeHtml(b.registration_number)}</span></td>
                        <td>${escapeHtml(b.purchase_date)}</td>
                        <td>${formatOdometer(b.current_odometer)}</td>
                        <td>${nextSvcHtml}</td>
                        <td>${b.service_count}</td>
                        <td><strong>${formatCurrency(b.total_expense)}</strong></td>
                        <td>
                            <div class="actions-cell">
                                <a href="/maintenance?action=add&bike_id=${encodeURIComponent(b.id)}" class="btn btn-sm btn-secondary">+ Service</a>
                                <button class="btn btn-sm btn-secondary" data-edit-bike="${escapeHtml(b.id)}">Edit</button>
                                <button class="btn btn-sm btn-danger" data-delete-bike="${escapeHtml(b.id)}">Delete</button>
                            </div>
                        </td>
                    </tr>
                `;
                })
                .join("");

            tbody.querySelectorAll("[data-edit-bike]").forEach((btn) => {
                btn.addEventListener("click", () => startEditBike(btn.dataset.editBike));
            });

            tbody.querySelectorAll("[data-delete-bike]").forEach((btn) => {
                btn.addEventListener("click", () => handleDeleteBike(btn.dataset.deleteBike));
            });
        } catch (err) {
            showAlert(err.message, "error");
        }
    }

    function startEditBike(bikeId) {
        const bike = cachedBikes.find((b) => b.id === bikeId);
        if (!bike) return;

        document.getElementById("bike-id").value = bike.id;
        document.getElementById("bike-name").value = bike.name;
        document.getElementById("bike-brand").value = bike.brand;
        document.getElementById("bike-model").value = bike.model;
        document.getElementById("bike-reg").value = bike.registration_number;
        document.getElementById("bike-purchase-date").value = bike.purchase_date;
        document.getElementById("bike-odometer").value = bike.current_odometer;

        document.getElementById("bike-form-title").textContent = "Edit Motorcycle";
        document.getElementById("bike-submit-btn").textContent = "Update Motorcycle";
        document.getElementById("bike-form-panel").classList.add("open");
        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    async function handleBikeSubmit(e) {
        e.preventDefault();
        const bikeId = document.getElementById("bike-id").value;
        const payload = {
            name: document.getElementById("bike-name").value.trim(),
            brand: document.getElementById("bike-brand").value.trim(),
            model: document.getElementById("bike-model").value.trim(),
            registration_number: document.getElementById("bike-reg").value.trim(),
            purchase_date: document.getElementById("bike-purchase-date").value,
            current_odometer: Number(document.getElementById("bike-odometer").value),
        };

        try {
            if (bikeId) {
                await apiFetch(`/api/bikes/${bikeId}`, {
                    method: "PUT",
                    body: JSON.stringify(payload),
                });
                showAlert("Motorcycle updated successfully.");
            } else {
                await apiFetch("/api/bikes", {
                    method: "POST",
                    body: JSON.stringify(payload),
                });
                showAlert("Motorcycle added successfully.");
            }
            resetBikeForm();
            document.getElementById("bike-form-panel").classList.remove("open");
            await loadBikes();
        } catch (err) {
            showAlert(err.message, "error");
        }
    }

    async function handleDeleteBike(bikeId) {
        const bike = cachedBikes.find((b) => b.id === bikeId);
        const label = bike ? `${bike.name} (${bike.registration_number})` : "this motorcycle";
        if (!confirm(`Delete ${label} and all of its maintenance records?`)) {
            return;
        }
        try {
            await apiFetch(`/api/bikes/${bikeId}`, { method: "DELETE" });
            showAlert("Motorcycle and linked maintenance records deleted.");
            await loadBikes();
        } catch (err) {
            showAlert(err.message, "error");
        }
    }

    // -----------------------------------------------------------------------
    // Maintenance Page
    // -----------------------------------------------------------------------

    let cachedMaintenance = [];

    async function initMaintenancePage() {
        const formPanel = document.getElementById("maint-form-panel");
        const toggleBtn = document.getElementById("toggle-maint-form-btn");
        const cancelBtn = document.getElementById("maint-cancel-btn");
        const maintForm = document.getElementById("maint-form");
        const filterBike = document.getElementById("filter-bike");
        const filterType = document.getElementById("filter-type");
        const clearBtn = document.getElementById("clear-filters-btn");

        toggleBtn.addEventListener("click", () => {
            resetMaintenanceForm();
            formPanel.classList.toggle("open");
        });

        cancelBtn.addEventListener("click", () => {
            resetMaintenanceForm();
            formPanel.classList.remove("open");
        });

        maintForm.addEventListener("submit", handleMaintenanceSubmit);
        filterBike.addEventListener("change", loadMaintenanceRecords);
        filterType.addEventListener("change", loadMaintenanceRecords);
        clearBtn.addEventListener("click", () => {
            filterBike.value = "";
            filterType.value = "";
            loadMaintenanceRecords();
        });

        await populateBikeDropdowns();
        resetMaintenanceForm();

        const params = new URLSearchParams(window.location.search);
        if (params.get("action") === "add") {
            formPanel.classList.add("open");
        }
        const preselectedBike = params.get("bike_id");
        if (preselectedBike) {
            document.getElementById("maint-bike").value = preselectedBike;
        }

        await loadMaintenanceRecords();
    }

    async function populateBikeDropdowns() {
        try {
            const bikes = await apiFetch("/api/bikes");
            const formSelect = document.getElementById("maint-bike");
            const filterSelect = document.getElementById("filter-bike");

            const optionsHtml = bikes
                .map((b) => `<option value="${escapeHtml(b.id)}">${escapeHtml(b.name)} (${escapeHtml(b.registration_number)})</option>`)
                .join("");

            formSelect.innerHTML = `<option value="">Select a motorcycle...</option>` + optionsHtml;
            filterSelect.innerHTML = `<option value="">All Motorcycles</option>` + optionsHtml;
        } catch (err) {
            showAlert(err.message, "error");
        }
    }

    function resetMaintenanceForm() {
        document.getElementById("maint-id").value = "";
        document.getElementById("maint-form").reset();
        document.getElementById("maint-date").value = getTodayISO();
        document.getElementById("maint-form-title").textContent = "Log Maintenance Service";
        document.getElementById("maint-submit-btn").textContent = "Save Service Record";
    }

    async function loadMaintenanceRecords() {
        try {
            const bikeFilter = document.getElementById("filter-bike").value;
            const typeFilter = document.getElementById("filter-type").value;
            const query = new URLSearchParams();
            if (bikeFilter) query.set("motorcycle_id", bikeFilter);
            if (typeFilter) query.set("service_type", typeFilter);

            const qs = query.toString();
            const url = qs ? `/api/maintenance?${qs}` : "/api/maintenance";
            cachedMaintenance = await apiFetch(url);

            const tbody = document.getElementById("maint-tbody");
            const summaryLabel = document.getElementById("maint-summary-label");
            const totalCost = cachedMaintenance.reduce((sum, item) => sum + Number(item.cost || 0), 0);
            summaryLabel.textContent = `${cachedMaintenance.length} record(s) · Total: ${formatCurrency(totalCost)}`;

            if (!cachedMaintenance.length) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="8" class="empty-state">
                            <p>No maintenance records found.</p>
                        </td>
                    </tr>
                `;
                return;
            }

            const todayStr = getTodayISO();
            tbody.innerHTML = cachedMaintenance
                .map((m) => {
                    const isOverdue = m.next_service_date && m.next_service_date < todayStr;
                    let nextDueHtml = `<span class="muted">-</span>`;
                    if (m.next_service_date) {
                        nextDueHtml = isOverdue
                            ? `<span class="badge badge-overdue">${escapeHtml(m.next_service_date)} (Overdue)</span>`
                            : `<span>${escapeHtml(m.next_service_date)}</span>`;
                    }
                    return `
                        <tr class="${isOverdue ? "row-overdue" : ""}">
                            <td>${escapeHtml(m.service_date)}</td>
                            <td>
                                <strong>${escapeHtml(m.motorcycle_label)}</strong><br>
                                <span class="muted">${escapeHtml(m.registration_number)}</span>
                            </td>
                            <td>${escapeHtml(m.service_type)}</td>
                            <td>${formatOdometer(m.odometer_reading)}</td>
                            <td><strong>${formatCurrency(m.cost)}</strong></td>
                            <td>${nextDueHtml}</td>
                            <td class="muted">${escapeHtml(m.notes || "-")}</td>
                            <td>
                                <div class="actions-cell">
                                    <button class="btn btn-sm btn-secondary" data-edit-maint="${escapeHtml(m.id)}">Edit</button>
                                    <button class="btn btn-sm btn-danger" data-delete-maint="${escapeHtml(m.id)}">Delete</button>
                                </div>
                            </td>
                        </tr>
                    `;
                })
                .join("");

            tbody.querySelectorAll("[data-edit-maint]").forEach((btn) => {
                btn.addEventListener("click", () => startEditMaintenance(btn.dataset.editMaint));
            });

            tbody.querySelectorAll("[data-delete-maint]").forEach((btn) => {
                btn.addEventListener("click", () => handleDeleteMaintenance(btn.dataset.deleteMaint));
            });
        } catch (err) {
            showAlert(err.message, "error");
        }
    }

    function startEditMaintenance(recordId) {
        const record = cachedMaintenance.find((m) => m.id === recordId);
        if (!record) return;

        document.getElementById("maint-id").value = record.id;
        document.getElementById("maint-bike").value = record.motorcycle_id;
        document.getElementById("maint-type").value = record.service_type;
        document.getElementById("maint-date").value = record.service_date;
        document.getElementById("maint-odometer").value = record.odometer_reading;
        document.getElementById("maint-cost").value = record.cost;
        document.getElementById("maint-next-date").value = record.next_service_date || "";
        document.getElementById("maint-notes").value = record.notes || "";

        document.getElementById("maint-form-title").textContent = "Edit Service Record";
        document.getElementById("maint-submit-btn").textContent = "Update Service Record";
        document.getElementById("maint-form-panel").classList.add("open");
        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    async function handleMaintenanceSubmit(e) {
        e.preventDefault();
        const recordId = document.getElementById("maint-id").value;
        const payload = {
            motorcycle_id: document.getElementById("maint-bike").value,
            service_type: document.getElementById("maint-type").value,
            service_date: document.getElementById("maint-date").value,
            odometer_reading: Number(document.getElementById("maint-odometer").value),
            cost: Number(document.getElementById("maint-cost").value),
            next_service_date: document.getElementById("maint-next-date").value,
            notes: document.getElementById("maint-notes").value.trim(),
        };

        try {
            if (recordId) {
                await apiFetch(`/api/maintenance/${recordId}`, {
                    method: "PUT",
                    body: JSON.stringify(payload),
                });
                showAlert("Maintenance record updated successfully.");
            } else {
                await apiFetch("/api/maintenance", {
                    method: "POST",
                    body: JSON.stringify(payload),
                });
                showAlert("Maintenance record added successfully.");
            }
            resetMaintenanceForm();
            document.getElementById("maint-form-panel").classList.remove("open");
            await loadMaintenanceRecords();
        } catch (err) {
            showAlert(err.message, "error");
        }
    }

    async function handleDeleteMaintenance(recordId) {
        if (!confirm("Delete this maintenance record?")) {
            return;
        }
        try {
            await apiFetch(`/api/maintenance/${recordId}`, { method: "DELETE" });
            showAlert("Maintenance record deleted.");
            await loadMaintenanceRecords();
        } catch (err) {
            showAlert(err.message, "error");
        }
    }

    // -----------------------------------------------------------------------
    // Bootstrap Active Page
    // -----------------------------------------------------------------------

    document.addEventListener("DOMContentLoaded", () => {
        const page = document.body.dataset.page;
        if (page === "dashboard") initDashboard();
        if (page === "bikes") initBikesPage();
        if (page === "maintenance") initMaintenancePage();
    });
})();
