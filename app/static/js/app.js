(() => {
    "use strict";

    const MAX_HISTORY = 10;
    const HISTORY_KEY = "crm-remark-validator-history-v1";
    const THEME_KEY = "crm-remark-validator-theme";

    const $ = (id) => document.getElementById(id);
    const remarkInput = $("remarkInput");
    const validateButton = $("validateButton");
    const clearButton = $("clearButton");
    const charCount = $("charCount");
    const emptyState = $("emptyState");
    const errorState = $("errorState");
    const resultContent = $("resultContent");
    const copyResultButton = $("copyResultButton");
    const maxChars = Number(document.body.dataset.maxChars || 2000);

    let lastResult = null;

    function setTheme(theme) {
        if (theme === "dark") {
            document.body.dataset.theme = "dark";
            $("themeIcon").textContent = "☀";
        } else {
            delete document.body.dataset.theme;
            $("themeIcon").textContent = "◐";
        }
        localStorage.setItem(THEME_KEY, theme);
    }

    function initTheme() {
        const saved = localStorage.getItem(THEME_KEY);
        const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
        setTheme(saved || (prefersDark ? "dark" : "light"));
    }

    function updateCharCount() {
        const count = remarkInput.value.length;
        charCount.textContent = `${count} / ${maxChars}`;
        charCount.style.color = count > maxChars * 0.9 ? "var(--needs)" : "";
    }

    function setLoading(loading) {
        validateButton.disabled = loading;
        validateButton.classList.toggle("loading", loading);
        validateButton.querySelector(".button-label").textContent = loading ? "Validating…" : "Validate remark";
    }

    function showView(name) {
        emptyState.classList.toggle("hidden", name !== "empty");
        errorState.classList.toggle("hidden", name !== "error");
        resultContent.classList.toggle("hidden", name !== "result");
        copyResultButton.classList.toggle("hidden", name !== "result");
    }

    function showToast(message) {
        const toast = $("toast");
        toast.textContent = message;
        toast.classList.add("show");
        window.clearTimeout(showToast.timer);
        showToast.timer = window.setTimeout(() => toast.classList.remove("show"), 1800);
    }

    async function copyText(text) {
        try {
            await navigator.clipboard.writeText(text);
            showToast("Copied to clipboard");
        } catch (_) {
            const temp = document.createElement("textarea");
            temp.value = text;
            temp.style.position = "fixed";
            temp.style.opacity = "0";
            document.body.appendChild(temp);
            temp.select();
            document.execCommand("copy");
            temp.remove();
            showToast("Copied to clipboard");
        }
    }

    function setStatusChip(element, ready, text) {
        element.classList.remove("checking", "ready", "unavailable");
        element.classList.add(ready ? "ready" : "unavailable");
        const dot = element.querySelector(".status-dot");
        element.textContent = "";
        element.appendChild(dot);
        element.appendChild(document.createTextNode(text));
    }

    async function loadHealth() {
        try {
            const response = await fetch("/api/v1/health", { headers: { "Accept": "application/json" } });
            if (!response.ok) throw new Error("Health endpoint failed");
            const data = await response.json();
            setStatusChip($("modelStatusChip"), data.model_ready, data.model_ready ? "Model: ready" : "Model: missing");
            setStatusChip($("gptStatusChip"), data.gpt_configured, data.gpt_configured ? "GPT: ready" : "GPT: fallback");
            $("modelStatusChip").title = data.model_message || "";
            $("gptStatusChip").title = data.gpt_configured
                ? "GPT suggestions are configured."
                : "OPENAI_API_KEY is not configured; safe local fallback suggestions will be used.";
        } catch (error) {
            setStatusChip($("modelStatusChip"), false, "API: unavailable");
            setStatusChip($("gptStatusChip"), false, "GPT: unknown");
        }
    }

    function labelClass(label) {
        if (label === "VALID") return "valid";
        if (label === "NEEDS_IMPROVEMENT") return "needs";
        return "invalid";
    }

    function prettyLabel(label) {
        return label === "NEEDS_IMPROVEMENT" ? "NEEDS IMPROVEMENT" : label;
    }

    function prettySource(source) {
        const names = {
            rule_engine: "Rule engine",
            zero_shot_deberta: "Zero-shot DeBERTa",
            gpt_4o: "GPT-4o",
            fallback: "Local fallback",
            disabled: "Disabled"
        };
        return names[source] || source || "—";
    }

    function percent(value) {
        const number = Math.max(0, Math.min(1, Number(value || 0)));
        return `${(number * 100).toFixed(1)}%`;
    }

    function setScore(prefix, value) {
        const pct = Math.max(0, Math.min(100, Number(value || 0) * 100));
        $(`score${prefix}Text`).textContent = `${pct.toFixed(1)}%`;
        $(`score${prefix}Bar`).style.width = `${pct}%`;
    }

    function renderSuggestions(suggestions) {
        const grid = $("suggestionsGrid");
        grid.textContent = "";

        if (!suggestions || suggestions.length === 0) {
            const p = document.createElement("p");
            p.className = "muted";
            p.textContent = "Suggestions were disabled for this request.";
            grid.appendChild(p);
            return;
        }

        suggestions.slice(0, 2).forEach((suggestion, index) => {
            const card = document.createElement("article");
            card.className = "suggestion-card";

            const top = document.createElement("div");
            top.className = "suggestion-top";

            const number = document.createElement("span");
            number.className = "suggestion-number";
            number.textContent = String(index + 1);

            const actions = document.createElement("div");
            actions.className = "suggestion-actions";

            const useButton = document.createElement("button");
            useButton.className = "mini-button";
            useButton.type = "button";
            useButton.textContent = "Use";
            useButton.addEventListener("click", () => {
                remarkInput.value = suggestion;
                updateCharCount();
                remarkInput.focus();
                showToast("Suggestion moved to input");
            });

            const copyButton = document.createElement("button");
            copyButton.className = "mini-button";
            copyButton.type = "button";
            copyButton.textContent = "Copy";
            copyButton.addEventListener("click", () => copyText(suggestion));

            actions.append(useButton, copyButton);
            top.append(number, actions);

            const text = document.createElement("p");
            text.className = "suggestion-text";
            text.textContent = suggestion;

            card.append(top, text);
            grid.appendChild(card);
        });
    }

    function renderResult(data) {
        lastResult = data;
        showView("result");
        $("resultSubtitle").textContent = `Request ${data.request_id}`;

        const badge = $("classificationBadge");
        badge.className = `classification-badge ${labelClass(data.classification)}`;
        badge.textContent = prettyLabel(data.classification);
        $("confidenceValue").textContent = percent(data.confidence);
        $("classifiedBy").textContent = prettySource(data.classified_by);
        $("processingTime").textContent = `${Number(data.processing_ms).toFixed(0)} ms`;
        $("reasonCode").textContent = data.reason_code;
        $("reasonText").textContent = data.reason;

        if (data.scores) {
            $("scoreSection").classList.remove("hidden");
            setScore("Valid", data.scores.valid);
            setScore("Needs", data.scores.needs_improvement);
            setScore("Invalid", data.scores.invalid);
        } else {
            $("scoreSection").classList.add("hidden");
        }

        const matched = Boolean(data.rule_engine && data.rule_engine.matched);
        const ruleStatus = $("ruleStatus");
        ruleStatus.classList.toggle("blocked", matched);
        ruleStatus.textContent = matched ? "Blocked" : "Passed";
        $("ruleDetail").textContent = matched
            ? `${data.rule_engine.rule_code}: ${data.rule_engine.reason}`
            : "No blocking deterministic rule matched; the remark was sent to the semantic classifier.";

        $("suggestionSource").textContent = `Source: ${prettySource(data.suggestion_source)}`;
        renderSuggestions(data.suggestions);
        addHistory(data);
    }

    function renderError(status, payload) {
        showView("error");
        const title = status === 503 ? "Model is not ready" : "Validation failed";
        $("errorTitle").textContent = title;
        $("errorMessage").textContent = payload.message || payload.detail || "The API could not validate this remark.";
        const command = $("errorCommand");
        if (status === 503 || payload.error === "MODEL_UNAVAILABLE") {
            command.textContent = "python scripts/download_model.py";
            command.classList.remove("hidden");
        } else {
            command.classList.add("hidden");
        }
    }

    async function validateRemark() {
        const remark = remarkInput.value.trim();
        if (!remark) {
            remarkInput.focus();
            showToast("Enter a CRM remark first");
            return;
        }

        setLoading(true);
        try {
            const response = await fetch("/api/v1/validate", {
                method: "POST",
                headers: { "Content-Type": "application/json", "Accept": "application/json" },
                body: JSON.stringify({ remark, generate_suggestions: true })
            });
            const payload = await response.json().catch(() => ({}));
            if (!response.ok) {
                renderError(response.status, payload);
                return;
            }
            renderResult(payload);
        } catch (error) {
            renderError(0, { message: "Could not connect to the FastAPI service. Check that the server is running." });
        } finally {
            setLoading(false);
        }
    }

    function getHistory() {
        try {
            const data = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
            return Array.isArray(data) ? data : [];
        } catch (_) {
            return [];
        }
    }

    function saveHistory(items) {
        localStorage.setItem(HISTORY_KEY, JSON.stringify(items.slice(0, MAX_HISTORY)));
    }

    function addHistory(data) {
        const items = getHistory();
        const record = {
            id: data.request_id,
            timestamp: data.timestamp_utc,
            remark: data.normalized_remark,
            classification: data.classification,
            confidence: data.confidence
        };
        const filtered = items.filter((item) => item.id !== record.id);
        filtered.unshift(record);
        saveHistory(filtered);
        renderHistory();
    }

    function renderHistory() {
        const items = getHistory();
        const empty = $("historyEmpty");
        const wrap = $("historyTableWrap");
        const body = $("historyBody");
        body.textContent = "";

        if (items.length === 0) {
            empty.classList.remove("hidden");
            wrap.classList.add("hidden");
            return;
        }

        empty.classList.add("hidden");
        wrap.classList.remove("hidden");

        items.forEach((item) => {
            const row = document.createElement("tr");
            const dateCell = document.createElement("td");
            const date = new Date(item.timestamp);
            dateCell.textContent = Number.isNaN(date.getTime()) ? "—" : date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

            const remarkCell = document.createElement("td");
            remarkCell.className = "history-remark";
            remarkCell.title = item.remark;
            remarkCell.textContent = item.remark;

            const labelCell = document.createElement("td");
            const label = document.createElement("span");
            label.className = `history-label ${labelClass(item.classification)}`;
            label.textContent = prettyLabel(item.classification);
            labelCell.appendChild(label);

            const confidenceCell = document.createElement("td");
            confidenceCell.textContent = percent(item.confidence);

            const actionCell = document.createElement("td");
            const rerun = document.createElement("button");
            rerun.type = "button";
            rerun.className = "mini-button";
            rerun.textContent = "Re-run";
            rerun.addEventListener("click", () => {
                remarkInput.value = item.remark;
                updateCharCount();
                remarkInput.scrollIntoView({ behavior: "smooth", block: "center" });
                window.setTimeout(validateRemark, 250);
            });
            actionCell.appendChild(rerun);

            row.append(dateCell, remarkCell, labelCell, confidenceCell, actionCell);
            body.appendChild(row);
        });
    }

    function formatResultForCopy(data) {
        const suggestions = (data.suggestions || []).map((text, i) => `${i + 1}. ${text}`).join("\n");
        return [
            `Remark: ${data.normalized_remark}`,
            `Classification: ${prettyLabel(data.classification)}`,
            `Confidence: ${percent(data.confidence)} (POC, uncalibrated)`,
            `Reason: ${data.reason}`,
            suggestions ? `Suggestions:\n${suggestions}` : ""
        ].filter(Boolean).join("\n");
    }

    // ── Mode Switcher (Single vs Bulk File) ──
    const singleViewTab = $("singleViewTab");
    const bulkViewTab = $("bulkViewTab");
    const singleViewContainer = $("singleViewContainer");
    const bulkViewContainer = $("bulkViewContainer");

    function setViewMode(mode) {
        const isSingle = mode === "single";
        singleViewTab.classList.toggle("active", isSingle);
        singleViewTab.setAttribute("aria-selected", isSingle ? "true" : "false");
        bulkViewTab.classList.toggle("active", !isSingle);
        bulkViewTab.setAttribute("aria-selected", isSingle ? "false" : "true");

        singleViewContainer.classList.toggle("hidden", !isSingle);
        bulkViewContainer.classList.toggle("hidden", isSingle);
        copyResultButton.classList.toggle("hidden", !isSingle || !lastResult);

        $("resultSubtitle").textContent = isSingle
            ? (lastResult ? `Request ${lastResult.request_id}` : "Run a remark to see the quality decision and suggestions.")
            : "Upload an Excel (.xlsx, .xls) or CSV file with 1,000+ remarks.";
    }

    singleViewTab.addEventListener("click", () => setViewMode("single"));
    bulkViewTab.addEventListener("click", () => setViewMode("bulk"));

    // ── Bulk File Upload & Processing ──
    const fileDropzone = $("fileDropzone");
    const fileInput = $("fileInput");
    const fileConfigCard = $("fileConfigCard");
    const bulkSetupState = $("bulkSetupState");
    const selectedFileName = $("selectedFileName");
    const selectedFileMeta = $("selectedFileMeta");
    const removeFileBtn = $("removeFileBtn");
    const columnSelect = $("columnSelect");
    const formatSelect = $("formatSelect");
    const processFileButton = $("processFileButton");
    const bulkLoadingState = $("bulkLoadingState");
    const bulkResultState = $("bulkResultState");
    const bulkResultFileName = $("bulkResultFileName");
    const bulkResultTime = $("bulkResultTime");
    const downloadFileButton = $("downloadFileButton");
    const bulkResetButton = $("bulkResetButton");

    let currentSelectedFile = null;
    let processedFilePayload = null;

    function resetBulkSetup() {
        currentSelectedFile = null;
        processedFilePayload = null;
        fileInput.value = "";
        fileDropzone.classList.remove("hidden");
        fileConfigCard.classList.add("hidden");
        bulkSetupState.classList.remove("hidden");
        bulkLoadingState.classList.add("hidden");
        bulkResultState.classList.add("hidden");
    }

    async function handleFileSelected(file) {
        if (!file) return;
        currentSelectedFile = file;

        // Show inspecting state
        selectedFileName.textContent = file.name;
        selectedFileMeta.textContent = "Inspecting columns and row count…";
        fileDropzone.classList.add("hidden");
        fileConfigCard.classList.remove("hidden");

        const formData = new FormData();
        formData.append("file", file);

        try {
            const response = await fetch("/api/v1/validate/file/inspect", {
                method: "POST",
                body: formData
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Failed to inspect file");

            selectedFileMeta.textContent = `${data.row_count.toLocaleString()} rows detected`;
            columnSelect.innerHTML = "";

            data.columns.forEach((col) => {
                const opt = document.createElement("option");
                opt.value = col;
                opt.textContent = col;
                if (col === data.detected_column) opt.selected = true;
                columnSelect.appendChild(opt);
            });
        } catch (err) {
            showToast(err.message || "Failed to read file");
            resetBulkSetup();
        }
    }

    fileInput.addEventListener("change", (e) => {
        if (e.target.files && e.target.files[0]) {
            handleFileSelected(e.target.files[0]);
        }
    });

    fileDropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        fileDropzone.classList.add("dragover");
    });

    fileDropzone.addEventListener("dragleave", () => {
        fileDropzone.classList.remove("dragover");
    });

    fileDropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        fileDropzone.classList.remove("dragover");
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            handleFileSelected(e.dataTransfer.files[0]);
        }
    });

    removeFileBtn.addEventListener("click", resetBulkSetup);
    bulkResetButton.addEventListener("click", resetBulkSetup);

    function triggerFileDownload(base64Data, filename, format) {
        const contentType = format === "xlsx"
            ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            : "text/csv;charset=utf-8;";

        const byteCharacters = atob(base64Data);
        const byteArrays = [];
        for (let offset = 0; offset < byteCharacters.length; offset += 512) {
            const slice = byteCharacters.slice(offset, offset + 512);
            const byteNumbers = new Array(slice.length);
            for (let i = 0; i < slice.length; i++) {
                byteNumbers[i] = slice.charCodeAt(i);
            }
            byteArrays.push(new Uint8Array(byteNumbers));
        }

        const blob = new Blob(byteArrays, { type: contentType });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 1500);
        showToast("Download started");
    }

    function renderBulkPreview(previewColumns, previewRows) {
        const thead = $("bulkPreviewHead");
        const tbody = $("bulkPreviewBody");
        thead.innerHTML = "";
        tbody.innerHTML = "";

        if (!previewRows || previewRows.length === 0) return;

        const headerRow = document.createElement("tr");
        previewColumns.forEach((col) => {
            const th = document.createElement("th");
            th.textContent = col;
            headerRow.appendChild(th);
        });
        thead.appendChild(headerRow);

        previewRows.forEach((row) => {
            const tr = document.createElement("tr");
            previewColumns.forEach((col) => {
                const td = document.createElement("td");
                const val = row[col] !== undefined && row[col] !== null ? String(row[col]) : "";

                if (col === "Validation Result") {
                    const badge = document.createElement("span");
                    const cls = val === "Valid" ? "valid" : (val === "Needs Improvement" ? "needs" : "invalid");
                    badge.className = `preview-badge ${cls}`;
                    badge.textContent = val;
                    td.appendChild(badge);
                } else if (col === "Confidence") {
                    const num = Number(val);
                    td.textContent = Number.isNaN(num) ? val : `${(num * 100).toFixed(1)}%`;
                } else {
                    td.textContent = val;
                    td.title = val;
                }
                tr.appendChild(td);
            });
            tbody.appendChild(tr);
        });
    }

    async function processBulkFile() {
        if (!currentSelectedFile) return;

        bulkSetupState.classList.add("hidden");
        bulkLoadingState.classList.remove("hidden");
        bulkResultState.classList.add("hidden");

        const formData = new FormData();
        formData.append("file", currentSelectedFile);
        if (columnSelect.value) formData.append("column_name", columnSelect.value);
        formData.append("output_format", formatSelect.value);

        try {
            const response = await fetch("/api/v1/validate/file", {
                method: "POST",
                body: formData
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Validation failed");

            processedFilePayload = data;

            // Update stats
            $("statTotal").textContent = data.row_count.toLocaleString();
            $("statValid").textContent = data.valid_count.toLocaleString();
            $("statNeeds").textContent = data.needs_improvement_count.toLocaleString();
            $("statInvalid").textContent = data.invalid_count.toLocaleString();

            bulkResultFileName.textContent = data.download_filename;
            bulkResultTime.textContent = `Processed ${data.row_count.toLocaleString()} rows in ${(data.processing_ms / 1000).toFixed(2)}s`;

            renderBulkPreview(data.preview_columns, data.preview_rows);

            bulkLoadingState.classList.add("hidden");
            bulkResultState.classList.remove("hidden");
            showToast("Bulk file processed successfully!");
        } catch (err) {
            showToast(err.message || "Failed to process file");
            bulkLoadingState.classList.add("hidden");
            bulkSetupState.classList.remove("hidden");
        }
    }

    processFileButton.addEventListener("click", processBulkFile);
    downloadFileButton.addEventListener("click", () => {
        if (processedFilePayload && processedFilePayload.file_base64) {
            triggerFileDownload(
                processedFilePayload.file_base64,
                processedFilePayload.download_filename,
                processedFilePayload.output_format
            );
        }
    });

    document.querySelectorAll(".sample-button").forEach((button) => {
        button.addEventListener("click", () => {
            remarkInput.value = button.dataset.remark || "";
            updateCharCount();
            remarkInput.focus();
        });
    });

    remarkInput.addEventListener("input", updateCharCount);
    remarkInput.addEventListener("keydown", (event) => {
        if (event.ctrlKey && event.key === "Enter") {
            event.preventDefault();
            validateRemark();
        }
    });
    validateButton.addEventListener("click", validateRemark);
    clearButton.addEventListener("click", () => {
        remarkInput.value = "";
        updateCharCount();
        lastResult = null;
        $("resultSubtitle").textContent = "Run a remark to see the quality decision and suggestions.";
        showView("empty");
        remarkInput.focus();
    });
    copyResultButton.addEventListener("click", () => {
        if (lastResult) copyText(formatResultForCopy(lastResult));
    });
    $("clearHistoryButton").addEventListener("click", () => {
        localStorage.removeItem(HISTORY_KEY);
        renderHistory();
        showToast("History cleared");
    });
    $("themeToggle").addEventListener("click", () => {
        setTheme(document.body.dataset.theme === "dark" ? "light" : "dark");
    });

    initTheme();
    updateCharCount();
    renderHistory();
    showView("empty");
    loadHealth();
})();

/* ═══════════════════════════════════════════════════════════════
   TYPING ASSIST MODULE — real-time spell, hints, completions
   ═══════════════════════════════════════════════════════════════ */
(() => {
    "use strict";

    // ── DOM refs ──────────────────────────────────────────────────────────────
    const textarea        = document.getElementById("remarkInput");
    const spellOverlay    = document.getElementById("spellOverlay");
    const hintsContainer  = document.getElementById("assistHints");
    const completionBox   = document.getElementById("assistCompletions");
    const completionList  = document.getElementById("assistCompletionList");

    if (!textarea || !spellOverlay || !hintsContainer || !completionBox) return;

    // ── State ─────────────────────────────────────────────────────────────────
    let spellTimer = null;
    let hintTimer  = null;
    let compTimer  = null;
    let lastSpellText = null;
    let lastHintText  = null;
    let lastCompText  = null;
    let currentCompletions = [];
    let selectedCompIdx = -1;

    // ── Debounce helper ───────────────────────────────────────────────────────
    function debounce(fn, ms) {
        let t;
        return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
    }

    // ── POST helper ───────────────────────────────────────────────────────────
    async function postAssist(endpoint, text) {
        try {
            const res = await fetch(`/api/v1/assist/${endpoint}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text }),
            });
            if (!res.ok) return null;
            return await res.json();
        } catch (_) {
            return null;
        }
    }

    // ══════════════════════════════════════════════════════════════════════════
    // LAYER 1 — SPELL CHECK  (red wavy underline overlay)
    // ══════════════════════════════════════════════════════════════════════════

    function escapeHtml(s) {
        return s
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    function buildOverlayHtml(text, errors) {
        if (!errors || errors.length === 0) return escapeHtml(text).replace(/\n/g, "<br>");

        // Sort errors by offset ascending
        const sorted = [...errors].sort((a, b) => a.offset - b.offset);
        let result = "";
        let cursor = 0;

        for (const err of sorted) {
            if (err.offset < cursor) continue; // overlapping — skip
            // Text before error
            result += escapeHtml(text.slice(cursor, err.offset)).replace(/\n/g, "<br>");
            // Error word with wavy underline
            const word = escapeHtml(text.slice(err.offset, err.offset + err.length));
            result += `<span class="spell-mark" title="Possible misspelling: ${escapeHtml(err.suggestions.slice(0, 3).join(", ") || "no suggestions")}">${word}</span>`;
            cursor = err.offset + err.length;
        }

        // Remaining text
        result += escapeHtml(text.slice(cursor)).replace(/\n/g, "<br>");
        return result;
    }

    function syncOverlayScroll() {
        spellOverlay.scrollTop = textarea.scrollTop;
        spellOverlay.scrollLeft = textarea.scrollLeft;
    }

    function renderSpellOverlay(text, errors) {
        spellOverlay.innerHTML = buildOverlayHtml(text, errors);
        syncOverlayScroll();
    }

    const runSpellCheck = debounce(async (text) => {
        if (text === lastSpellText) return;
        lastSpellText = text;

        if (!text.trim()) {
            spellOverlay.innerHTML = "";
            return;
        }

        const data = await postAssist("spell", text);
        if (data && data.spell_errors !== undefined) {
            renderSpellOverlay(text, data.spell_errors);
        }
    }, 500);

    // ══════════════════════════════════════════════════════════════════════════
    // LAYER 2 — CONTEXT HINTS  (badge pills row)
    // ══════════════════════════════════════════════════════════════════════════

    const HINT_ICONS = {
        missing_outcome:     "⚠",
        missing_next_action: "⚠",
        missing_date:        "📅",
        too_brief:           "✏",
    };

    function renderHints(hints) {
        // Fade out existing badges
        hintsContainer.innerHTML = "";

        if (!hints || hints.length === 0) return;

        hints.forEach(hint => {
            const badge = document.createElement("span");
            badge.className = `hint-badge ${hint.severity}`;
            badge.title = hint.message;

            const icon = document.createElement("span");
            icon.className = "hint-badge-icon";
            icon.textContent = HINT_ICONS[hint.type] || "•";

            badge.appendChild(icon);
            badge.appendChild(document.createTextNode(" " + hint.message));
            hintsContainer.appendChild(badge);
        });
    }

    const runHintCheck = debounce(async (text) => {
        if (text === lastHintText) return;
        lastHintText = text;

        if (!text.trim() || text.trim().split(/\s+/).length < 5) {
            hintsContainer.innerHTML = "";
            return;
        }

        const data = await postAssist("hint", text);
        if (data && data.context_hints !== undefined) {
            renderHints(data.context_hints);
        }
    }, 600);

    // ══════════════════════════════════════════════════════════════════════════
    // LAYER 3 — COMPLETIONS  (clickable suggestion cards)
    // ══════════════════════════════════════════════════════════════════════════

    function applyCompletion(suggestionText) {
        textarea.value = suggestionText;
        textarea.dispatchEvent(new Event("input"));  // trigger char count + assist
        textarea.focus();
        // Move cursor to the end
        textarea.setSelectionRange(suggestionText.length, suggestionText.length);
        clearCompletions();
    }

    function clearCompletions() {
        completionBox.classList.remove("visible");
        completionList.innerHTML = "";
        currentCompletions = [];
        selectedCompIdx = -1;
    }

    function renderCompletions(completions) {
        completionList.innerHTML = "";
        currentCompletions = completions || [];
        selectedCompIdx = -1;

        if (!currentCompletions.length) {
            clearCompletions();
            return;
        }

        completionBox.classList.add("visible");

        currentCompletions.forEach((item, idx) => {
            const row = document.createElement("div");
            row.className = "assist-completion-item";
            row.dataset.idx = String(idx);
            row.setAttribute("tabindex", "0");
            row.setAttribute("role", "option");
            row.setAttribute("aria-label", item.text);

            const textEl = document.createElement("span");
            textEl.className = "assist-completion-text";
            textEl.textContent = item.text;

            const actions = document.createElement("div");
            actions.className = "assist-completion-actions";

            const keyHint = document.createElement("span");
            keyHint.className = "assist-completion-key";
            keyHint.textContent = idx === 0 ? "Tab" : `Alt+${idx + 1}`;

            const useBtn = document.createElement("button");
            useBtn.className = "assist-use-btn";
            useBtn.type = "button";
            useBtn.textContent = "Use";
            useBtn.addEventListener("click", (e) => {
                e.stopPropagation();
                applyCompletion(item.text);
            });

            actions.append(keyHint, useBtn);
            row.append(textEl, actions);

            row.addEventListener("click", () => applyCompletion(item.text));
            row.addEventListener("keydown", (e) => {
                if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    applyCompletion(item.text);
                }
            });

            completionList.appendChild(row);
        });
    }

    const runCompletions = debounce(async (text) => {
        if (text === lastCompText) return;
        lastCompText = text;

        const words = text.trim().split(/\s+/).filter(Boolean);
        if (words.length < 3) {
            clearCompletions();
            return;
        }

        const data = await postAssist("complete", text);
        if (data && data.completions !== undefined) {
            renderCompletions(data.completions);
        }
    }, 900);

    // ══════════════════════════════════════════════════════════════════════════
    // EVENT WIRING
    // ══════════════════════════════════════════════════════════════════════════

    textarea.addEventListener("input", () => {
        const text = textarea.value;
        runSpellCheck(text);
        runHintCheck(text);
        runCompletions(text);
    });

    textarea.addEventListener("scroll", syncOverlayScroll);

    // Clear assist when input is emptied (e.g. "Clear" button)
    const observer = new MutationObserver(() => {
        if (textarea.value === "") {
            spellOverlay.innerHTML = "";
            hintsContainer.innerHTML = "";
            clearCompletions();
            lastSpellText = null;
            lastHintText  = null;
            lastCompText  = null;
        }
    });
    // We can't observe value directly — watch for programmatic clears via the clear button
    document.getElementById("clearButton")?.addEventListener("click", () => {
        spellOverlay.innerHTML = "";
        hintsContainer.innerHTML = "";
        clearCompletions();
        lastSpellText = null;
        lastHintText  = null;
        lastCompText  = null;
    });

    // Tab to accept first completion; Alt+N for Nth
    textarea.addEventListener("keydown", (e) => {
        if (currentCompletions.length === 0) return;

        if (e.key === "Tab") {
            e.preventDefault();
            applyCompletion(currentCompletions[0].text);
            return;
        }

        if (e.altKey && e.key >= "1" && e.key <= "9") {
            const idx = parseInt(e.key, 10) - 1;
            if (idx < currentCompletions.length) {
                e.preventDefault();
                applyCompletion(currentCompletions[idx].text);
            }
            return;
        }

        // Escape dismisses completions
        if (e.key === "Escape") {
            clearCompletions();
        }
    });

    // Dismiss completions on outside click
    document.addEventListener("click", (e) => {
        if (!completionBox.contains(e.target) && e.target !== textarea) {
            clearCompletions();
        }
    });

    // Sync overlay font/padding/bg with textarea so underlines align perfectly
    function syncOverlayStyle() {
        const style = window.getComputedStyle(textarea);
        spellOverlay.style.padding     = style.padding;
        spellOverlay.style.fontSize    = style.fontSize;
        spellOverlay.style.lineHeight  = style.lineHeight;
        spellOverlay.style.fontFamily  = style.fontFamily;
        spellOverlay.style.letterSpacing = style.letterSpacing;
        spellOverlay.style.wordSpacing = style.wordSpacing;
        spellOverlay.style.borderWidth = style.borderWidth;
        spellOverlay.style.boxSizing   = style.boxSizing;
        spellOverlay.style.width       = style.width;
        // Sync background so overlay matches textarea (focused vs unfocused)
        spellOverlay.style.background  = style.background || style.backgroundColor;
    }

    // Keep overlay bg in sync with focus state
    textarea.addEventListener("focus", syncOverlayStyle);
    textarea.addEventListener("blur",  syncOverlayStyle);

    syncOverlayStyle();
    window.addEventListener("resize", syncOverlayStyle);

})();
