"use strict";

/* ==========================================================================
   SentimentIQ front-end logic (one file for all pages)
   ========================================================================== */

const ORDER = ["Positive", "Negative", "Neutral"];
const CHART_COLORS = { Positive: "#16A34A", Negative: "#DC2626", Neutral: "#F59E0B" };
const SENTIMENT_META = {
  Positive: { cls: "positive", icon: "bi-emoji-smile" },
  Negative: { cls: "negative", icon: "bi-emoji-frown" },
  Neutral: { cls: "neutral", icon: "bi-emoji-neutral" },
};

/* ---------- Small helpers ---------- */
const $ = (id) => document.getElementById(id);

function escapeHtml(value) {
  const div = document.createElement("div");
  div.textContent = value;
  return div.innerHTML;
}

function formatDate(value) {
  const date = new Date(String(value).replace(" ", "T"));
  if (isNaN(date)) return value;
  return date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function badgeHtml(sentiment) {
  const meta = SENTIMENT_META[sentiment] || SENTIMENT_META.Neutral;
  return `<span class="badge badge-${meta.cls}"><i class="bi ${meta.icon}"></i>${escapeHtml(sentiment)}</span>`;
}

async function fetchJson(url, options = {}) {
  let response;
  try {
    response = await fetch(url, options);
  } catch (error) {
    throw new Error("Cannot reach the server. Make sure Flask is running.");
  }
  let data = {};
  try { data = await response.json(); } catch (error) { /* non-JSON response */ }
  if (!response.ok) {
    throw new Error(data.error || `Request failed (status ${response.status}).`);
  }
  return data;
}

/* ---------- Toast notifications ---------- */
function showToast(message, type = "info") {
  const container = $("toastContainer");
  if (!container) return;
  const icons = { success: "bi-check-circle-fill", error: "bi-x-circle-fill", info: "bi-info-circle-fill" };
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.innerHTML = `<i class="bi ${icons[type] || icons.info}"></i><span></span>`;
  toast.querySelector("span").textContent = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.classList.add("leaving");
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

/* ---------- Charts ---------- */
const charts = {};

function drawChart(key, canvasId, config) {
  if (typeof Chart === "undefined") {
    showToast("Chart.js could not be loaded. Check your internet connection.", "error");
    return;
  }
  if (charts[key]) charts[key].destroy();
  charts[key] = new Chart($(canvasId), config);
}

function setChartDefaults() {
  if (typeof Chart === "undefined") return;
  Chart.defaults.font.family = "'Inter', system-ui, sans-serif";
  Chart.defaults.color = "#64748b";
}

/* ---------- Layout (mobile sidebar) ---------- */
function initLayout() {
  const sidebar = $("sidebar");
  const overlay = $("sidebarOverlay");
  const menuBtn = $("menuBtn");
  if (!sidebar || !menuBtn) return;

  const close = () => { sidebar.classList.remove("open"); overlay.classList.remove("show"); };
  menuBtn.addEventListener("click", () => {
    sidebar.classList.toggle("open");
    overlay.classList.toggle("show");
  });
  overlay.addEventListener("click", close);
  window.addEventListener("resize", () => { if (window.innerWidth > 992) close(); });
}

/* ==========================================================================
   DASHBOARD
   ========================================================================== */
async function initDashboard() {
  try {
    renderDashboard(await fetchJson("/api/stats"));
  } catch (error) {
    showToast(error.message, "error");
  }
}

function renderDashboard(stats) {
  const { total, counts, percentages } = stats;

  $("statTotal").textContent = total;
  $("statPositive").textContent = counts.Positive;
  $("statNegative").textContent = counts.Negative;
  $("statNeutral").textContent = counts.Neutral;
  $("statPositivePct").textContent = `${percentages.Positive.toFixed(1)}%`;

  const hasData = total > 0;
  $("dashboardEmpty").classList.toggle("hidden", hasData);
  $("dashboardContent").classList.toggle("hidden", !hasData);
  if (!hasData) return;

  // Recent reviews
  $("recentList").innerHTML = stats.recent.map((review) => `
    <div class="review-item">
      ${badgeHtml(review.sentiment)}
      <div class="review-body">
        <p class="review-text">${escapeHtml(review.review_text)}</p>
        <p class="review-meta">${review.confidence.toFixed(1)}% confidence · ${escapeHtml(formatDate(review.created_at))}</p>
      </div>
    </div>`).join("");

  // Sentiment summary
  const dominant = ORDER.reduce((a, b) => (counts[a] >= counts[b] ? a : b));
  $("summaryText").textContent =
    `Out of ${total} analyzed review${total === 1 ? "" : "s"}, ` +
    `${percentages.Positive}% are positive, ${percentages.Negative}% are negative ` +
    `and ${percentages.Neutral}% are neutral.`;
  $("summaryList").innerHTML = `
    <li><span>Most common sentiment</span><strong>${escapeHtml(dominant)}</strong></li>
    <li><span>Average model confidence</span><strong>${stats.average_confidence}%</strong></li>
    <li><span>Customer satisfaction</span><strong>${escapeHtml(stats.satisfaction_label)}</strong></li>`;

  // Charts
  setChartDefaults();
  const values = ORDER.map((label) => counts[label]);
  const colors = ORDER.map((label) => CHART_COLORS[label]);

  drawChart("pie", "pieChart", {
    type: "pie",
    data: { labels: ORDER, datasets: [{ data: values, backgroundColor: colors, borderColor: "#fff", borderWidth: 3 }] },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { position: "bottom", labels: { usePointStyle: true, padding: 18 } } },
    },
  });

  drawChart("bar", "barChart", {
    type: "bar",
    data: { labels: ORDER, datasets: [{ label: "Reviews", data: values, backgroundColor: colors, borderRadius: 8, maxBarThickness: 70 }] },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#eef3f9" } }, x: { grid: { display: false } } },
    },
  });
}

/* ==========================================================================
   ANALYZER
   ========================================================================== */
function initAnalyzer() {
  const input = $("reviewInput");
  const analyzeBtn = $("analyzeBtn");

  const updateCount = () => { $("charCount").textContent = input.value.length; };
  input.addEventListener("input", () => { input.classList.remove("field-error"); updateCount(); });
  input.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") analyzeBtn.click();
  });

  document.querySelectorAll("[data-sample]").forEach((chip) => {
    chip.addEventListener("click", () => {
      input.value = chip.dataset.sample;
      input.classList.remove("field-error");
      updateCount();
      input.focus();
    });
  });

  $("clearBtn").addEventListener("click", () => {
    input.value = "";
    input.classList.remove("field-error");
    updateCount();
    $("resultCard").classList.add("hidden");
    $("resultPlaceholder").classList.remove("hidden");
    input.focus();
  });

  analyzeBtn.addEventListener("click", async () => {
    const review = input.value.trim();
    if (review.length < 3) {
      input.classList.add("field-error");
      showToast(review ? "The review is too short. Please write a little more." : "Please enter a review first.", "error");
      input.focus();
      return;
    }

    setAnalyzeLoading(true);
    try {
      const result = await fetchJson("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ review }),
      });
      renderResult(result);
      showToast("Review analyzed and saved to the database.", "success");
    } catch (error) {
      showToast(error.message, "error");
    } finally {
      setAnalyzeLoading(false);
    }
  });
}

function setAnalyzeLoading(isLoading) {
  $("analyzeBtn").disabled = isLoading;
  $("btnSpinner").classList.toggle("hidden", !isLoading);
  $("btnIcon").classList.toggle("hidden", isLoading);
  $("btnText").textContent = isLoading ? "Analyzing..." : "Analyze Sentiment";
}

function renderResult(result) {
  const meta = SENTIMENT_META[result.sentiment] || SENTIMENT_META.Neutral;

  $("resultPlaceholder").classList.add("hidden");
  $("resultCard").classList.remove("hidden");

  $("resultMeta").textContent = `Review #${result.id} · ${formatDate(result.created_at)}`;
  $("resultIcon").className = `result-icon ${meta.cls}`;
  $("resultIconI").className = `bi ${meta.icon}`;
  $("resultLabel").className = `result-label ${meta.cls}`;
  $("resultLabel").textContent = result.sentiment;
  $("resultReview").textContent = result.review_text;

  $("confidenceValue").textContent = `${result.confidence.toFixed(1)}%`;
  const fill = $("confidenceFill");
  fill.className = `bar-fill ${meta.cls}`;
  fill.style.width = "0%";
  requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = `${result.confidence}%`; }));

  $("probList").innerHTML = ORDER.map((label) => {
    const value = result.probabilities[label] ?? 0;
    const cls = SENTIMENT_META[label].cls;
    return `<div class="prob-row">
      <span>${label}</span>
      <div class="bar-track"><div class="bar-fill ${cls}" style="width:${value}%"></div></div>
      <span>${value.toFixed(1)}%</span>
    </div>`;
  }).join("");
}

/* ==========================================================================
   HISTORY
   ========================================================================== */
const historyState = { page: 1, search: "", sentiment: "" };

function initHistory() {
  let timer;
  $("searchInput").addEventListener("input", (event) => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      historyState.search = event.target.value.trim();
      historyState.page = 1;
      loadHistory();
    }, 300);
  });

  $("sentimentFilter").addEventListener("change", (event) => {
    historyState.sentiment = event.target.value;
    historyState.page = 1;
    loadHistory();
  });

  $("refreshBtn").addEventListener("click", () => { loadHistory(); showToast("History refreshed.", "info"); });

  $("pagination").addEventListener("click", (event) => {
    const button = event.target.closest("[data-page]");
    if (!button || button.disabled) return;
    historyState.page = Number(button.dataset.page);
    loadHistory();
  });

  $("historyBody").addEventListener("click", async (event) => {
    const button = event.target.closest("[data-delete]");
    if (!button) return;
    if (!window.confirm("Delete this review permanently?")) return;
    try {
      await fetchJson(`/api/reviews/${button.dataset.delete}`, { method: "DELETE" });
      showToast("Review deleted.", "success");
      loadHistory();
    } catch (error) {
      showToast(error.message, "error");
    }
  });

  loadHistory();
}

async function loadHistory() {
  const params = new URLSearchParams({ page: historyState.page, per_page: 10 });
  if (historyState.search) params.set("search", historyState.search);
  if (historyState.sentiment) params.set("sentiment", historyState.sentiment);

  try {
    const data = await fetchJson(`/api/reviews?${params.toString()}`);
    historyState.page = data.page;
    renderHistory(data);
  } catch (error) {
    showToast(error.message, "error");
  }
}

function renderHistory(data) {
  const hasRows = data.reviews.length > 0;
  const filtering = Boolean(historyState.search || historyState.sentiment);

  $("tableWrap").classList.toggle("hidden", !hasRows);
  $("paginationBar").classList.toggle("hidden", !hasRows);
  $("historyEmpty").classList.toggle("hidden", hasRows);

  if (!hasRows) {
    $("historyEmptyTitle").textContent = filtering ? "No matching reviews" : "No reviews yet";
    $("historyEmptyText").textContent = filtering
      ? "Try a different search term or sentiment filter."
      : "Analyze a review and it will be listed here.";
    $("historyEmptyBtn").classList.toggle("hidden", filtering);
    return;
  }

  $("historyBody").innerHTML = data.reviews.map((review) => `
    <tr>
      <td>#${review.id}</td>
      <td class="review-cell"><div class="review-text">${escapeHtml(review.review_text)}</div></td>
      <td>${badgeHtml(review.sentiment)}</td>
      <td>${review.confidence.toFixed(1)}%</td>
      <td class="nowrap">${escapeHtml(formatDate(review.created_at))}</td>
      <td><button class="icon-btn danger" data-delete="${review.id}" title="Delete review"><i class="bi bi-trash3"></i></button></td>
    </tr>`).join("");

  const first = (data.page - 1) * data.per_page + 1;
  const last = first + data.reviews.length - 1;
  $("pageInfo").textContent = `Showing ${first}-${last} of ${data.total} review${data.total === 1 ? "" : "s"}`;
  renderPagination(data.page, data.total_pages);
}

function renderPagination(page, totalPages) {
  const start = Math.max(1, Math.min(page - 2, totalPages - 4));
  const end = Math.min(totalPages, start + 4);

  let html = `<button class="page-btn" data-page="${page - 1}" ${page === 1 ? "disabled" : ""}><i class="bi bi-chevron-left"></i></button>`;
  for (let number = start; number <= end; number++) {
    html += `<button class="page-btn ${number === page ? "active" : ""}" data-page="${number}">${number}</button>`;
  }
  html += `<button class="page-btn" data-page="${page + 1}" ${page === totalPages ? "disabled" : ""}><i class="bi bi-chevron-right"></i></button>`;
  $("pagination").innerHTML = html;
}

/* ==========================================================================
   ANALYTICS
   ========================================================================== */
async function initAnalytics() {
  try {
    renderAnalytics(await fetchJson("/api/stats"));
  } catch (error) {
    showToast(error.message, "error");
  }
}

function renderAnalytics(stats) {
  const { total, counts, percentages } = stats;

  $("pctPositive").textContent = `${percentages.Positive.toFixed(1)}%`;
  $("pctNegative").textContent = `${percentages.Negative.toFixed(1)}%`;
  $("pctNeutral").textContent = `${percentages.Neutral.toFixed(1)}%`;
  $("anTotal").textContent = total;
  $("anConfidence").textContent = `${stats.average_confidence.toFixed(1)}%`;

  const hasData = total > 0;
  $("analyticsEmpty").classList.toggle("hidden", hasData);
  $("analyticsContent").classList.toggle("hidden", !hasData);
  if (!hasData) return;

  // Satisfaction overview
  $("stackPos").style.width = `${percentages.Positive}%`;
  $("stackNeu").style.width = `${percentages.Neutral}%`;
  $("stackNeg").style.width = `${percentages.Negative}%`;
  $("legendPos").textContent = `${percentages.Positive}% (${counts.Positive})`;
  $("legendNeu").textContent = `${percentages.Neutral}% (${counts.Neutral})`;
  $("legendNeg").textContent = `${percentages.Negative}% (${counts.Negative})`;

  const net = stats.net_sentiment;
  $("netScore").textContent = `${net > 0 ? "+" : ""}${net}`;

  const badge = $("satisfactionBadge");
  const label = stats.satisfaction_label;
  badge.textContent = label;
  badge.className = "badge " + (
    label === "Excellent" || label === "Good" ? "badge-positive"
      : label === "Needs attention" ? "badge-negative"
        : "badge-neutral");

  // Charts
  setChartDefaults();
  drawChart("doughnut", "doughnutChart", {
    type: "doughnut",
    data: {
      labels: ORDER,
      datasets: [{
        data: ORDER.map((l) => counts[l]),
        backgroundColor: ORDER.map((l) => CHART_COLORS[l]),
        borderColor: "#fff", borderWidth: 3,
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: false, cutout: "62%",
      plugins: { legend: { position: "bottom", labels: { usePointStyle: true, padding: 18 } } },
    },
  });

  const labels = stats.trend.labels.map((day) =>
    new Date(`${day}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" }));
  drawChart("trend", "trendChart", {
    type: "line",
    data: {
      labels,
      datasets: ORDER.map((label) => ({
        label,
        data: stats.trend[label],
        borderColor: CHART_COLORS[label],
        backgroundColor: CHART_COLORS[label],
        tension: 0.35, pointRadius: 3, borderWidth: 2.5,
      })),
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { position: "bottom", labels: { usePointStyle: true, padding: 18 } } },
      scales: { y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#eef3f9" } }, x: { grid: { display: false } } },
    },
  });
}

/* ---------- Start the right code for the current page ---------- */
document.addEventListener("DOMContentLoaded", () => {
  initLayout();
  const page = document.body.dataset.page;
  if (page === "dashboard") initDashboard();
  else if (page === "analyzer") initAnalyzer();
  else if (page === "history") initHistory();
  else if (page === "analytics") initAnalytics();
});
