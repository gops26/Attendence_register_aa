// --- Audio Recording ---

let mediaRecorder = null;
let audioChunks = [];
let isRecording = false;

async function startRecording() {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaRecorder = new MediaRecorder(stream, { mimeType: "audio/webm;codecs=opus" });
    audioChunks = [];
    mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunks.push(e.data);
    };
    mediaRecorder.start();
    isRecording = true;
}

function stopRecording() {
    return new Promise((resolve) => {
        mediaRecorder.onstop = () => {
            const blob = new Blob(audioChunks, { type: "audio/webm" });
            resolve(blob);
        };
        mediaRecorder.stop();
        mediaRecorder.stream.getTracks().forEach((t) => t.stop());
        isRecording = false;
    });
}

// --- Utility ---

function formatTime(isoString) {
    return new Date(isoString).toLocaleTimeString();
}

function showStatus(el, message, type) {
    el.textContent = message;
    el.className = "status status-" + type; // success, error, info
}

// ============================================================
// CHECK-IN PAGE
// ============================================================

function initCheckinPage() {
    const micBtn = document.getElementById("mic-btn");
    const status = document.getElementById("status");

    loadTodayAttendance();

    micBtn.addEventListener("mousedown", async () => {
        if (isRecording) return;
        try {
            await startRecording();
            micBtn.classList.add("recording");
            showStatus(status, "Listening... Release to stop.", "info");
        } catch (err) {
            showStatus(status, "Microphone access denied. Please allow mic access.", "error");
        }
    });

    micBtn.addEventListener("mouseup", handleCheckinStop);
    micBtn.addEventListener("mouseleave", () => {
        if (isRecording) handleCheckinStop();
    });

    // Touch support for mobile/kiosk
    micBtn.addEventListener("touchstart", async (e) => {
        e.preventDefault();
        if (isRecording) return;
        try {
            await startRecording();
            micBtn.classList.add("recording");
            showStatus(status, "Listening... Release to stop.", "info");
        } catch (err) {
            showStatus(status, "Microphone access denied.", "error");
        }
    });
    micBtn.addEventListener("touchend", (e) => {
        e.preventDefault();
        if (isRecording) handleCheckinStop();
    });
}

async function handleCheckinStop() {
    const micBtn = document.getElementById("mic-btn");
    const status = document.getElementById("status");

    if (!isRecording) return;

    micBtn.classList.remove("recording");
    micBtn.disabled = true;
    showStatus(status, "Processing...", "info");

    const blob = await stopRecording();
    const formData = new FormData();
    formData.append("audio", blob, "checkin.webm");

    try {
        const resp = await fetch("/api/checkin", { method: "POST", body: formData });
        const result = await resp.json();

        if (result.success) {
            showStatus(
                status,
                `Identified: ${result.staff_name} (${Math.round(result.confidence * 100)}%)`,
                "success"
            );
            loadTodayAttendance();
        } else {
            showStatus(status, result.message, "error");
        }
    } catch (err) {
        showStatus(status, "Network error. Please try again.", "error");
    } finally {
        micBtn.disabled = false;
    }
}

async function loadTodayAttendance() {
    const tbody = document.querySelector("#attendance-table tbody");
    const noRecords = document.getElementById("no-records");

    try {
        const resp = await fetch("/api/attendance");
        const records = await resp.json();

        tbody.innerHTML = "";
        if (records.length === 0) {
            noRecords.style.display = "block";
            return;
        }
        noRecords.style.display = "none";

        records.forEach((r) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${r.name}</td>
                <td>${r.department}</td>
                <td>${formatTime(r.timestamp)}</td>
                <td>${Math.round(r.confidence * 100)}%</td>
                <td>${r.transcript || "-"}</td>
            `;
            tbody.appendChild(tr);
        });
    } catch (err) {
        console.error("Failed to load attendance:", err);
    }
}

// ============================================================
// ENROLLMENT PAGE
// ============================================================

let enrollSamples = []; // Array of Blobs

function initEnrollPage() {
    loadStaffDropdown();

    const addBtn = document.getElementById("add-staff-btn");
    const recordBtn = document.getElementById("record-sample-btn");
    const submitBtn = document.getElementById("submit-enroll-btn");
    const staffSelect = document.getElementById("staff-select");

    // Enable record button when staff is selected
    staffSelect.addEventListener("change", () => {
        recordBtn.disabled = !staffSelect.value;
    });

    addBtn.addEventListener("click", addNewStaff);
    recordBtn.addEventListener("click", recordEnrollSample);
    submitBtn.addEventListener("click", submitEnrollment);
}

async function loadStaffDropdown() {
    const select = document.getElementById("staff-select");
    try {
        const resp = await fetch("/api/staff");
        const staff = await resp.json();
        // Keep the default option
        select.innerHTML = '<option value="">-- Select staff --</option>';
        staff.forEach((s) => {
            const opt = document.createElement("option");
            opt.value = s.id;
            opt.textContent = `${s.name} (${s.department})${s.voiceprint_path ? " - Enrolled" : ""}`;
            select.appendChild(opt);
        });
    } catch (err) {
        console.error("Failed to load staff:", err);
    }
}

async function addNewStaff() {
    const nameEl = document.getElementById("new-name");
    const deptEl = document.getElementById("new-dept");
    const name = nameEl.value.trim();
    const dept = deptEl.value.trim();

    if (!name || !dept) {
        alert("Please enter both name and department.");
        return;
    }

    try {
        const resp = await fetch("/api/staff", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name, department: dept }),
        });
        const result = await resp.json();
        if (result.success) {
            nameEl.value = "";
            deptEl.value = "";
            await loadStaffDropdown();
            // Auto-select the new staff member
            document.getElementById("staff-select").value = result.id;
            document.getElementById("record-sample-btn").disabled = false;
        } else {
            alert(result.message);
        }
    } catch (err) {
        alert("Failed to add staff member.");
    }
}

async function recordEnrollSample() {
    const recordBtn = document.getElementById("record-sample-btn");
    const timerEl = document.getElementById("sample-timer");

    if (isRecording) {
        // Stop recording
        const blob = await stopRecording();
        enrollSamples.push(blob);
        recordBtn.textContent = "Record Sample";
        recordBtn.classList.remove("btn-danger");
        timerEl.textContent = "";
        updateSamplesList();
        return;
    }

    // Start recording
    try {
        await startRecording();
        recordBtn.textContent = "Stop Recording";
        recordBtn.classList.add("btn-danger");

        // Timer countdown
        let seconds = 0;
        const timer = setInterval(() => {
            seconds++;
            timerEl.textContent = `${seconds}s`;
        }, 1000);

        // Auto-stop after 15 seconds
        setTimeout(async () => {
            if (isRecording) {
                clearInterval(timer);
                const blob = await stopRecording();
                enrollSamples.push(blob);
                recordBtn.textContent = "Record Sample";
                recordBtn.classList.remove("btn-danger");
                timerEl.textContent = "";
                updateSamplesList();
            }
        }, 15000);

        // Store timer reference to clear on manual stop
        recordBtn._timer = timer;
        const origStop = recordBtn.onclick;
    } catch (err) {
        alert("Microphone access denied.");
    }
}

function updateSamplesList() {
    const listEl = document.getElementById("samples-list");
    const countEl = document.getElementById("sample-count");
    const submitBtn = document.getElementById("submit-enroll-btn");

    listEl.innerHTML = "";
    enrollSamples.forEach((blob, i) => {
        const div = document.createElement("div");
        div.className = "sample-item";

        const audio = document.createElement("audio");
        audio.controls = true;
        audio.src = URL.createObjectURL(blob);

        const removeBtn = document.createElement("button");
        removeBtn.className = "btn btn-small btn-danger";
        removeBtn.textContent = "Remove";
        removeBtn.onclick = () => {
            enrollSamples.splice(i, 1);
            updateSamplesList();
        };

        div.appendChild(document.createTextNode(`Sample ${i + 1}`));
        div.appendChild(audio);
        div.appendChild(removeBtn);
        listEl.appendChild(div);
    });

    countEl.textContent = `${enrollSamples.length} sample(s) recorded`;
    submitBtn.disabled = enrollSamples.length < 3 || !document.getElementById("staff-select").value;
}

async function submitEnrollment() {
    const staffId = document.getElementById("staff-select").value;
    const statusEl = document.getElementById("enroll-status");
    const submitBtn = document.getElementById("submit-enroll-btn");

    if (!staffId || enrollSamples.length < 3) return;

    submitBtn.disabled = true;
    showStatus(statusEl, "Enrolling voiceprint...", "info");

    const formData = new FormData();
    formData.append("staff_id", staffId);
    enrollSamples.forEach((blob, i) => {
        formData.append(`audio_${i + 1}`, blob, `sample_${i + 1}.webm`);
    });

    try {
        const resp = await fetch("/api/enroll", { method: "POST", body: formData });
        const result = await resp.json();

        if (result.success) {
            showStatus(statusEl, result.message, "success");
            enrollSamples = [];
            updateSamplesList();
            loadStaffDropdown();
        } else {
            showStatus(statusEl, result.message, "error");
        }
    } catch (err) {
        showStatus(statusEl, "Network error. Please try again.", "error");
    } finally {
        submitBtn.disabled = false;
    }
}

// ============================================================
// DASHBOARD PAGE
// ============================================================

function initDashboardPage() {
    // Set default dates
    const today = new Date().toISOString().split("T")[0];
    document.getElementById("att-date").value = today;
    document.getElementById("report-from").value = today;
    document.getElementById("report-to").value = today;

    document.getElementById("load-att-btn").addEventListener("click", loadDashAttendance);
    document.getElementById("gen-report-btn").addEventListener("click", generateReport);

    loadDashAttendance();
    loadStaffTable();
}

async function loadDashAttendance() {
    const dateStr = document.getElementById("att-date").value;
    const tbody = document.querySelector("#dash-attendance-table tbody");
    const noRecords = document.getElementById("dash-no-records");

    try {
        const resp = await fetch(`/api/attendance?date=${dateStr}`);
        const records = await resp.json();

        tbody.innerHTML = "";
        if (records.length === 0) {
            noRecords.style.display = "block";
            return;
        }
        noRecords.style.display = "none";

        records.forEach((r) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${r.name}</td>
                <td>${r.department}</td>
                <td>${formatTime(r.timestamp)}</td>
                <td>${Math.round(r.confidence * 100)}%</td>
                <td>${r.transcript || "-"}</td>
            `;
            tbody.appendChild(tr);
        });
    } catch (err) {
        console.error("Failed to load attendance:", err);
    }
}

async function generateReport() {
    const from = document.getElementById("report-from").value;
    const to = document.getElementById("report-to").value;
    const table = document.getElementById("report-table");
    const tbody = table.querySelector("tbody");

    try {
        const resp = await fetch(`/api/attendance/report?from=${from}&to=${to}`);
        const report = await resp.json();

        tbody.innerHTML = "";
        table.style.display = "table";

        report.forEach((r) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${r.name}</td>
                <td>${r.department}</td>
                <td>${r.days_present}</td>
                <td>${r.dates_attended.join(", ") || "None"}</td>
            `;
            tbody.appendChild(tr);
        });
    } catch (err) {
        console.error("Failed to generate report:", err);
    }
}

async function loadStaffTable() {
    const tbody = document.querySelector("#staff-table tbody");
    const noStaff = document.getElementById("no-staff");

    try {
        const resp = await fetch("/api/staff");
        const staff = await resp.json();

        tbody.innerHTML = "";
        if (staff.length === 0) {
            noStaff.style.display = "block";
            return;
        }
        noStaff.style.display = "none";

        staff.forEach((s) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${s.id}</td>
                <td>${s.name}</td>
                <td>${s.department}</td>
                <td>${s.voiceprint_path ? "Yes" : "No"}</td>
                <td>
                    <button class="btn btn-small btn-danger" onclick="deleteStaff(${s.id}, '${s.name}')">
                        Delete
                    </button>
                </td>
            `;
            tbody.appendChild(tr);
        });
    } catch (err) {
        console.error("Failed to load staff:", err);
    }
}

async function deleteStaff(id, name) {
    if (!confirm(`Delete ${name}? This will also remove their attendance records and voiceprint.`)) {
        return;
    }

    try {
        const resp = await fetch(`/api/staff/${id}`, { method: "DELETE" });
        const result = await resp.json();
        if (result.success) {
            loadStaffTable();
        } else {
            alert(result.message);
        }
    } catch (err) {
        alert("Failed to delete staff member.");
    }
}

// ============================================================
// PAGE INIT
// ============================================================

document.addEventListener("DOMContentLoaded", () => {
    const page = document.body.dataset.page;
    if (page === "checkin") initCheckinPage();
    else if (page === "enroll") initEnrollPage();
    else if (page === "dashboard") initDashboardPage();
});
