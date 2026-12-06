(function () {
  "use strict";

  const MIN_MINUTES = 1;
  const MAX_MINUTES = 180;
  const DATE_KEY_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
  const HEX_COLOR_PATTERN = /^#[0-9a-fA-F]{6}$/;

  const MODES = {
    focus: {
      label: "Tập trung",
      readyText: "Sẵn sàng tập trung",
      runningText: "Đang tập trung",
      doneText: "Hoàn thành phiên tập trung! Hãy nghỉ ngơi một chút.",
      defaultMinutes: 25,
      presets: [15, 25, 45, 60]
    },
    short: {
      label: "Nghỉ ngắn",
      readyText: "Sẵn sàng nghỉ ngắn",
      runningText: "Đang nghỉ ngắn",
      doneText: "Hết giờ nghỉ ngắn. Sẵn sàng quay lại tập trung!",
      defaultMinutes: 5,
      presets: [5, 10, 15]
    },
    long: {
      label: "Nghỉ dài",
      readyText: "Sẵn sàng nghỉ dài",
      runningText: "Đang nghỉ dài",
      doneText: "Hết giờ nghỉ dài. Bắt đầu chu kỳ mới nhé!",
      defaultMinutes: 15,
      presets: [15, 20, 30]
    }
  };

  // DOM Elements — Header & Tabs
  const body = document.body;
  const mainTabButtons = Array.from(document.querySelectorAll(".main-tab-btn"));
  const tabWorkspaceEl = document.getElementById("tabWorkspace");
  const tabAnalyticsEl = document.getElementById("tabAnalytics");
  const tabNewsEl = document.getElementById("tabNews");

  // DOM Elements — News Tab
  const newsGridEl = document.getElementById("newsGrid");
  const newsMetaEl = document.getElementById("newsMeta");
  const newsFilterButtons = Array.from(document.querySelectorAll(".news-filter-btn"));

  const testSoundBtn = document.getElementById("testSoundBtn");
  const soundToggleBtn = document.getElementById("soundToggleBtn");
  const soundOnIcon = document.getElementById("soundOnIcon");
  const soundOffIcon = document.getElementById("soundOffIcon");
  const themeToggleBtn = document.getElementById("themeToggleBtn");
  const themeMoonIcon = document.getElementById("themeMoonIcon");
  const themeSunIcon = document.getElementById("themeSunIcon");

  // DOM Elements — Timer & Attachment
  const modeButtons = Array.from(document.querySelectorAll(".mode-btn"));
  const clearAttachBtn = document.getElementById("clearAttachBtn");
  const attachSummaryEl = document.getElementById("attachSummary");
  const attachTaskSelect = document.getElementById("attachTaskSelect");
  const attachManualFields = document.getElementById("attachManualFields");
  const attachProjectSelect = document.getElementById("attachProjectSelect");
  const attachTagsInput = document.getElementById("attachTagsInput");
  const attachTagChipsEl = document.getElementById("attachTagChips");

  const noticeEl = document.getElementById("notice");
  const progressBar = document.getElementById("progressBar");
  const timeDisplay = document.getElementById("timeDisplay");
  const statusLabel = document.getElementById("statusLabel");
  const startBtn = document.getElementById("startBtn");
  const pauseBtn = document.getElementById("pauseBtn");
  const resetBtn = document.getElementById("resetBtn");

  const minutesInput = document.getElementById("minutesInput");
  const decreaseBtn = document.getElementById("decreaseBtn");
  const increaseBtn = document.getElementById("increaseBtn");
  const presetsContainer = document.getElementById("presets");

  // DOM Elements — Today Summary
  const statsDateEl = document.getElementById("statsDate");
  const sessionDotsEl = document.getElementById("sessionDots");
  const sessionCountEl = document.getElementById("sessionCount");

  // DOM Elements — Tasks & Classification
  const todoSummaryEl = document.getElementById("todoSummary");
  const clearDoneTodosBtn = document.getElementById("clearDoneTodosBtn");
  const filterPillButtons = Array.from(document.querySelectorAll(".filter-pill"));
  const taskProjectFilter = document.getElementById("taskProjectFilter");

  const todoForm = document.getElementById("todoForm");
  const todoInput = document.getElementById("todoInput");
  const todoEstimateInput = document.getElementById("todoEstimateInput");
  const taskProjectSelect = document.getElementById("taskProjectSelect");
  const taskNewProjectInput = document.getElementById("taskNewProjectInput");
  const taskNewProjectColor = document.getElementById("taskNewProjectColor");
  const taskTagsInput = document.getElementById("taskTagsInput");
  const taskFormTagChipsEl = document.getElementById("taskFormTagChips");
  const todoListEl = document.getElementById("todoList");
  const todoEmptyEl = document.getElementById("todoEmpty");

  // DOM Elements — Analytics Tab
  const periodButtons = Array.from(document.querySelectorAll(".period-btn"));
  const analyticsRangeLabel = document.getElementById("analyticsRangeLabel");
  const analyticsRangeSub = document.getElementById("analyticsRangeSub");
  const analyticsDateInput = document.getElementById("analyticsDateInput");
  const analyticsTodayBtn = document.getElementById("analyticsTodayBtn");
  const analyticsRefreshBtn = document.getElementById("analyticsRefreshBtn");
  const analyticsErrorEl = document.getElementById("analyticsError");

  const kpiTotalSessionsEl = document.getElementById("kpiTotalSessions");
  const kpiAvgSessionsEl = document.getElementById("kpiAvgSessions");
  const kpiTotalHoursEl = document.getElementById("kpiTotalHours");
  const kpiTotalMinutesEl = document.getElementById("kpiTotalMinutes");
  const kpiBestDayTitleEl = document.getElementById("kpiBestDayTitle");
  const kpiBestDaySubEl = document.getElementById("kpiBestDaySub");
  const kpiTrendLabelEl = document.getElementById("kpiTrendLabel");
  const kpiTrendBadgeEl = document.getElementById("kpiTrendBadge");
  const kpiPrevCompareEl = document.getElementById("kpiPrevCompare");

  const chartWrapEl = document.getElementById("chartWrap");
  const analyticsChartContainer = document.getElementById("analyticsChartContainer");
  const chartTooltipEl = document.getElementById("chartTooltip");
  const chartEmptyEl = document.getElementById("chartEmpty");
  const chartLegendEl = document.getElementById("chartLegend");
  const chartMetaEl = document.getElementById("chartMeta");

  const projectBreakdownMetaEl = document.getElementById("projectBreakdownMeta");
  const projectBreakdownListEl = document.getElementById("projectBreakdownList");
  const tagBreakdownMetaEl = document.getElementById("tagBreakdownMeta");
  const tagBreakdownListEl = document.getElementById("tagBreakdownList");

  const trendSummaryBoxEl = document.getElementById("trendSummaryBox");
  const recommendationsGridEl = document.getElementById("recommendationsGrid");
  const recentSessionsMetaEl = document.getElementById("recentSessionsMeta");
  const recentSessionsEmptyEl = document.getElementById("recentSessionsEmpty");
  const recentSessionsTableWrapEl = document.getElementById("recentSessionsTableWrap");
  const recentSessionsBodyEl = document.getElementById("recentSessionsBody");

  // SVG Ring Geometry
  const RADIUS = 112;
  const CIRCUMFERENCE = 2 * Math.PI * RADIUS;
  progressBar.style.strokeDasharray = String(CIRCUMFERENCE);
  progressBar.style.strokeDashoffset = "0";

  // App State (persisted via backend API, no localStorage)
  const state = {
    activeTab: "workspace",
    mode: "focus",
    theme: "light",
    soundEnabled: true,
    durations: {
      focus: MODES.focus.defaultMinutes,
      short: MODES.short.defaultMinutes,
      long: MODES.long.defaultMinutes
    },
    projects: [],
    tags: [],
    allTasks: [],
    filteredTasks: [],
    taskFilterDone: "all",
    taskFilterProjectId: "",
    selectedTaskId: null,
    selectedTaskSnapshot: null,
    manualProjectId: null,
    todaySummary: {
      date: getLocalDateKey(),
      focus_sessions: 0,
      focus_minutes: 0
    },
    analyticsPeriod: "week",
    analyticsDate: getLocalDateKey(),
    newsCategory: "all",
    expandedNewsIds: new Set()
  };

  let totalMs = state.durations.focus * 60 * 1000;
  let remainingMs = totalMs;
  let isRunning = false;
  let isPaused = false;
  let endTimestamp = null;
  let sessionStartedAtIso = null;
  let tickTimerId = null;
  let noticeTimerId = null;
  let audioCtx = null;

  // Date & Formatting Helpers (always local time)
  function getLocalDateKey(dateObj) {
    const d = dateObj || new Date();
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  }

  function formatLocalIsoDatetime(dateObj) {
    const d = dateObj || new Date();
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    const hours = String(d.getHours()).padStart(2, "0");
    const mins = String(d.getMinutes()).padStart(2, "0");
    const secs = String(d.getSeconds()).padStart(2, "0");
    return `${year}-${month}-${day}T${hours}:${mins}:${secs}`;
  }

  function formatDateDMY(isoDateStr) {
    if (!isoDateStr || !DATE_KEY_PATTERN.test(isoDateStr)) return String(isoDateStr || "");
    const parts = isoDateStr.split("-");
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }

  function formatVietnameseToday() {
    try {
      const formatted = new Intl.DateTimeFormat("vi-VN", {
        weekday: "long",
        day: "2-digit",
        month: "2-digit"
      }).format(new Date());
      return formatted.charAt(0).toUpperCase() + formatted.slice(1);
    } catch (err) {
      return formatDateDMY(getLocalDateKey());
    }
  }

  function formatDecimalVi(value, decimals) {
    const dec = decimals != null ? decimals : 1;
    const num = Number(value) || 0;
    let formatted = num.toFixed(dec);
    if (dec > 0) {
      formatted = formatted.replace(/0+$/, "").replace(/\.$/, "");
    }
    return formatted.replace(".", ",");
  }

  function formatDurationVi(totalMinutes) {
    const minsInt = Math.max(0, Math.round(Number(totalMinutes) || 0));
    const hours = Math.floor(minsInt / 60);
    const mins = minsInt % 60;
    if (hours === 0) return `${mins} phút`;
    if (mins === 0) return `${hours} giờ`;
    return `${hours} giờ ${mins} phút`;
  }

  function clampMinutes(value, fallback) {
    const fb = fallback != null ? fallback : MODES[state.mode].defaultMinutes;
    if (value === "" || value === null || value === undefined) return fb;
    const num = Math.round(Number(value));
    if (!Number.isFinite(num)) return fb;
    return Math.min(MAX_MINUTES, Math.max(MIN_MINUTES, num));
  }

  function clampEstimate(value) {
    const num = Math.round(Number(value));
    if (!Number.isFinite(num)) return 1;
    return Math.min(50, Math.max(1, num));
  }

  function formatTime(ms) {
    const totalSeconds = Math.max(0, Math.ceil(ms / 1000));
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
  }

  function safeHexColor(color) {
    return typeof color === "string" && HEX_COLOR_PATTERN.test(color) ? color : "#d95d39";
  }

  function parseTagsString(raw) {
    const parts = String(raw || "").split(",");
    const seen = new Set();
    const out = [];
    parts.forEach(function (part) {
      const cleaned = part.trim();
      if (!cleaned) return;
      const key = cleaned.toLowerCase();
      if (seen.has(key)) return;
      seen.add(key);
      out.push(cleaned);
    });
    return out;
  }

  function toggleTagInInput(inputEl, tagName) {
    const current = parseTagsString(inputEl.value);
    const lowerTarget = tagName.toLowerCase();
    const exists = current.some(function (t) {
      return t.toLowerCase() === lowerTarget;
    });
    const next = exists
      ? current.filter(function (t) {
          return t.toLowerCase() !== lowerTarget;
        })
      : current.concat([tagName]);
    inputEl.value = next.join(", ");
  }

  // HTTP JSON helper
  async function apiRequest(url, options) {
    const opts = Object.assign({ headers: {} }, options || {});
    if (opts.body != null && typeof opts.body !== "string") {
      opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers);
      opts.body = JSON.stringify(opts.body);
    }

    const res = await fetch(url, opts);
    let data = null;
    const contentType = res.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        data = await res.json();
      } catch (err) {
        data = null;
      }
    }

    if (!res.ok) {
      const errMsg = (data && data.error) ? data.error : `Lỗi máy chủ (HTTP ${res.status})`;
      const error = new Error(errMsg);
      error.status = res.status;
      error.payload = data;
      throw error;
    }
    return data;
  }

  // Notice Banner
  function showNotice(message, isError) {
    if (noticeTimerId) {
      clearTimeout(noticeTimerId);
      noticeTimerId = null;
    }
    noticeEl.textContent = message;
    noticeEl.classList.toggle("notice-error", Boolean(isError));
    noticeEl.classList.add("show");
    noticeTimerId = setTimeout(function () {
      noticeEl.classList.remove("show");
    }, isError ? 8000 : 6500);
  }

  function hideNotice() {
    if (noticeTimerId) {
      clearTimeout(noticeTimerId);
      noticeTimerId = null;
    }
    noticeEl.classList.remove("show");
    noticeEl.classList.remove("notice-error");
  }

  // Web Audio Chime (C5 -> E5 -> G5 with 2x sine harmonic)
  function ensureAudioContext() {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return null;
    if (!audioCtx) {
      audioCtx = new AudioCtx();
    }
    if (audioCtx.state === "suspended") {
      audioCtx.resume().catch(function () {});
    }
    return audioCtx;
  }

  function playGentleChime(force) {
    if (!force && !state.soundEnabled) return;
    const ctx = ensureAudioContext();
    if (!ctx) return;

    const now = ctx.currentTime + 0.02;
    const notes = [
      { freq: 523.25, start: 0, duration: 1.35, gain: 0.14 },
      { freq: 659.25, start: 0.24, duration: 1.45, gain: 0.12 },
      { freq: 783.99, start: 0.48, duration: 1.75, gain: 0.11 }
    ];

    notes.forEach(function (note) {
      const startTime = now + note.start;
      const osc = ctx.createOscillator();
      const overtone = ctx.createOscillator();
      const gainNode = ctx.createGain();
      const overtoneGain = ctx.createGain();

      osc.type = "sine";
      osc.frequency.setValueAtTime(note.freq, startTime);

      overtone.type = "sine";
      overtone.frequency.setValueAtTime(note.freq * 2, startTime);
      overtoneGain.gain.setValueAtTime(0.18, startTime);

      gainNode.gain.setValueAtTime(0.0001, startTime);
      gainNode.gain.linearRampToValueAtTime(note.gain, startTime + 0.03);
      gainNode.gain.exponentialRampToValueAtTime(0.0001, startTime + note.duration);

      osc.connect(gainNode);
      overtone.connect(overtoneGain);
      overtoneGain.connect(gainNode);
      gainNode.connect(ctx.destination);

      osc.start(startTime);
      overtone.start(startTime);
      osc.stop(startTime + note.duration + 0.05);
      overtone.stop(startTime + note.duration + 0.05);
    });
  }

  // Main Tab Switching
  function switchMainTab(tabName) {
    if (tabName !== "workspace" && tabName !== "analytics" && tabName !== "news") return;
    state.activeTab = tabName;

    mainTabButtons.forEach(function (btn) {
      const isSelected = btn.dataset.tab === tabName;
      btn.classList.toggle("active", isSelected);
      btn.setAttribute("aria-selected", String(isSelected));
    });

    tabWorkspaceEl.hidden = tabName !== "workspace";
    tabAnalyticsEl.hidden = tabName !== "analytics";
    if (tabNewsEl) tabNewsEl.hidden = tabName !== "news";

    if (tabName === "analytics") {
      loadAnalytics();
    } else if (tabName === "news") {
      renderNews();
    }
  }

  // Theme & Sound Rendering + Backend Persistence
  function renderSoundState() {
    soundOnIcon.toggleAttribute("hidden", !state.soundEnabled);
    soundOffIcon.toggleAttribute("hidden", state.soundEnabled);
    soundToggleBtn.classList.toggle("muted", !state.soundEnabled);
    soundToggleBtn.setAttribute("aria-pressed", String(state.soundEnabled));
    soundToggleBtn.setAttribute(
      "aria-label",
      state.soundEnabled ? "Âm báo đang bật" : "Âm báo đang tắt"
    );
    soundToggleBtn.title = state.soundEnabled ? "Tắt âm báo" : "Bật âm báo";
  }

  function renderTheme() {
    const isDark = state.theme === "dark";
    body.setAttribute("data-theme", state.theme);
    themeMoonIcon.toggleAttribute("hidden", isDark);
    themeSunIcon.toggleAttribute("hidden", !isDark);
    themeToggleBtn.setAttribute("aria-pressed", String(isDark));
    const label = isDark ? "Chuyển sang chế độ Sáng" : "Chuyển sang chế độ Tối";
    themeToggleBtn.setAttribute("aria-label", label);
    themeToggleBtn.title = label;
  }

  async function saveSettings(partial) {
    try {
      const updated = await apiRequest("/api/settings", {
        method: "PUT",
        body: partial
      });
      if (updated) {
        state.durations.focus = clampMinutes(updated.focus_minutes, 25);
        state.durations.short = clampMinutes(updated.short_minutes, 5);
        state.durations.long = clampMinutes(updated.long_minutes, 15);
        state.soundEnabled = Boolean(updated.sound_enabled);
        state.theme = updated.theme === "dark" ? "dark" : "light";
      }
    } catch (err) {
      showNotice("Không thể lưu cài đặt: " + err.message, true);
    }
  }

  // Timer Rendering & Controls
  function renderPresets() {
    const presets = MODES[state.mode].presets;
    const currentMinutes = state.durations[state.mode];
    presetsContainer.innerHTML = "";

    presets.forEach(function (mins) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "preset-chip" + (mins === currentMinutes ? " active" : "");
      btn.textContent = `${mins} phút`;
      btn.addEventListener("click", function () {
        applyMinutes(mins);
      });
      presetsContainer.appendChild(btn);
    });
  }

  function renderTimer() {
    const formatted = formatTime(remainingMs);
    timeDisplay.textContent = formatted;

    const ratio = totalMs > 0 ? Math.max(0, Math.min(1, remainingMs / totalMs)) : 0;
    const offset = CIRCUMFERENCE * (1 - ratio);
    progressBar.style.strokeDashoffset = String(offset);

    const modeInfo = MODES[state.mode];
    if (isRunning) {
      statusLabel.textContent = modeInfo.runningText;
      document.title = `${formatted} · ${modeInfo.label} — Pomodoro`;
    } else if (isPaused) {
      statusLabel.textContent = "Đang tạm dừng";
      document.title = `${formatted} · Tạm dừng — Pomodoro`;
    } else if (remainingMs === 0) {
      statusLabel.textContent = "Đã hoàn thành";
      document.title = `Hết giờ! · ${modeInfo.label} — Pomodoro`;
    } else {
      statusLabel.textContent = modeInfo.readyText;
      document.title = "Pomodoro — Đồng hồ tập trung & Phân tích năng suất";
    }

    startBtn.textContent = isPaused ? "Tiếp tục" : "Bắt đầu";
    startBtn.disabled = isRunning;
    pauseBtn.disabled = !isRunning;
  }

  function renderMode() {
    body.setAttribute("data-mode", state.mode);
    modeButtons.forEach(function (btn) {
      const active = btn.dataset.mode === state.mode;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    minutesInput.value = String(state.durations[state.mode]);
    renderPresets();
    renderTimer();
  }

  function stopInterval() {
    if (tickTimerId) {
      clearInterval(tickTimerId);
      tickTimerId = null;
    }
  }

  function startTimer() {
    if (isRunning) return;
    ensureAudioContext();
    hideNotice();

    if (remainingMs <= 0) {
      totalMs = state.durations[state.mode] * 60 * 1000;
      remainingMs = totalMs;
    }

    if (!isPaused || !sessionStartedAtIso) {
      sessionStartedAtIso = formatLocalIsoDatetime(new Date());
    }

    isRunning = true;
    isPaused = false;
    endTimestamp = Date.now() + remainingMs;

    renderTimer();
    stopInterval();
    tickTimerId = setInterval(onTick, 200);
  }

  function pauseTimer() {
    if (!isRunning) return;
    remainingMs = Math.max(0, endTimestamp - Date.now());
    isRunning = false;
    isPaused = true;
    endTimestamp = null;
    stopInterval();
    renderTimer();
  }

  function resetTimer() {
    stopInterval();
    isRunning = false;
    isPaused = false;
    endTimestamp = null;
    sessionStartedAtIso = null;
    totalMs = state.durations[state.mode] * 60 * 1000;
    remainingMs = totalMs;
    hideNotice();
    renderTimer();
  }

  function onTick() {
    if (!isRunning || endTimestamp == null) return;
    const left = endTimestamp - Date.now();
    if (left <= 0) {
      completeSession();
    } else {
      remainingMs = left;
      renderTimer();
    }
  }

  async function completeSession() {
    stopInterval();
    isRunning = false;
    isPaused = false;
    endTimestamp = null;
    remainingMs = 0;

    const completedDate = new Date();
    const durationMinutes = state.durations[state.mode];
    const durationSeconds = durationMinutes * 60;
    const completedAtIso = formatLocalIsoDatetime(completedDate);
    const startedAtIso = sessionStartedAtIso || formatLocalIsoDatetime(
      new Date(completedDate.getTime() - durationSeconds * 1000)
    );
    const sessionDateKey = getLocalDateKey(completedDate);
    sessionStartedAtIso = null;

    renderTimer();
    playGentleChime(false);
    showNotice(MODES[state.mode].doneText, false);

    // Ensure selectedTaskId still exists before posting; otherwise gracefully fall back
    let taskStillExists = false;
    if (state.selectedTaskId != null) {
      taskStillExists = state.allTasks.some(function (t) {
        return t.id === state.selectedTaskId;
      });
      if (!taskStillExists) {
        clearDeletedTaskAttachment();
      }
    }

    let payload;
    if (state.selectedTaskId != null && taskStillExists) {
      payload = {
        mode: state.mode,
        duration_minutes: durationMinutes,
        duration_seconds: durationSeconds,
        started_at: startedAtIso,
        completed_at: completedAtIso,
        session_date: sessionDateKey,
        task_id: state.selectedTaskId,
        project_id: null,
        project_name: null,
        tags: null,
        notes: ""
      };
    } else {
      const validProjectId = getValidProjectId(state.manualProjectId);
      payload = {
        mode: state.mode,
        duration_minutes: durationMinutes,
        duration_seconds: durationSeconds,
        started_at: startedAtIso,
        completed_at: completedAtIso,
        session_date: sessionDateKey,
        task_id: null,
        project_id: validProjectId,
        project_name: null,
        tags: parseTagsString(attachTagsInput.value),
        notes: ""
      };
    }

    try {
      await apiRequest("/api/sessions", {
        method: "POST",
        body: payload
      });
    } catch (err) {
      // If selected task was deleted concurrently on server (404), retry without task_id
      if (err.status === 404 && payload.task_id != null) {
        const snapshot = state.selectedTaskSnapshot;
        state.selectedTaskId = null;
        state.selectedTaskSnapshot = null;
        const fallbackProjectId = snapshot && snapshot.project_id ? getValidProjectId(snapshot.project_id) : null;
        const fallbackPayload = {
          mode: state.mode,
          duration_minutes: durationMinutes,
          duration_seconds: durationSeconds,
          started_at: startedAtIso,
          completed_at: completedAtIso,
          session_date: sessionDateKey,
          task_id: null,
          project_id: fallbackProjectId,
          project_name: !fallbackProjectId && snapshot && snapshot.project_name ? snapshot.project_name : null,
          tags: snapshot && Array.isArray(snapshot.tags) ? snapshot.tags : [],
          notes: ""
        };
        try {
          await apiRequest("/api/sessions", {
            method: "POST",
            body: fallbackPayload
          });
        } catch (retryErr) {
          showNotice("Không thể lưu phiên vào cơ sở dữ liệu: " + retryErr.message, true);
          await refreshWorkspaceData();
          return;
        }
      } else {
        showNotice("Không thể lưu phiên vào cơ sở dữ liệu: " + err.message, true);
        return;
      }
    }

    await refreshWorkspaceData();
    if (state.activeTab === "analytics") {
      await loadAnalytics();
    }
  }

  function switchMode(newMode) {
    if (!MODES[newMode] || newMode === state.mode) return;
    stopInterval();
    isRunning = false;
    isPaused = false;
    endTimestamp = null;
    sessionStartedAtIso = null;
    state.mode = newMode;
    totalMs = state.durations[newMode] * 60 * 1000;
    remainingMs = totalMs;
    hideNotice();
    renderMode();
  }

  function applyMinutes(value) {
    const clamped = clampMinutes(value, state.durations[state.mode]);
    state.durations[state.mode] = clamped;
    minutesInput.value = String(clamped);

    stopInterval();
    isRunning = false;
    isPaused = false;
    endTimestamp = null;
    sessionStartedAtIso = null;
    totalMs = clamped * 60 * 1000;
    remainingMs = totalMs;
    hideNotice();
    renderPresets();
    renderTimer();

    const fieldMap = {
      focus: "focus_minutes",
      short: "short_minutes",
      long: "long_minutes"
    };
    const patch = {};
    patch[fieldMap[state.mode]] = clamped;
    saveSettings(patch);
  }

  // Attachment ("Đang gắn với") Logic
  function getValidProjectId(projectId) {
    if (projectId == null || projectId === "") return null;
    const idNum = Number(projectId);
    const exists = state.projects.some(function (p) {
      return p.id === idNum;
    });
    return exists ? idNum : null;
  }

  function clearDeletedTaskAttachment() {
    const snap = state.selectedTaskSnapshot;
    state.selectedTaskId = null;
    if (snap) {
      state.manualProjectId = getValidProjectId(snap.project_id);
      attachTagsInput.value = Array.isArray(snap.tags) ? snap.tags.join(", ") : "";
    }
    state.selectedTaskSnapshot = null;
  }

  function selectTaskForFocus(taskId) {
    if (taskId == null || taskId === "") {
      state.selectedTaskId = null;
      state.selectedTaskSnapshot = null;
      renderAttachment();
      renderTasks();
      return;
    }

    const idNum = Number(taskId);
    const found = state.allTasks.find(function (t) {
      return t.id === idNum;
    });
    if (!found) {
      state.selectedTaskId = null;
      state.selectedTaskSnapshot = null;
    } else {
      state.selectedTaskId = found.id;
      state.selectedTaskSnapshot = {
        title: found.title,
        project_id: found.project ? found.project.id : null,
        project_name: found.project ? found.project.name : null,
        project_color: found.project ? found.project.color : null,
        tags: Array.isArray(found.tags) ? found.tags.slice() : []
      };
    }
    renderAttachment();
    renderTasks();
  }

  function clearAttachment() {
    state.selectedTaskId = null;
    state.selectedTaskSnapshot = null;
    state.manualProjectId = null;
    attachTagsInput.value = "";
    renderAttachment();
    renderTasks();
  }

  function renderProjectBadge(name, color) {
    const badge = document.createElement("span");
    badge.className = "project-badge";

    const dot = document.createElement("span");
    dot.className = "project-dot";
    dot.style.backgroundColor = safeHexColor(color);

    const text = document.createElement("span");
    text.textContent = name;

    badge.appendChild(dot);
    badge.appendChild(text);
    return badge;
  }

  function renderTagPill(tagName) {
    const pill = document.createElement("span");
    pill.className = "tag-pill";
    pill.textContent = "#" + tagName;
    return pill;
  }

  function renderAttachment() {
    // Sync task select options
    const prevTaskVal = state.selectedTaskId != null ? String(state.selectedTaskId) : "";
    attachTaskSelect.innerHTML = "";
    const defaultTaskOpt = document.createElement("option");
    defaultTaskOpt.value = "";
    defaultTaskOpt.textContent = "— Tự chọn dự án & thẻ tag —";
    attachTaskSelect.appendChild(defaultTaskOpt);

    state.allTasks.forEach(function (task) {
      const opt = document.createElement("option");
      opt.value = String(task.id);
      opt.textContent = task.done ? `[Đã xong] ${task.title}` : task.title;
      attachTaskSelect.appendChild(opt);
    });
    attachTaskSelect.value = prevTaskVal;

    // Sync project select options
    const validManualProjectId = getValidProjectId(state.manualProjectId);
    state.manualProjectId = validManualProjectId;
    attachProjectSelect.innerHTML = "";
    const defaultProjOpt = document.createElement("option");
    defaultProjOpt.value = "";
    defaultProjOpt.textContent = "Không phân loại";
    attachProjectSelect.appendChild(defaultProjOpt);

    state.projects.forEach(function (proj) {
      const opt = document.createElement("option");
      opt.value = String(proj.id);
      opt.textContent = proj.name;
      attachProjectSelect.appendChild(opt);
    });
    attachProjectSelect.value = validManualProjectId != null ? String(validManualProjectId) : "";

    // Render attach summary & visibility of manual fields
    attachSummaryEl.innerHTML = "";
    const selectedTask = state.selectedTaskId != null
      ? state.allTasks.find(function (t) { return t.id === state.selectedTaskId; })
      : null;

    if (selectedTask) {
      attachManualFields.hidden = true;
      clearAttachBtn.hidden = false;
      attachSummaryEl.classList.remove("is-empty");

      const titleSpan = document.createElement("span");
      titleSpan.textContent = selectedTask.title;
      attachSummaryEl.appendChild(titleSpan);

      if (selectedTask.project) {
        attachSummaryEl.appendChild(renderProjectBadge(selectedTask.project.name, selectedTask.project.color));
      }
      if (Array.isArray(selectedTask.tags)) {
        selectedTask.tags.forEach(function (tagName) {
          attachSummaryEl.appendChild(renderTagPill(tagName));
        });
      }
    } else {
      attachManualFields.hidden = false;
      const manualTags = parseTagsString(attachTagsInput.value);
      const selectedProj = validManualProjectId != null
        ? state.projects.find(function (p) { return p.id === validManualProjectId; })
        : null;

      const hasManual = Boolean(selectedProj) || manualTags.length > 0;
      clearAttachBtn.hidden = !hasManual;
      attachSummaryEl.classList.toggle("is-empty", !hasManual);

      if (!hasManual) {
        attachSummaryEl.textContent = "Chưa gắn công việc cụ thể";
      } else {
        if (selectedProj) {
          attachSummaryEl.appendChild(renderProjectBadge(selectedProj.name, selectedProj.color));
        }
        manualTags.forEach(function (tagName) {
          attachSummaryEl.appendChild(renderTagPill(tagName));
        });
      }
    }

    renderTagChips(attachTagChipsEl, attachTagsInput);
  }

  function renderTagChips(containerEl, inputEl) {
    containerEl.innerHTML = "";
    if (!state.tags || state.tags.length === 0) return;

    const activeLower = new Set(
      parseTagsString(inputEl.value).map(function (t) {
        return t.toLowerCase();
      })
    );

    state.tags.forEach(function (tagObj) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "tag-suggest-chip" + (activeLower.has(tagObj.name.toLowerCase()) ? " selected" : "");
      chip.textContent = "#" + tagObj.name;
      chip.addEventListener("click", function () {
        toggleTagInInput(inputEl, tagObj.name);
        renderTagChips(containerEl, inputEl);
        if (inputEl === attachTagsInput) {
          renderAttachment();
        }
      });
      containerEl.appendChild(chip);
    });
  }

  // Render Today Summary Card
  function renderTodayStats() {
    const count = Number(state.todaySummary.focus_sessions) || 0;
    const mins = Number(state.todaySummary.focus_minutes) || 0;
    const dateText = formatVietnameseToday();
    statsDateEl.textContent = mins > 0
      ? `${dateText} · ${mins} phút tập trung`
      : dateText;

    sessionCountEl.innerHTML = "";
    sessionCountEl.appendChild(document.createTextNode(String(count)));
    const unitSpan = document.createElement("span");
    unitSpan.textContent = "phiên";
    sessionCountEl.appendChild(unitSpan);

    const totalDots = count > 4 ? 8 : 4;
    const filledCount = count === 0 ? 0 : ((count - 1) % totalDots) + 1;

    sessionDotsEl.innerHTML = "";
    for (let i = 0; i < totalDots; i++) {
      const dot = document.createElement("span");
      dot.className = "session-dot" + (i < filledCount ? " filled" : "");
      sessionDotsEl.appendChild(dot);
    }
  }

  // Render Project Selectors & Tasks
  function renderProjectSelectOptions() {
    // Task form project select
    const prevFormVal = taskProjectSelect.value;
    taskProjectSelect.innerHTML = "";
    const noneOpt = document.createElement("option");
    noneOpt.value = "";
    noneOpt.textContent = "Không phân loại";
    taskProjectSelect.appendChild(noneOpt);

    state.projects.forEach(function (proj) {
      const opt = document.createElement("option");
      opt.value = String(proj.id);
      opt.textContent = proj.name;
      taskProjectSelect.appendChild(opt);
    });
    if (Array.from(taskProjectSelect.options).some(function (o) { return o.value === prevFormVal; })) {
      taskProjectSelect.value = prevFormVal;
    }

    // Task filter project select
    taskProjectFilter.innerHTML = "";
    const allProjOpt = document.createElement("option");
    allProjOpt.value = "";
    allProjOpt.textContent = "Tất cả dự án";
    taskProjectFilter.appendChild(allProjOpt);

    state.projects.forEach(function (proj) {
      const opt = document.createElement("option");
      opt.value = String(proj.id);
      opt.textContent = proj.name;
      taskProjectFilter.appendChild(opt);
    });
    if (Array.from(taskProjectFilter.options).some(function (o) { return o.value === state.taskFilterProjectId; })) {
      taskProjectFilter.value = state.taskFilterProjectId;
    } else {
      state.taskFilterProjectId = "";
      taskProjectFilter.value = "";
    }
  }

  function renderTasks() {
    const totalAll = state.allTasks.length;
    const doneAll = state.allTasks.filter(function (t) {
      return t.done;
    }).length;

    todoSummaryEl.textContent = totalAll > 0 ? `${doneAll}/${totalAll} xong` : "";
    clearDoneTodosBtn.hidden = doneAll === 0;

    const list = state.filteredTasks;
    todoEmptyEl.hidden = list.length > 0;
    if (list.length === 0) {
      todoEmptyEl.textContent = totalAll > 0
        ? "Không có công việc nào khớp bộ lọc hiện tại."
        : "Chưa có công việc nào. Hãy thêm việc đầu tiên ở trên!";
    }

    todoListEl.innerHTML = "";
    list.forEach(function (task) {
      const isAttached = state.selectedTaskId === task.id;
      const li = document.createElement("li");
      li.className = "todo-item" + (task.done ? " done" : "") + (isAttached ? " is-selected" : "");

      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      toggleBtn.className = "todo-toggle";
      toggleBtn.setAttribute("aria-pressed", String(task.done));
      toggleBtn.setAttribute(
        "aria-label",
        (task.done ? "Bỏ đánh dấu hoàn thành: " : "Đánh dấu hoàn thành: ") + task.title
      );
      toggleBtn.addEventListener("click", function () {
        toggleTaskDone(task);
      });

      const checkBox = document.createElement("span");
      checkBox.className = "todo-check";
      checkBox.setAttribute("aria-hidden", "true");
      checkBox.innerHTML =
        '<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">' +
        '<polyline points="2 6.5 4.8 9.2 10 3"/></svg>';

      const bodyDiv = document.createElement("div");
      bodyDiv.className = "todo-body";

      const textSpan = document.createElement("span");
      textSpan.className = "todo-text";
      textSpan.textContent = task.title;
      bodyDiv.appendChild(textSpan);

      const badgesDiv = document.createElement("div");
      badgesDiv.className = "todo-badges";

      if (task.project) {
        badgesDiv.appendChild(renderProjectBadge(task.project.name, task.project.color));
      }

      if (Array.isArray(task.tags)) {
        task.tags.forEach(function (tagName) {
          badgesDiv.appendChild(renderTagPill(tagName));
        });
      }

      const progressPill = document.createElement("span");
      progressPill.className = "pomo-progress-pill";
      const compCount = Number(task.completed_pomodoros) || 0;
      const estCount = Number(task.estimated_pomodoros) || 1;
      progressPill.textContent = `${compCount}/${estCount} phiên`;
      badgesDiv.appendChild(progressPill);

      bodyDiv.appendChild(badgesDiv);
      toggleBtn.appendChild(checkBox);
      toggleBtn.appendChild(bodyDiv);

      const actionsDiv = document.createElement("div");
      actionsDiv.className = "todo-actions";

      const focusBtn = document.createElement("button");
      focusBtn.type = "button";
      focusBtn.className = "task-focus-btn" + (isAttached ? " is-attached" : "");
      focusBtn.textContent = isAttached ? "Đang chọn" : "Chọn để tập trung";
      focusBtn.setAttribute(
        "aria-label",
        (isAttached ? "Bỏ chọn công việc khỏi đồng hồ: " : "Chọn để tập trung công việc: ") + task.title
      );
      focusBtn.addEventListener("click", function () {
        if (isAttached) {
          selectTaskForFocus(null);
        } else {
          selectTaskForFocus(task.id);
        }
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "todo-delete";
      delBtn.title = "Xóa công việc này";
      delBtn.setAttribute("aria-label", "Xóa công việc: " + task.title);
      delBtn.innerHTML =
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
        '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';
      delBtn.addEventListener("click", function () {
        deleteTask(task.id);
      });

      actionsDiv.appendChild(focusBtn);
      actionsDiv.appendChild(delBtn);

      li.appendChild(toggleBtn);
      li.appendChild(actionsDiv);
      todoListEl.appendChild(li);
    });
  }

  // Backend Data Sync
  async function refreshTasksOnly() {
    const allRes = await apiRequest("/api/tasks");
    state.allTasks = Array.isArray(allRes && allRes.tasks) ? allRes.tasks : [];

    // If the currently attached task was deleted, clear selectedTaskId cleanly
    if (state.selectedTaskId != null) {
      const stillExists = state.allTasks.find(function (t) {
        return t.id === state.selectedTaskId;
      });
      if (!stillExists) {
        clearDeletedTaskAttachment();
      } else {
        state.selectedTaskSnapshot = {
          title: stillExists.title,
          project_id: stillExists.project ? stillExists.project.id : null,
          project_name: stillExists.project ? stillExists.project.name : null,
          project_color: stillExists.project ? stillExists.project.color : null,
          tags: Array.isArray(stillExists.tags) ? stillExists.tags.slice() : []
        };
      }
    }

    const params = new URLSearchParams();
    if (state.taskFilterDone && state.taskFilterDone !== "all") {
      params.set("done", state.taskFilterDone);
    }
    if (state.taskFilterProjectId) {
      params.set("project_id", state.taskFilterProjectId);
    }

    const qs = params.toString();
    if (!qs) {
      state.filteredTasks = state.allTasks.slice();
    } else {
      const filteredRes = await apiRequest("/api/tasks?" + qs);
      state.filteredTasks = Array.isArray(filteredRes && filteredRes.tasks) ? filteredRes.tasks : [];
    }
  }

  async function refreshWorkspaceData() {
    try {
      const results = await Promise.all([
        apiRequest("/api/projects"),
        apiRequest("/api/tags"),
        apiRequest("/api/sessions?limit=20"),
        refreshTasksOnly()
      ]);

      const projRes = results[0];
      const tagRes = results[1];
      const sessRes = results[2];

      state.projects = Array.isArray(projRes && projRes.projects) ? projRes.projects : [];
      state.tags = Array.isArray(tagRes && tagRes.tags) ? tagRes.tags : [];
      if (sessRes && sessRes.today_summary) {
        state.todaySummary = sessRes.today_summary;
      }

      renderProjectSelectOptions();
      renderTagChips(taskFormTagChipsEl, taskTagsInput);
      renderAttachment();
      renderTasks();
      renderTodayStats();
    } catch (err) {
      showNotice("Không thể tải dữ liệu từ máy chủ: " + err.message, true);
    }
  }

  async function addTaskFromForm() {
    const title = todoInput.value.trim().slice(0, 160);
    if (!title) {
      todoInput.focus();
      return;
    }

    const estimated = clampEstimate(todoEstimateInput.value);
    const newProjName = taskNewProjectInput.value.trim().slice(0, 80);
    const newProjColor = safeHexColor(taskNewProjectColor.value);
    const tags = parseTagsString(taskTagsInput.value);

    let projectId = taskProjectSelect.value ? Number(taskProjectSelect.value) : null;
    let projectName = null;

    if (newProjName) {
      const existingProj = state.projects.find(function (p) {
        return p.name.toLowerCase() === newProjName.toLowerCase();
      });
      if (existingProj) {
        projectId = existingProj.id;
      } else {
        try {
          const createdProj = await apiRequest("/api/projects", {
            method: "POST",
            body: { name: newProjName, color: newProjColor }
          });
          projectId = createdProj.id;
        } catch (projErr) {
          // If conflict (409), let /api/tasks auto-resolve via project_name
          if (projErr.status === 409) {
            projectId = null;
            projectName = newProjName;
          } else {
            showNotice("Không thể tạo dự án mới: " + projErr.message, true);
            return;
          }
        }
      }
    }

    try {
      await apiRequest("/api/tasks", {
        method: "POST",
        body: {
          title: title,
          project_id: projectId,
          project_name: projectName,
          tags: tags,
          estimated_pomodoros: estimated
        }
      });

      todoInput.value = "";
      todoEstimateInput.value = "1";
      taskNewProjectInput.value = "";
      taskTagsInput.value = "";
      todoInput.focus();

      await refreshWorkspaceData();
    } catch (err) {
      showNotice("Không thể thêm công việc: " + err.message, true);
    }
  }

  async function toggleTaskDone(task) {
    try {
      await apiRequest(`/api/tasks/${task.id}`, {
        method: "PATCH",
        body: { done: !task.done }
      });
      await refreshWorkspaceData();
    } catch (err) {
      showNotice("Không thể cập nhật trạng thái công việc: " + err.message, true);
    }
  }

  async function deleteTask(taskId) {
    try {
      await apiRequest(`/api/tasks/${taskId}`, {
        method: "DELETE"
      });
      if (state.selectedTaskId === taskId) {
        clearDeletedTaskAttachment();
      }
      await refreshWorkspaceData();
    } catch (err) {
      showNotice("Không thể xóa công việc: " + err.message, true);
    }
  }

  async function clearDoneTasks() {
    try {
      await apiRequest("/api/tasks?done=true", {
        method: "DELETE"
      });
      await refreshWorkspaceData();
    } catch (err) {
      showNotice("Không thể xóa công việc đã xong: " + err.message, true);
    }
  }

  // Analytics Tab Rendering
  function showAnalyticsError(message) {
    if (!message) {
      analyticsErrorEl.classList.remove("show");
      analyticsErrorEl.textContent = "";
      return;
    }
    analyticsErrorEl.textContent = message;
    analyticsErrorEl.classList.add("show");
  }

  function renderPeriodLabel(data) {
    const startStr = data.start_date || "";
    const endStr = data.end_date || "";
    if (state.analyticsPeriod === "month" && startStr.length >= 7) {
      const parts = startStr.split("-");
      analyticsRangeLabel.textContent = `Tháng ${parts[1]}/${parts[0]}`;
      analyticsRangeSub.textContent = `${formatDateDMY(startStr)} – ${formatDateDMY(endStr)} · ${data.days_count || 0} ngày`;
    } else {
      analyticsRangeLabel.textContent = `${formatDateDMY(startStr)} – ${formatDateDMY(endStr)}`;
      analyticsRangeSub.textContent = `${data.days_count || 7} ngày gần nhất tính đến ${formatDateDMY(endStr)}`;
    }
  }

  function renderAnalyticsKpis(data) {
    const totalSessions = Number(data.total_sessions) || 0;
    const totalMinutes = Number(data.total_focus_minutes) || 0;
    const totalHours = Number(data.total_focus_hours) || 0;
    const avgPerDay = Number(data.avg_sessions_per_day) || 0;
    const activeDays = Number(data.active_days) || 0;
    const daysCount = Number(data.days_count) || 0;

    kpiTotalSessionsEl.textContent = `${totalSessions} phiên`;
    kpiAvgSessionsEl.textContent = `Trung bình ${formatDecimalVi(avgPerDay)} phiên/ngày (${activeDays}/${daysCount} ngày hoạt động)`;

    kpiTotalHoursEl.textContent = `${formatDecimalVi(totalHours)} giờ`;
    kpiTotalMinutesEl.textContent = totalMinutes > 0
      ? `${totalMinutes} phút (${formatDurationVi(totalMinutes)})`
      : "0 phút hoàn thành";

    if (data.best_day && Number(data.best_day.sessions) > 0) {
      const bd = data.best_day;
      kpiBestDayTitleEl.textContent = bd.weekday || formatDateDMY(bd.date);
      kpiBestDaySubEl.textContent = `${formatDateDMY(bd.date)} · ${bd.sessions} phiên (${bd.minutes} phút)`;
    } else {
      kpiBestDayTitleEl.textContent = "Chưa có dữ liệu";
      kpiBestDaySubEl.textContent = "Hãy hoàn thành phiên đầu tiên";
    }

    const trend = data.trend || {};
    const tone = trend.tone || "neutral";
    kpiTrendLabelEl.textContent = trend.label || "Chưa có dữ liệu";
    kpiTrendBadgeEl.textContent = trend.badge || "0 phiên";
    kpiTrendBadgeEl.className = `trend-badge trend-${tone}`;

    const prev = data.previous_period || trend.previous_period;
    if (prev) {
      const deltaSess = Number(prev.delta_sessions) || 0;
      const sign = deltaSess > 0 ? "+" : "";
      const prevSessions = Number(prev.total_sessions) || 0;
      kpiPrevCompareEl.textContent = `So với kỳ trước (${prevSessions} phiên): ${sign}${deltaSess} phiên`;
    } else {
      kpiPrevCompareEl.textContent = "";
    }
  }

  function createSvgEl(tag, attrs) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.keys(attrs || {}).forEach(function (k) {
      el.setAttribute(k, String(attrs[k]));
    });
    return el;
  }

  function showChartTooltip(evt, text) {
    chartTooltipEl.textContent = text;
    chartTooltipEl.hidden = false;
    const x = Math.min(window.innerWidth - 260, evt.clientX + 12);
    const y = Math.max(12, evt.clientY - 36);
    chartTooltipEl.style.left = `${x}px`;
    chartTooltipEl.style.top = `${y}px`;
  }

  function hideChartTooltip() {
    chartTooltipEl.hidden = true;
  }

  function renderAnalyticsChart(data) {
    const series = Array.isArray(data.daily_series) ? data.daily_series : [];
    const totalSessions = Number(data.total_sessions) || 0;

    analyticsChartContainer.innerHTML = "";
    hideChartTooltip();

    if (totalSessions === 0 || series.length === 0) {
      chartWrapEl.hidden = true;
      chartLegendEl.hidden = true;
      chartEmptyEl.hidden = false;
      chartMetaEl.textContent = "Chưa có dữ liệu trong kỳ";
      return;
    }

    chartWrapEl.hidden = false;
    chartLegendEl.hidden = false;
    chartEmptyEl.hidden = true;
    chartMetaEl.textContent = `${series.length} ngày · Đơn vị: số phiên Pomodoro hoàn thành`;

    const count = series.length;
    const maxVal = series.reduce(function (m, d) {
      return Math.max(m, Number(d.sessions) || 0);
    }, 1);
    const yMax = Math.max(4, Math.ceil(maxVal / 2) * 2);

    const width = count <= 10 ? 680 : Math.max(760, count * 28 + 80);
    const height = 285;
    const padLeft = 42;
    const padRight = 24;
    const padTop = 34;
    const padBottom = 58;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;

    const svg = createSvgEl("svg", {
      viewBox: `0 0 ${width} ${height}`,
      width: "100%",
      role: "img",
      "aria-label": "Biểu đồ cột số phiên tập trung theo ngày"
    });

    // Horizontal grid & Y axis labels
    const steps = 4;
    for (let i = 0; i <= steps; i++) {
      const val = (yMax / steps) * i;
      const y = padTop + plotH - (val / yMax) * plotH;
      const labelText = formatDecimalVi(val, val % 1 ? 1 : 0);

      svg.appendChild(createSvgEl("line", {
        x1: padLeft,
        y1: y.toFixed(1),
        x2: width - padRight,
        y2: y.toFixed(1),
        stroke: "var(--border)",
        "stroke-width": 1
      }));

      const yText = createSvgEl("text", {
        x: padLeft - 8,
        y: (y + 4).toFixed(1),
        "text-anchor": "end",
        fill: "var(--text-subtle)",
        "font-size": 11,
        "font-weight": 500
      });
      yText.textContent = labelText;
      svg.appendChild(yText);
    }

    // Bars
    const bestDate = data.best_day && data.best_day.sessions > 0 ? data.best_day.date : null;
    const slotW = plotW / Math.max(count, 1);
    const barW = Math.min(44, Math.max(10, slotW * 0.56));
    const showAllXLabels = count <= 14;
    const labelStep = count <= 14 ? 1 : (count <= 22 ? 2 : 3);

    series.forEach(function (item, idx) {
      const sess = Number(item.sessions) || 0;
      const mins = Number(item.minutes) || 0;
      const cx = padLeft + slotW * idx + slotW / 2;
      const bx = cx - barW / 2;
      const barH = sess > 0 ? (sess / yMax) * plotH : 4;
      const by = padTop + plotH - barH;

      const isBest = bestDate && item.date === bestDate;
      const isToday = Boolean(item.is_today);

      let fillColor = "var(--border-hover)";
      if (sess > 0) {
        if (isBest) {
          fillColor = "#d95d39";
        } else if (isToday) {
          fillColor = "var(--blue)";
        } else {
          fillColor = "var(--green)";
        }
      }

      // Soft background track
      svg.appendChild(createSvgEl("rect", {
        x: bx.toFixed(1),
        y: padTop,
        width: barW.toFixed(1),
        height: plotH,
        rx: count > 15 ? 4 : 8,
        fill: "var(--surface-soft)",
        opacity: 0.7
      }));

      const group = createSvgEl("g", { class: "bar-group" });
      group.style.cursor = "pointer";

      const tooltipText = `${item.weekday || ""}, ${formatDateDMY(item.date)}: ${sess} phiên · ${mins} phút` +
        (isToday ? " (Hôm nay)" : "");

      const titleEl = createSvgEl("title", {});
      titleEl.textContent = tooltipText;
      group.appendChild(titleEl);

      const barRect = createSvgEl("rect", {
        x: bx.toFixed(1),
        y: by.toFixed(1),
        width: barW.toFixed(1),
        height: barH.toFixed(1),
        rx: count > 15 ? 4 : 8,
        fill: fillColor
      });
      group.appendChild(barRect);

      if (sess > 0 || showAllXLabels) {
        const valText = createSvgEl("text", {
          x: cx.toFixed(1),
          y: Math.max(padTop - 8, by - 7).toFixed(1),
          "text-anchor": "middle",
          fill: isBest ? "#d95d39" : "var(--text-muted)",
          "font-size": count > 20 ? 10 : 11.5,
          "font-weight": 700
        });
        valText.textContent = String(sess);
        group.appendChild(valText);
      }

      group.addEventListener("mouseenter", function (evt) {
        showChartTooltip(evt, tooltipText);
      });
      group.addEventListener("mousemove", function (evt) {
        showChartTooltip(evt, tooltipText);
      });
      group.addEventListener("mouseleave", hideChartTooltip);

      svg.appendChild(group);

      // X-axis label
      const shouldShowLabel = showAllXLabels || idx === 0 || idx === count - 1 || isToday || isBest || (idx % labelStep === 0);
      if (shouldShowLabel) {
        const topLabel = isToday ? "Hôm nay" : (item.short_weekday || "");
        const botLabel = item.label || "";
        const labelColor = (isToday || isBest) ? "#d95d39" : "var(--text-muted)";

        if (showAllXLabels) {
          const t1 = createSvgEl("text", {
            x: cx.toFixed(1),
            y: padTop + plotH + 20,
            "text-anchor": "middle",
            fill: labelColor,
            "font-size": 11,
            "font-weight": (isToday || isBest) ? 700 : 600
          });
          t1.textContent = topLabel;
          svg.appendChild(t1);
        }

        const t2 = createSvgEl("text", {
          x: cx.toFixed(1),
          y: padTop + plotH + (showAllXLabels ? 36 : 24),
          "text-anchor": "middle",
          fill: showAllXLabels ? "var(--text-subtle)" : labelColor,
          "font-size": showAllXLabels ? 10.5 : 10,
          "font-weight": (!showAllXLabels && (isToday || isBest)) ? 700 : 500
        });
        t2.textContent = botLabel;
        svg.appendChild(t2);
      }
    });

    // Average dashed line
    const avgSessions = Number(data.avg_sessions_per_day) || 0;
    if (avgSessions > 0) {
      const avgY = padTop + plotH - Math.min(1, avgSessions / yMax) * plotH;
      svg.appendChild(createSvgEl("line", {
        x1: padLeft,
        y1: avgY.toFixed(1),
        x2: width - padRight,
        y2: avgY.toFixed(1),
        stroke: "var(--blue)",
        "stroke-width": 1.5,
        "stroke-dasharray": "5 4",
        opacity: 0.85
      }));

      const pillW = 94;
      svg.appendChild(createSvgEl("rect", {
        x: width - padRight - pillW,
        y: Math.max(4, avgY - 20).toFixed(1),
        width: pillW,
        height: 18,
        rx: 9,
        fill: "var(--blue-soft)"
      }));

      const avgLabel = createSvgEl("text", {
        x: width - padRight - pillW / 2,
        y: Math.max(16, avgY - 8).toFixed(1),
        "text-anchor": "middle",
        fill: "var(--blue)",
        "font-size": 10.5,
        "font-weight": 600
      });
      avgLabel.textContent = `TB ${formatDecimalVi(avgSessions)} phiên`;
      svg.appendChild(avgLabel);
    }

    analyticsChartContainer.appendChild(svg);
  }

  function renderProjectBreakdown(data) {
    const list = Array.isArray(data.by_project) ? data.by_project : [];
    projectBreakdownListEl.innerHTML = "";
    projectBreakdownMetaEl.textContent = list.length > 0 ? `${list.length} nhóm` : "";

    if (list.length === 0) {
      const empty = document.createElement("p");
      empty.className = "analytics-empty";
      empty.textContent = "Chưa có dữ liệu phiên tập trung theo dự án trong kỳ này.";
      projectBreakdownListEl.appendChild(empty);
      return;
    }

    list.forEach(function (item) {
      const row = document.createElement("div");
      row.className = "breakdown-row";

      const top = document.createElement("div");
      top.className = "breakdown-top";

      const nameWrap = document.createElement("span");
      nameWrap.className = "breakdown-name";

      const dot = document.createElement("span");
      dot.className = "project-dot";
      dot.style.backgroundColor = item.project_id ? safeHexColor(item.color) : "var(--text-subtle)";

      const nameText = document.createElement("span");
      nameText.textContent = item.project_name || "Không phân loại";

      nameWrap.appendChild(dot);
      nameWrap.appendChild(nameText);

      const metrics = document.createElement("span");
      metrics.className = "breakdown-metrics";
      metrics.textContent = `${item.sessions} phiên · ${item.minutes} phút (${formatDecimalVi(item.percentage)}%)`;

      top.appendChild(nameWrap);
      top.appendChild(metrics);

      const track = document.createElement("div");
      track.className = "breakdown-track";

      const fill = document.createElement("div");
      fill.className = "breakdown-fill";
      const pct = Math.max(0, Math.min(100, Number(item.percentage) || 0));
      fill.style.width = `${pct}%`;
      fill.style.backgroundColor = item.project_id ? safeHexColor(item.color) : "var(--text-subtle)";

      track.appendChild(fill);
      row.appendChild(top);
      row.appendChild(track);
      projectBreakdownListEl.appendChild(row);
    });
  }

  function renderTagBreakdown(data) {
    const list = Array.isArray(data.by_tag) ? data.by_tag : [];
    const untaggedSessions = Number(data.untagged_sessions) || 0;
    const untaggedMinutes = Number(data.untagged_minutes) || 0;

    tagBreakdownListEl.innerHTML = "";
    tagBreakdownMetaEl.textContent = list.length > 0 ? `${list.length} thẻ` : "";

    if (list.length === 0) {
      const empty = document.createElement("p");
      empty.className = "analytics-empty";
      empty.textContent = untaggedSessions > 0
        ? `Tất cả ${untaggedSessions} phiên (${untaggedMinutes} phút) trong kỳ chưa gắn thẻ tag.`
        : "Chưa có dữ liệu phiên tập trung theo thẻ tag trong kỳ này.";
      tagBreakdownListEl.appendChild(empty);
      return;
    }

    list.forEach(function (item) {
      const row = document.createElement("div");
      row.className = "breakdown-row";

      const top = document.createElement("div");
      top.className = "breakdown-top";

      const nameWrap = document.createElement("span");
      nameWrap.className = "breakdown-name";
      nameWrap.appendChild(renderTagPill(item.tag_name));

      const metrics = document.createElement("span");
      metrics.className = "breakdown-metrics";
      metrics.textContent = `${item.sessions} phiên · ${item.minutes} phút (${formatDecimalVi(item.percentage)}%)`;

      top.appendChild(nameWrap);
      top.appendChild(metrics);

      const track = document.createElement("div");
      track.className = "breakdown-track";

      const fill = document.createElement("div");
      fill.className = "breakdown-fill";
      const pct = Math.max(0, Math.min(100, Number(item.percentage) || 0));
      fill.style.width = `${pct}%`;
      fill.style.backgroundColor = "var(--accent)";

      track.appendChild(fill);
      row.appendChild(top);
      row.appendChild(track);
      tagBreakdownListEl.appendChild(row);
    });

    if (untaggedSessions > 0) {
      const note = document.createElement("p");
      note.className = "breakdown-note";
      note.textContent = `Ngoài ra có ${untaggedSessions} phiên (${untaggedMinutes} phút) chưa gắn thẻ tag.`;
      tagBreakdownListEl.appendChild(note);
    }
  }

  function renderTrendAndRecommendations(data) {
    const trend = data.trend || {};
    trendSummaryBoxEl.innerHTML = "";

    const strongEl = document.createElement("strong");
    strongEl.textContent = "Đánh giá xu hướng: ";
    trendSummaryBoxEl.appendChild(strongEl);

    let summaryText = trend.summary;
    if (!summaryText) {
      if ((Number(data.total_sessions) || 0) === 0) {
        summaryText = "Chưa có phiên Pomodoro hoàn thành trong khoảng thời gian đã chọn.";
      } else {
        summaryText = `${trend.label || "Ổn định"} (${trend.badge || ""}).`;
      }
    }
    trendSummaryBoxEl.appendChild(document.createTextNode(summaryText));

    recommendationsGridEl.innerHTML = "";
    const recs = Array.isArray(data.recommendations) ? data.recommendations : [];
    const fallbackRecs = [
      {
        title: "Khởi động với 1 phiên ngắn 15–25 phút",
        body: "Hoàn thành phiên đầu tiên ngay đầu buổi sáng để tạo đà tập trung và tự động ghi nhận vào cơ sở dữ liệu."
      },
      {
        title: "Phân loại công việc theo Dự án & Thẻ tag",
        body: "Gắn công việc hoặc dự án vào đồng hồ trước khi bấm Bắt đầu để xem rõ thời gian đang đổ vào đâu."
      },
      {
        title: "Duy trì nhịp nghỉ xen kẽ",
        body: "Giữ 5 phút nghỉ ngắn sau mỗi phiên và 15 phút nghỉ dài sau chu kỳ 4 phiên để bảo toàn sự tỉnh táo."
      }
    ];

    const listToRender = recs.length > 0 ? recs.slice(0, 3) : fallbackRecs;
    listToRender.forEach(function (rec, idx) {
      const card = document.createElement("article");
      card.className = "rec-card";

      const numEl = document.createElement("div");
      numEl.className = "rec-num";
      numEl.textContent = String(idx + 1);

      const content = document.createElement("div");
      content.className = "rec-content";

      const h3 = document.createElement("h3");
      const p = document.createElement("p");

      if (typeof rec === "string") {
        h3.textContent = `Gợi ý #${idx + 1}`;
        p.textContent = rec;
      } else {
        h3.textContent = rec.title || rec.heading || `Gợi ý #${idx + 1}`;
        p.textContent = rec.body || rec.description || rec.text || "";
      }

      content.appendChild(h3);
      content.appendChild(p);
      card.appendChild(numEl);
      card.appendChild(content);
      recommendationsGridEl.appendChild(card);
    });
  }

  function renderRecentSessions(data) {
    const sessions = Array.isArray(data.recent_sessions) ? data.recent_sessions : [];
    recentSessionsMetaEl.textContent = sessions.length > 0 ? `${sessions.length} phiên gần nhất` : "";
    recentSessionsBodyEl.innerHTML = "";

    if (sessions.length === 0) {
      recentSessionsEmptyEl.hidden = false;
      recentSessionsTableWrapEl.hidden = true;
      return;
    }

    recentSessionsEmptyEl.hidden = true;
    recentSessionsTableWrapEl.hidden = false;

    sessions.forEach(function (s) {
      const tr = document.createElement("tr");

      // Thời gian
      const tdTime = document.createElement("td");
      tdTime.className = "num";
      const timePart = typeof s.completed_at === "string" && s.completed_at.length >= 16
        ? s.completed_at.slice(11, 16)
        : "";
      const datePart = formatDateDMY(s.session_date);
      tdTime.textContent = timePart ? `${timePart} · ${datePart}` : datePart;

      // Chế độ
      const tdMode = document.createElement("td");
      const modeBadge = document.createElement("span");
      const modeInfo = MODES[s.mode] || MODES.focus;
      modeBadge.className = "pill " + (s.mode === "short" ? "pill-green" : (s.mode === "long" ? "pill-blue" : "pill-accent"));
      modeBadge.textContent = modeInfo.label;
      tdMode.appendChild(modeBadge);

      // Thời lượng
      const tdDur = document.createElement("td");
      tdDur.className = "num";
      tdDur.textContent = `${s.duration_minutes} phút`;

      // Công việc
      const tdTask = document.createElement("td");
      tdTask.textContent = s.task_title ? s.task_title : "—";

      // Dự án
      const tdProj = document.createElement("td");
      if (s.project_name && s.project_name !== "Không phân loại") {
        const proj = state.projects.find(function (p) {
          return p.id === s.project_id || p.name === s.project_name;
        });
        tdProj.appendChild(renderProjectBadge(s.project_name, proj ? proj.color : "#d95d39"));
      } else {
        const muted = document.createElement("span");
        muted.className = "pill pill-muted";
        muted.textContent = s.project_name || "Không phân loại";
        tdProj.appendChild(muted);
      }

      // Thẻ tag
      const tdTags = document.createElement("td");
      if (Array.isArray(s.tags) && s.tags.length > 0) {
        const wrap = document.createElement("div");
        wrap.className = "todo-badges";
        s.tags.forEach(function (tagName) {
          wrap.appendChild(renderTagPill(tagName));
        });
        tdTags.appendChild(wrap);
      } else {
        tdTags.textContent = "—";
      }

      tr.appendChild(tdTime);
      tr.appendChild(tdMode);
      tr.appendChild(tdDur);
      tr.appendChild(tdTask);
      tr.appendChild(tdProj);
      tr.appendChild(tdTags);
      recentSessionsBodyEl.appendChild(tr);
    });
  }

  async function loadAnalytics() {
    showAnalyticsError("");
    const period = state.analyticsPeriod;
    const dateKey = DATE_KEY_PATTERN.test(state.analyticsDate) ? state.analyticsDate : getLocalDateKey();

    try {
      const data = await apiRequest(
        `/api/analytics?period=${encodeURIComponent(period)}&date=${encodeURIComponent(dateKey)}`
      );
      renderPeriodLabel(data);
      renderAnalyticsKpis(data);
      renderAnalyticsChart(data);
      renderProjectBreakdown(data);
      renderTagBreakdown(data);
      renderTrendAndRecommendations(data);
      renderRecentSessions(data);
    } catch (err) {
      showAnalyticsError("Không thể tải báo cáo phân tích: " + err.message);
    }
  }

  // Event Bindings
  mainTabButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      switchMainTab(btn.dataset.tab);
    });
  });

  startBtn.addEventListener("click", startTimer);
  pauseBtn.addEventListener("click", pauseTimer);
  resetBtn.addEventListener("click", resetTimer);

  modeButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      switchMode(btn.dataset.mode);
    });
  });

  decreaseBtn.addEventListener("click", function () {
    applyMinutes(state.durations[state.mode] - 1);
  });

  increaseBtn.addEventListener("click", function () {
    applyMinutes(state.durations[state.mode] + 1);
  });

  minutesInput.addEventListener("change", function () {
    applyMinutes(minutesInput.value);
  });

  minutesInput.addEventListener("keydown", function (event) {
    if (event.key === "Enter") {
      applyMinutes(minutesInput.value);
      minutesInput.blur();
    }
  });

  soundToggleBtn.addEventListener("click", function () {
    state.soundEnabled = !state.soundEnabled;
    renderSoundState();
    if (state.soundEnabled) {
      ensureAudioContext();
    }
    saveSettings({ sound_enabled: state.soundEnabled });
  });

  testSoundBtn.addEventListener("click", function () {
    playGentleChime(true);
  });

  themeToggleBtn.addEventListener("click", function () {
    state.theme = state.theme === "dark" ? "light" : "dark";
    renderTheme();
    saveSettings({ theme: state.theme });
  });

  // Attachment Events
  attachTaskSelect.addEventListener("change", function () {
    selectTaskForFocus(attachTaskSelect.value || null);
  });

  attachProjectSelect.addEventListener("change", function () {
    state.manualProjectId = attachProjectSelect.value ? Number(attachProjectSelect.value) : null;
    renderAttachment();
  });

  attachTagsInput.addEventListener("input", function () {
    renderAttachment();
  });

  clearAttachBtn.addEventListener("click", clearAttachment);

  // Tasks Events
  todoForm.addEventListener("submit", function (event) {
    event.preventDefault();
    addTaskFromForm();
  });

  taskTagsInput.addEventListener("input", function () {
    renderTagChips(taskFormTagChipsEl, taskTagsInput);
  });

  clearDoneTodosBtn.addEventListener("click", clearDoneTasks);

  filterPillButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      const nextFilter = btn.dataset.doneFilter || "all";
      if (state.taskFilterDone === nextFilter) return;
      state.taskFilterDone = nextFilter;
      filterPillButtons.forEach(function (b) {
        b.classList.toggle("active", b === btn);
      });
      refreshTasksOnly().then(function () {
        renderTasks();
      }).catch(function (err) {
        showNotice("Không thể lọc công việc: " + err.message, true);
      });
    });
  });

  taskProjectFilter.addEventListener("change", function () {
    state.taskFilterProjectId = taskProjectFilter.value || "";
    refreshTasksOnly().then(function () {
      renderTasks();
    }).catch(function (err) {
      showNotice("Không thể lọc công việc theo dự án: " + err.message, true);
    });
  });

  // News Tab — 10 Curated Guides on Focus & Pomodoro Productivity
  const NEWS_ARTICLES = [
    {
      id: 1,
      category: "pomodoro",
      categoryLabel: "Kỹ thuật Pomodoro",
      readTime: "3 phút đọc",
      title: "Quy tắc 25/5 nguyên bản: Vì sao 25 phút là điểm khởi đầu lý tưởng?",
      summary: "Khoảng thời gian 25 phút đủ ngắn để não bộ không ngại bắt đầu, nhưng đủ dài để hoàn thành một đơn vị công việc rõ ràng trước khi nghỉ 5 phút.",
      detail: "Phương pháp Pomodoro do Francesco Cirillo phát triển dựa trên nguyên tắc chia nhỏ thời gian thành các phiên tập trung không bị ngắt quãng. Khi mới áp dụng, đừng vội kéo dài lên 50–60 phút; hãy giữ 25 phút để rèn thói quen cam kết với một việc duy nhất trong suốt vòng đếm.",
      takeaway: "Áp dụng ngay: Chọn 1 việc nhỏ nhất trong danh sách và bấm bắt đầu 1 phiên 25 phút trước khi kiểm tra tin nhắn."
    },
    {
      id: 2,
      category: "pomodoro",
      categoryLabel: "Kỹ thuật Pomodoro",
      readTime: "4 phút đọc",
      title: "Xử lý gián đoạn nội bộ và ngoại cảnh theo nguyên tắc Ghi chú - Trì hoãn",
      summary: "Khi đang chạy đồng hồ mà chợt nhớ ra việc khác hoặc có người nhắn tin, việc dừng giữa chừng sẽ phá vỡ đà tập trung.",
      detail: "Thay vì chuyển tab ngay lập tức, hãy ghi nhanh ý nghĩ đó ra giấy hoặc thêm một đầu việc mới vào danh sách rồi quay lại phiên đang chạy. Với các yêu cầu từ bên ngoài không khẩn cấp, hãy hẹn phản hồi ngay sau khi hết phiên (tối đa 20–25 phút sau).",
      takeaway: "Áp dụng ngay: Tạo thói quen ghi nhanh đầu việc phát sinh vào mục Công việc thay vì làm ngay trong phiên tập trung."
    },
    {
      id: 3,
      category: "focus",
      categoryLabel: "Tập trung sâu",
      readTime: "4 phút đọc",
      title: "Chi phí chuyển đổi ngữ cảnh: Cái giá đắt của đa nhiệm",
      summary: "Mỗi lần liếc sang hộp thư hay mạng xã hội, não bộ cần trung bình 15–20 phút để khôi phục hoàn toàn độ sâu suy nghĩ ban đầu.",
      detail: "Đa nhiệm thực chất là chuyển đổi qua lại liên tục giữa các tác vụ, làm giảm chất lượng đầu ra và tăng cảm giác kiệt sức cuối ngày. Gắn mỗi phiên Pomodoro với đúng 1 công việc hoặc 1 dự án cụ thể giúp loại bỏ hoàn toàn sự mơ hồ khi làm việc.",
      takeaway: "Áp dụng ngay: Đóng các tab không liên quan và gắn rõ công việc đang làm trước khi nhấn Bắt đầu."
    },
    {
      id: 4,
      category: "pomodoro",
      categoryLabel: "Kỹ thuật Pomodoro",
      readTime: "3 phút đọc",
      title: "Nghệ thuật ước lượng số phiên Pomodoro cho từng đầu việc",
      summary: "Ước lượng số phiên giúp bạn biết trước khối lượng thực tế trong ngày và tránh ôm đồm quá nhiều mục tiêu.",
      detail: "Nếu một công việc cần hơn 4–5 phiên Pomodoro (tương đương trên 2 giờ), hãy tách nhỏ thành các bước con có thể kiểm chứng được. Sau vài ngày theo dõi giữa số phiên dự kiến và thực tế, khả năng lập kế hoạch của bạn sẽ chính xác hơn rõ rệt.",
      takeaway: "Áp dụng ngay: Đặt mức ước lượng 1–4 phiên cho mỗi công việc mới để dễ kiểm soát tiến độ trong ngày."
    },
    {
      id: 5,
      category: "energy",
      categoryLabel: "Năng suất & Năng lượng",
      readTime: "4 phút đọc",
      title: "Đừng bỏ qua giờ nghỉ ngắn 5 phút: Cách nghỉ đúng để không tụt năng lượng",
      summary: "Nghỉ ngắn bằng cách lướt mạng xã hội vẫn khiến mắt và não tiếp nhận thông tin dồn dập, không giúp phục hồi thực sự.",
      detail: "Trong 5 phút nghỉ giữa các phiên, hãy đứng dậy vươn vai, nhìn ra xa để thư giãn mắt, uống một ngụm nước hoặc hít thở sâu. Sau mỗi 4 phiên tập trung, một khoảng nghỉ dài 15–30 phút sẽ giúp tái tạo sự tỉnh táo cho chặng tiếp theo.",
      takeaway: "Áp dụng ngay: Rời màn hình trong chế độ Nghỉ ngắn và chỉ quay lại khi nghe tiếng chuông báo hết giờ."
    },
    {
      id: 6,
      category: "focus",
      categoryLabel: "Tập trung sâu",
      readTime: "5 phút đọc",
      title: "Nhóm các việc vụn vào một khung giờ riêng (Batching) kết hợp Pomodoro",
      summary: "Trả lời email, duyệt tin nhắn hay xử lý giấy tờ hành chính nên được gom chung vào 1–2 phiên cố định thay vì rải rác cả ngày.",
      detail: "Khi gom các tác vụ nhỏ có cùng tính chất vào một phiên gắn thẻ tag như 'Hành chính' hoặc 'Trao đổi', bạn giải phóng được các khung giờ vàng buổi sáng cho công việc đòi hỏi tư duy sâu.",
      takeaway: "Áp dụng ngay: Dành 1 phiên cuối buổi sáng hoặc cuối chiều chuyên xử lý các đầu việc nhỏ theo lô."
    },
    {
      id: 7,
      category: "energy",
      categoryLabel: "Năng suất & Năng lượng",
      readTime: "4 phút đọc",
      title: "Tìm khung giờ vàng sinh học của bản thân qua báo cáo tuần",
      summary: "Không phải ai cũng tỉnh táo nhất vào 8 giờ sáng; dữ liệu lịch sử phiên sẽ cho biết khi nào bạn đạt hiệu suất cao nhất.",
      detail: "Quan sát tab Báo cáo phân tích theo tuần và tháng giúp bạn nhận ra ngày nào trong tuần mình hoàn thành nhiều phiên nhất và dự án nào đang chiếm phần lớn thời gian. Từ đó, hãy xếp các việc khó nhất vào đúng nhịp năng lượng cao của bạn.",
      takeaway: "Áp dụng ngay: Kiểm tra ngày năng suất cao nhất trong tuần ở tab Báo cáo phân tích để sắp lịch cho tuần tới."
    },
    {
      id: 8,
      category: "focus",
      categoryLabel: "Tập trung sâu",
      readTime: "3 phút đọc",
      title: "Quy tắc 2 phút khởi động: Vượt qua sự trì hoãn trước khi bấm giờ",
      summary: "Cảm giác ngại ngần thường đến từ việc hình dung công việc quá lớn, không phải từ bản thân công việc đó.",
      detail: "Hãy tự nhủ mình chỉ cần mở tài liệu và làm trong 1 phiên Pomodoro đầu tiên với tiêu chuẩn vừa đủ. Một khi bánh xe đã lăn qua 5 phút đầu tiên, lực cản tâm lý sẽ giảm mạnh và bạn dễ dàng đi hết phiên.",
      takeaway: "Áp dụng ngay: Nếu thấy quá nản, hãy chỉnh thời lượng phiên xuống 15 phút để tạo đà bắt đầu."
    },
    {
      id: 9,
      category: "pomodoro",
      categoryLabel: "Kỹ thuật Pomodoro",
      readTime: "4 phút đọc",
      title: "Phân loại công việc theo Dự án và Thẻ tag để nhìn rõ bức tranh thời gian",
      summary: "Làm việc chăm chỉ nhưng không đo lường theo dự án dễ dẫn tới bận rộn cả ngày mà mục tiêu chính vẫn dậm chân.",
      detail: "Gắn dự án (ví dụ: Phát triển sản phẩm, Học tập) và thẻ tag (ví dụ: Python, Tài liệu, Họp) cho mỗi phiên giúp cuối tuần bạn biết chính xác tỷ lệ thời gian đang chảy vào đâu và điều chỉnh kịp thời.",
      takeaway: "Áp dụng ngay: Phân loại lại danh sách công việc bằng Dự án và Thẻ tag trước khi bắt đầu ngày làm việc."
    },
    {
      id: 10,
      category: "energy",
      categoryLabel: "Năng suất & Năng lượng",
      readTime: "4 phút đọc",
      title: "Nghi thức kết thúc ngày làm việc: Tổng kết phiên và dọn đường cho ngày mai",
      summary: "Dành 5 phút cuối ngày rà soát lại các phiên đã hoàn thành giúp giảm căng thẳng và tránh mang việc vào giấc ngủ.",
      detail: "Khi kết thúc ngày, hãy đánh dấu hoàn thành những việc đã xong, xem nhanh tổng số phiên hôm nay và chọn sẵn 1–2 việc ưu tiên cho sáng hôm sau. Sáng hôm sau bạn chỉ việc mở đồng hồ lên và bắt đầu ngay không cần suy nghĩ.",
      takeaway: "Áp dụng ngay: Cuối ngày, xem lại số chấm phiên hôm nay và chọn trước công việc đầu tiên cho ngày mai."
    }
  ];

  function renderNews() {
    if (!newsGridEl) return;
    const activeCategory = state.newsCategory || "all";
    const items = activeCategory === "all"
      ? NEWS_ARTICLES
      : NEWS_ARTICLES.filter(function (item) {
          return item.category === activeCategory;
        });

    if (newsMetaEl) {
      newsMetaEl.textContent = `Đang hiển thị ${items.length}/${NEWS_ARTICLES.length} bài viết`;
    }

    newsGridEl.innerHTML = "";
    items.forEach(function (article) {
      const isExpanded = state.expandedNewsIds.has(article.id);
      const card = document.createElement("article");
      card.className = "news-card";

      const top = document.createElement("div");
      top.className = "news-card-top";

      const metaLeft = document.createElement("div");
      metaLeft.className = "news-card-meta";

      const indexBadge = document.createElement("span");
      indexBadge.className = "news-index";
      indexBadge.textContent = "#" + String(article.id).padStart(2, "0");

      const pill = document.createElement("span");
      pill.className = "pill " + (
        article.category === "pomodoro"
          ? "pill-accent"
          : article.category === "focus"
            ? "pill-blue"
            : "pill-green"
      );
      pill.textContent = article.categoryLabel;

      metaLeft.appendChild(indexBadge);
      metaLeft.appendChild(pill);

      const readTime = document.createElement("span");
      readTime.className = "news-read-time";
      readTime.textContent = article.readTime;

      top.appendChild(metaLeft);
      top.appendChild(readTime);

      const title = document.createElement("h2");
      title.className = "news-title";
      title.textContent = article.title;

      const summary = document.createElement("p");
      summary.className = "news-summary";
      summary.textContent = article.summary;

      const detailBox = document.createElement("div");
      detailBox.className = "news-detail";
      detailBox.hidden = !isExpanded;

      const detailText = document.createElement("p");
      detailText.textContent = article.detail;

      const takeaway = document.createElement("div");
      takeaway.className = "news-takeaway";
      takeaway.textContent = article.takeaway;

      detailBox.appendChild(detailText);
      detailBox.appendChild(takeaway);

      const actions = document.createElement("div");
      actions.className = "news-card-actions";

      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      toggleBtn.className = "news-toggle-btn";
      toggleBtn.setAttribute("aria-expanded", String(isExpanded));
      toggleBtn.textContent = isExpanded ? "Thu gọn" : "Đọc hướng dẫn chi tiết";
      toggleBtn.addEventListener("click", function () {
        if (state.expandedNewsIds.has(article.id)) {
          state.expandedNewsIds.delete(article.id);
        } else {
          state.expandedNewsIds.add(article.id);
        }
        renderNews();
      });

      actions.appendChild(toggleBtn);

      card.appendChild(top);
      card.appendChild(title);
      card.appendChild(summary);
      card.appendChild(detailBox);
      card.appendChild(actions);
      newsGridEl.appendChild(card);
    });
  }

  newsFilterButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      const nextCat = btn.dataset.newsCategory || "all";
      if (state.newsCategory === nextCat) return;
      state.newsCategory = nextCat;
      newsFilterButtons.forEach(function (b) {
        b.classList.toggle("active", b === btn);
      });
      renderNews();
    });
  });

  // Analytics Events
  periodButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      const nextPeriod = btn.dataset.period === "month" ? "month" : "week";
      if (state.analyticsPeriod === nextPeriod) return;
      state.analyticsPeriod = nextPeriod;
      periodButtons.forEach(function (b) {
        b.classList.toggle("active", b === btn);
      });
      loadAnalytics();
    });
  });

  analyticsDateInput.value = state.analyticsDate;
  analyticsDateInput.addEventListener("change", function () {
    if (DATE_KEY_PATTERN.test(analyticsDateInput.value)) {
      state.analyticsDate = analyticsDateInput.value;
      loadAnalytics();
    }
  });

  analyticsTodayBtn.addEventListener("click", function () {
    const today = getLocalDateKey();
    state.analyticsDate = today;
    analyticsDateInput.value = today;
    loadAnalytics();
  });

  analyticsRefreshBtn.addEventListener("click", function () {
    loadAnalytics();
  });

  // Keyboard Shortcuts (ignored inside INPUT, TEXTAREA, SELECT, contentEditable)
  document.addEventListener("keydown", function (event) {
    const target = event.target;
    const tag = target && target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (target && target.isContentEditable)) {
      return;
    }

    if (event.code === "Space") {
      event.preventDefault();
      if (isRunning) {
        pauseTimer();
      } else {
        startTimer();
      }
    } else if (event.key === "r" || event.key === "R") {
      event.preventDefault();
      resetTimer();
    }
  });

  // Accurate background-tab timer catch-up
  document.addEventListener("visibilitychange", function () {
    if (!document.hidden && isRunning) {
      onTick();
    }
  });

  // Initialize from Backend API
  async function init() {
    renderTheme();
    renderSoundState();
    renderMode();
    renderTodayStats();

    try {
      const settings = await apiRequest("/api/settings");
      if (settings) {
        state.durations.focus = clampMinutes(settings.focus_minutes, MODES.focus.defaultMinutes);
        state.durations.short = clampMinutes(settings.short_minutes, MODES.short.defaultMinutes);
        state.durations.long = clampMinutes(settings.long_minutes, MODES.long.defaultMinutes);
        state.soundEnabled = Boolean(settings.sound_enabled);
        state.theme = settings.theme === "dark" ? "dark" : "light";

        totalMs = state.durations[state.mode] * 60 * 1000;
        remainingMs = totalMs;
        renderTheme();
        renderSoundState();
        renderMode();
      }
    } catch (err) {
      showNotice("Không thể tải cài đặt từ máy chủ: " + err.message, true);
    }

    await refreshWorkspaceData();
  }

  init();
})();
