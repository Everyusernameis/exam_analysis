/**
 * GATE CSE Exam Paper Analysis — Dashboard Application
 * Fetches data from FastAPI backend and renders interactive charts.
 */

const API = "http://localhost:8000";

// ── Chart instances ──────────────────────────────────────────
let barChart, lineChart, pieChart, predictionChart;

// ── Color palette matching gate_topics.json ──────────────────
const TOPIC_COLORS = {
    APT: "#6366f1", DM: "#8b5cf6", LA: "#a78bfa",
    ALGO: "#f59e0b", OS: "#ef4444", DBMS: "#10b981",
    CN: "#3b82f6", COA: "#f97316", TOC: "#ec4899",
    CD: "#14b8a6", PROG: "#84cc16", SE: "#64748b",
};

// ── Utility ──────────────────────────────────────────────────
async function apiGet(path) {
    const res = await fetch(`${API}${path}`);
    if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
    return res.json();
}

async function apiPost(path) {
    const res = await fetch(`${API}${path}`, { method: "POST" });
    if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
    return res.json();
}

function setStatus(text, state = "checking") {
    const indicator = document.getElementById("statusIndicator");
    const dot = indicator.querySelector(".status-dot");
    const span = indicator.querySelector("span");
    dot.className = "status-dot " + state;
    span.textContent = text;
}

function showLoading(show, title, desc) {
    const overlay = document.getElementById("loadingOverlay");
    if (show) {
        overlay.classList.add("active");
        if (title) document.getElementById("loadingTitle").textContent = title;
        if (desc) document.getElementById("loadingDesc").textContent = desc;
    } else {
        overlay.classList.remove("active");
    }
}

function setProgress(pct) {
    document.getElementById("progressFill").style.width = pct + "%";
}

// ── Issues Detection ─────────────────────────────────────────
function detectIssues(papers, weights, predictions) {
    const issues = [];

    // 1. Missing years (2022 and 2024 not in papers)
    const processedYears = papers.filter(p => p.status === "processed").map(p => p.year);
    const allExpectedYears = [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026];
    const missingYears = allExpectedYears.filter(y => !processedYears.includes(y));
    if (missingYears.length > 0) {
        issues.push({
            severity: "warning",
            text: `<strong>Missing exam years:</strong> ${missingYears.join(", ")} — Predictions may be less accurate due to gaps in the data.`
        });
    }

    // 2. Error papers
    const errorPapers = papers.filter(p => p.status === "error");
    if (errorPapers.length > 0) {
        issues.push({
            severity: "critical",
            text: `<strong>${errorPapers.length} paper(s) failed processing:</strong> ${errorPapers.map(p => `${p.year} (${p.error_msg || 'unknown error'})`).join("; ")}`,
        });
    }

    // 3. Low question count papers
    const lowQ = papers.filter(p => p.status === "processed" && p.total_questions < 30);
    if (lowQ.length > 0) {
        issues.push({
            severity: "warning",
            text: `<strong>Low question extraction:</strong> ${lowQ.map(p => `${p.year} (${p.total_questions} questions)`).join(", ")} — These PDFs may be image-based or have unusual formatting.`,
        });
    }

    // 4. Keyword-only topic tagging
    issues.push({
        severity: "info",
        text: `<strong>Topic tagging uses keyword matching</strong> — accuracy depends on question text quality. Image-based PDFs or math-heavy questions may be mis-tagged.`,
    });

    // 5. Non-contiguous years for prediction
    if (processedYears.length >= 2) {
        const sorted = [...processedYears].sort();
        const gaps = [];
        for (let i = 1; i < sorted.length; i++) {
            if (sorted[i] - sorted[i - 1] > 1) {
                gaps.push(`${sorted[i - 1]}→${sorted[i]}`);
            }
        }
        if (gaps.length > 0) {
            issues.push({
                severity: "info",
                text: `<strong>Year gaps detected:</strong> ${gaps.join(", ")} — The linear regression interpolates across these gaps which may reduce prediction confidence.`,
            });
        }
    }

    // 6. Prediction R² check
    if (predictions && predictions.length > 0) {
        const lowR2 = predictions.filter(p => p.r_squared < 0.3);
        if (lowR2.length > 0) {
            issues.push({
                severity: "warning",
                text: `<strong>${lowR2.length} topics have low prediction confidence (R² < 0.3):</strong> ${lowR2.map(p => p.topic_code).join(", ")} — These trends are unreliable.`,
            });
        }
    }

    return issues;
}

function renderIssues(issues) {
    const section = document.getElementById("issuesSection");
    const list = document.getElementById("issuesList");
    if (issues.length === 0) {
        section.style.display = "none";
        return;
    }
    section.style.display = "block";
    list.innerHTML = issues.map(issue => `
        <div class="issue-item ${issue.severity}">
            <span class="issue-severity ${issue.severity}">${issue.severity}</span>
            <span class="issue-text">${issue.text}</span>
        </div>
    `).join("");
}

// ── Stats Cards ──────────────────────────────────────────────
function updateStats(papers, weights, predictions) {
    const processed = papers.filter(p => p.status === "processed");
    document.getElementById("valYears").textContent = processed.length;
    document.getElementById("valQuestions").textContent = processed.reduce((s, p) => s + (p.total_questions || 0), 0);

    const topicCodes = [...new Set(weights.filter(w => w.topic_code !== "APT").map(w => w.topic_code))];
    document.getElementById("valTopics").textContent = topicCodes.length;

    if (predictions && predictions.length > 0) {
        const rising = predictions.filter(p => p.trend === "rising").length;
        document.getElementById("valPrediction").textContent = `${rising} Rising`;
    } else {
        document.getElementById("valPrediction").textContent = "—";
    }
}

// ── Bar Chart ────────────────────────────────────────────────
function renderBarChart(weights, year) {
    const data = weights
        .filter(w => w.year === year && w.topic_code !== "APT")
        .sort((a, b) => b.total_marks - a.total_marks);

    const ctx = document.getElementById("barChart").getContext("2d");
    if (barChart) barChart.destroy();

    barChart = new Chart(ctx, {
        type: "bar",
        data: {
            labels: data.map(d => d.topic_name),
            datasets: [{
                label: `Marks (${year})`,
                data: data.map(d => d.total_marks),
                backgroundColor: data.map(d => TOPIC_COLORS[d.topic_code] + "CC"),
                borderColor: data.map(d => TOPIC_COLORS[d.topic_code]),
                borderWidth: 2,
                borderRadius: 6,
                borderSkipped: false,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: "rgba(17,17,40,0.95)",
                    titleColor: "#e8e8f0",
                    bodyColor: "#9ca3be",
                    borderColor: "rgba(99,102,241,0.3)",
                    borderWidth: 1,
                    padding: 12,
                    callbacks: {
                        afterBody: (items) => {
                            const d = data[items[0].dataIndex];
                            return `Questions: ${d.question_count}\nPercentage: ${d.percentage.toFixed(1)}%`;
                        }
                    }
                },
            },
            scales: {
                x: {
                    ticks: { color: "#9ca3be", font: { size: 11 } },
                    grid: { display: false },
                },
                y: {
                    ticks: { color: "#9ca3be", font: { size: 11 } },
                    grid: { color: "rgba(255,255,255,0.05)" },
                    title: { display: true, text: "Marks", color: "#6b7280" }
                }
            },
            animation: {
                duration: 800,
                easing: "easeOutQuart",
            }
        }
    });
}

// ── Line Chart (Trends) ──────────────────────────────────────
function renderLineChart(trends) {
    const ctx = document.getElementById("lineChart").getContext("2d");
    if (lineChart) lineChart.destroy();

    const datasets = trends.map(t => ({
        label: t.topic_name,
        data: t.years.map((y, i) => ({ x: y, y: t.marks[i] })),
        borderColor: t.color || TOPIC_COLORS[t.topic_code] || "#888",
        backgroundColor: (t.color || TOPIC_COLORS[t.topic_code] || "#888") + "20",
        tension: 0.35,
        pointRadius: 5,
        pointHoverRadius: 8,
        pointBackgroundColor: t.color || TOPIC_COLORS[t.topic_code],
        borderWidth: 2.5,
        fill: false,
    }));

    lineChart = new Chart(ctx, {
        type: "line",
        data: { datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "nearest", intersect: false },
            plugins: {
                legend: {
                    display: true,
                    position: "top",
                    labels: {
                        color: "#9ca3be",
                        font: { size: 11 },
                        usePointStyle: true,
                        padding: 15,
                    },
                },
                tooltip: {
                    backgroundColor: "rgba(17,17,40,0.95)",
                    titleColor: "#e8e8f0",
                    bodyColor: "#9ca3be",
                    borderColor: "rgba(99,102,241,0.3)",
                    borderWidth: 1,
                    padding: 12,
                }
            },
            scales: {
                x: {
                    type: "linear",
                    ticks: {
                        color: "#9ca3be",
                        font: { size: 11 },
                        stepSize: 1,
                        callback: v => v.toString(),
                    },
                    grid: { color: "rgba(255,255,255,0.05)" },
                    title: { display: true, text: "Year", color: "#6b7280" },
                },
                y: {
                    ticks: { color: "#9ca3be", font: { size: 11 } },
                    grid: { color: "rgba(255,255,255,0.05)" },
                    title: { display: true, text: "Marks", color: "#6b7280" },
                    beginAtZero: true,
                }
            },
            animation: { duration: 1000, easing: "easeOutQuart" }
        }
    });
}

// ── Pie / Doughnut Chart ─────────────────────────────────────
function renderPieChart(weights, year) {
    const data = weights
        .filter(w => w.year === year && w.topic_code !== "APT")
        .sort((a, b) => b.total_marks - a.total_marks);

    document.getElementById("pieChartYear").textContent = `Year ${year} breakdown`;

    const ctx = document.getElementById("pieChart").getContext("2d");
    if (pieChart) pieChart.destroy();

    pieChart = new Chart(ctx, {
        type: "doughnut",
        data: {
            labels: data.map(d => d.topic_name),
            datasets: [{
                data: data.map(d => d.total_marks),
                backgroundColor: data.map(d => TOPIC_COLORS[d.topic_code] + "CC"),
                borderColor: data.map(d => TOPIC_COLORS[d.topic_code]),
                borderWidth: 2,
                hoverOffset: 10,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "55%",
            plugins: {
                legend: {
                    display: true,
                    position: "right",
                    labels: {
                        color: "#9ca3be",
                        font: { size: 11 },
                        usePointStyle: true,
                        padding: 10,
                    },
                },
                tooltip: {
                    backgroundColor: "rgba(17,17,40,0.95)",
                    titleColor: "#e8e8f0",
                    bodyColor: "#9ca3be",
                    borderColor: "rgba(99,102,241,0.3)",
                    borderWidth: 1,
                    padding: 12,
                    callbacks: {
                        label: (item) => {
                            const d = data[item.dataIndex];
                            return ` ${d.topic_name}: ${d.total_marks} marks (${d.percentage.toFixed(1)}%)`;
                        }
                    }
                }
            },
            animation: { animateRotate: true, duration: 1000 }
        }
    });
}

// ── Prediction Chart ─────────────────────────────────────────
function renderPredictionChart(predictions) {
    const sorted = [...predictions].sort((a, b) => b.predicted_marks - a.predicted_marks);
    const ctx = document.getElementById("predictionChart").getContext("2d");
    if (predictionChart) predictionChart.destroy();

    predictionChart = new Chart(ctx, {
        type: "bar",
        data: {
            labels: sorted.map(p => p.topic_code),
            datasets: [
                {
                    label: "Lower Bound",
                    data: sorted.map(p => p.lower_bound),
                    backgroundColor: "rgba(99,102,241,0.15)",
                    borderWidth: 0,
                    borderRadius: 4,
                    order: 2,
                },
                {
                    label: "Predicted",
                    data: sorted.map(p => p.predicted_marks),
                    backgroundColor: sorted.map(p =>
                        p.trend === "rising" ? "#10b98188" :
                        p.trend === "falling" ? "#ef444488" : "#3b82f688"
                    ),
                    borderColor: sorted.map(p =>
                        p.trend === "rising" ? "#10b981" :
                        p.trend === "falling" ? "#ef4444" : "#3b82f6"
                    ),
                    borderWidth: 2,
                    borderRadius: 6,
                    order: 1,
                },
                {
                    label: "Upper Bound",
                    data: sorted.map(p => p.upper_bound),
                    backgroundColor: "rgba(99,102,241,0.08)",
                    borderWidth: 0,
                    borderRadius: 4,
                    order: 3,
                },
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: true,
                    position: "top",
                    labels: {
                        color: "#9ca3be",
                        font: { size: 10 },
                        usePointStyle: true,
                    },
                },
                tooltip: {
                    backgroundColor: "rgba(17,17,40,0.95)",
                    titleColor: "#e8e8f0",
                    bodyColor: "#9ca3be",
                    borderColor: "rgba(99,102,241,0.3)",
                    borderWidth: 1,
                    padding: 12,
                }
            },
            scales: {
                x: {
                    ticks: { color: "#9ca3be", font: { size: 10 } },
                    grid: { display: false },
                },
                y: {
                    ticks: { color: "#9ca3be", font: { size: 10 } },
                    grid: { color: "rgba(255,255,255,0.05)" },
                    beginAtZero: true,
                    title: { display: true, text: "Marks", color: "#6b7280", font: { size: 10 } },
                }
            },
            animation: { duration: 800, easing: "easeOutQuart" }
        }
    });
}

// ── Prediction Table ─────────────────────────────────────────
function renderPredictionTable(predictions) {
    const sorted = [...predictions].sort((a, b) => b.predicted_marks - a.predicted_marks);
    const maxMarks = Math.max(...sorted.map(p => p.predicted_marks));
    const tbody = document.getElementById("predictionBody");

    tbody.innerHTML = sorted.map(p => {
        const pct = (p.predicted_marks / maxMarks * 100).toFixed(0);
        const color = TOPIC_COLORS[p.topic_code] || "#888";
        const trendIcon = p.trend === "rising" ? "↗" : p.trend === "falling" ? "↘" : "→";
        return `
            <tr>
                <td>
                    <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${color};margin-right:8px;"></span>
                    <strong>${p.topic_name}</strong>
                    <span style="color:#6b7280;margin-left:4px;font-size:0.75rem;">${p.topic_code}</span>
                </td>
                <td style="font-family:var(--font-mono);font-weight:600;">${p.predicted_marks.toFixed(1)}</td>
                <td style="font-family:var(--font-mono);font-size:0.82rem;color:var(--text-secondary);">
                    ${p.lower_bound.toFixed(1)} — ${p.upper_bound.toFixed(1)}
                </td>
                <td><span class="trend-badge ${p.trend}">${trendIcon} ${p.trend}</span></td>
                <td style="font-family:var(--font-mono);">${p.r_squared.toFixed(3)}</td>
                <td>
                    <div class="marks-bar">
                        <div class="marks-bar-fill" style="width:${pct}%;background:${color};"></div>
                    </div>
                </td>
            </tr>
        `;
    }).join("");
}

// ── Heatmap ──────────────────────────────────────────────────
function renderHeatmap(weights) {
    const cseWeights = weights.filter(w => w.topic_code !== "APT");
    const years = [...new Set(cseWeights.map(w => w.year))].sort();
    const topics = [...new Set(cseWeights.map(w => w.topic_code))];

    // Build lookup
    const lookup = {};
    cseWeights.forEach(w => {
        lookup[`${w.topic_code}_${w.year}`] = w.total_marks;
    });

    const maxVal = Math.max(...cseWeights.map(w => w.total_marks));

    function heatColor(val) {
        if (val === 0 || val === undefined) return "rgba(255,255,255,0.02)";
        const intensity = val / maxVal;
        const r = Math.round(99 + (245 - 99) * intensity);
        const g = Math.round(102 + (158 - 102) * intensity * 0.3);
        const b = Math.round(241 - 200 * intensity);
        return `rgba(${r}, ${g}, ${b}, ${0.15 + 0.55 * intensity})`;
    }

    const topicNames = {};
    cseWeights.forEach(w => { topicNames[w.topic_code] = w.topic_name; });

    let html = `<table class="heatmap-table"><thead><tr><th></th>`;
    years.forEach(y => { html += `<th>${y}</th>`; });
    html += `</tr></thead><tbody>`;

    topics.forEach(code => {
        html += `<tr><td style="text-align:right;padding-right:12px;font-size:0.8rem;font-weight:600;color:${TOPIC_COLORS[code] || '#888'}">${topicNames[code] || code}</td>`;
        years.forEach(y => {
            const val = lookup[`${code}_${y}`] || 0;
            html += `<td class="heatmap-cell" style="background:${heatColor(val)};color:${val > 0 ? '#e8e8f0' : '#6b7280'}">${val > 0 ? val.toFixed(0) : "—"}</td>`;
        });
        html += `</tr>`;
    });

    html += `</tbody></table>`;
    document.getElementById("heatmapContainer").innerHTML = html;
}

// ── Papers Grid ──────────────────────────────────────────────
function renderPapers(papers) {
    const grid = document.getElementById("papersGrid");
    grid.innerHTML = papers.map(p => `
        <div class="paper-card">
            <div class="paper-year">${p.year}</div>
            <div class="paper-status ${p.status}">
                ${p.status === "processed" ? "✓" : p.status === "error" ? "✗" : "⟳"} ${p.status}
            </div>
            <div class="paper-meta">
                ${p.total_questions ? `${p.total_questions} questions` : ""}
                ${p.total_pages ? ` · ${p.total_pages} pages` : ""}
            </div>
        </div>
    `).join("");
}

// ── Year Selector ────────────────────────────────────────────
let allWeights = [];

function populateYearSelector(weights) {
    const years = [...new Set(weights.map(w => w.year))].sort().reverse();
    const sel = document.getElementById("yearSelector");
    sel.innerHTML = years.map(y => `<option value="${y}">${y}</option>`).join("");
}

function loadYearAnalysis(year) {
    year = parseInt(year);
    renderBarChart(allWeights, year);
    renderPieChart(allWeights, year);
}

// ── Ingest PDFs ──────────────────────────────────────────────
async function ingestAll() {
    const btn = document.getElementById("ingestBtn");
    btn.disabled = true;
    showLoading(true, "Processing PDFs...", "Extracting questions, tagging topics, computing weightage");
    setProgress(10);

    try {
        const result = await apiPost("/upload/ingest-all");
        setProgress(30);

        if (result.queued && result.queued.length > 0) {
            // Wait for background processing
            document.getElementById("loadingDesc").textContent =
                `Processing years: ${result.queued.join(", ")}...`;

            let attempts = 0;
            const maxAttempts = 60;
            while (attempts < maxAttempts) {
                await new Promise(r => setTimeout(r, 2000));
                attempts++;
                setProgress(30 + (attempts / maxAttempts) * 50);

                try {
                    const papers = await apiGet("/papers/");
                    const processing = papers.filter(p => p.status === "processing" || p.status === "pending");
                    if (processing.length === 0) break;
                    document.getElementById("loadingDesc").textContent =
                        `Still processing ${processing.length} paper(s)...`;
                } catch (e) {
                    // ignore polling errors
                }
            }
        }

        setProgress(85);
        document.getElementById("loadingTitle").textContent = "Generating predictions...";
        
        // Trigger 2027 prediction
        try {
            await apiPost("/upload/predict?target_year=2027");
        } catch (e) {
            console.warn("Prediction generation:", e.message);
        }

        setProgress(100);
        await new Promise(r => setTimeout(r, 500));
        showLoading(false);
        await loadDashboard();
    } catch (err) {
        showLoading(false);
        alert("Error processing PDFs: " + err.message);
    } finally {
        btn.disabled = false;
    }
}

// ── Main Dashboard Load ──────────────────────────────────────
async function loadDashboard() {
    try {
        setStatus("Loading...", "checking");
        
        // Fetch all data
        let papers = [], weights = [], trends = [], predictions = [];

        try { papers = await apiGet("/papers/"); } catch (e) { }

        const hasProcessed = papers.some(p => p.status === "processed");

        if (!hasProcessed) {
            document.getElementById("emptyState").style.display = "block";
            document.getElementById("chartsSection").style.display = "none";
            setStatus("No data", "offline");
            updateStats(papers, [], []);
            return;
        }

        try { weights = await apiGet("/topics/weightage"); } catch (e) { }
        try { trends = await apiGet("/topics/trends"); } catch (e) { }
        try { predictions = await apiGet("/predict/2027"); } catch (e) { }

        allWeights = weights;

        // Show main sections
        document.getElementById("emptyState").style.display = "none";
        document.getElementById("chartsSection").style.display = "grid";

        // Stats
        updateStats(papers, weights, predictions);

        // Issues
        const issues = detectIssues(papers, weights, predictions);
        renderIssues(issues);

        // Year selector & bar chart
        if (weights.length > 0) {
            populateYearSelector(weights);
            const latestYear = Math.max(...weights.map(w => w.year));
            renderBarChart(weights, latestYear);
            renderPieChart(weights, latestYear);
        }

        // Line chart (trends)
        if (trends.length > 0) {
            renderLineChart(trends);
        }

        // Prediction chart + table
        if (predictions.length > 0) {
            renderPredictionChart(predictions);
            renderPredictionTable(predictions);
        }

        // Heatmap
        if (weights.length > 0) {
            renderHeatmap(weights);
        }

        // Papers grid
        renderPapers(papers);

        setStatus("Connected", "online");

    } catch (err) {
        console.error("Dashboard load error:", err);
        setStatus("Error", "offline");
    }
}

// ── Init ─────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
    // Check API availability
    fetch(`${API}/health`)
        .then(r => {
            if (r.ok) {
                setStatus("Online", "online");
                loadDashboard();
            } else {
                setStatus("API Error", "offline");
            }
        })
        .catch(() => {
            setStatus("API Offline", "offline");
            document.getElementById("emptyState").style.display = "block";
        });
});
