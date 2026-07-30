/**
 * Outflow Decoder v2 – client logic with live progress & rich diagnostics
 */
(function () {
    "use strict";

    const STAGES = [
        "Uploading Workbook",
        "Reading Workbook",
        "Validating Workbook",
        "Checking Worksheets",
        "Checking Columns",
        "Cleaning Data",
        "Matching Transactions",
        "Detecting Duplicates",
        "Generating Workbook",
        "Preparing Download",
    ];

    const fileInput    = document.getElementById("file-input");
    const uploadZone   = document.getElementById("upload-zone");
    const browseBtn    = document.getElementById("browse-btn");
    const fileInfo     = document.getElementById("file-info");
    const selectedName = document.getElementById("selected-filename");
    const clearBtn     = document.getElementById("clear-file");
    const startBtn     = document.getElementById("start-btn");
    const progressPanel= document.getElementById("progress-panel");
    const progressList = document.getElementById("progress-list");
    const errorPanel   = document.getElementById("error-panel");
    const errorTitle   = document.getElementById("error-title");
    const errorStage   = document.getElementById("error-stage");
    const errorMessage = document.getElementById("error-message");
    const retryBtn     = document.getElementById("retry-btn");
    const successPanel = document.getElementById("success-panel");
    const balanceBanner= document.getElementById("balance-banner");
    const summaryGrid  = document.getElementById("summary-grid");
    const warningsBox  = document.getElementById("warnings-box");

    let selectedFile = null;
    let isProcessing = false;

    function show(el) { el.classList.remove("hidden"); }
    function hide(el) { el.classList.add("hidden"); }

    function resetUI() {
        hide(progressPanel); hide(errorPanel); hide(successPanel);
        progressList.innerHTML = "";
        warningsBox.innerHTML = ""; hide(warningsBox);
    }

    function setProcessing(on) {
        isProcessing = on;
        startBtn.disabled = on || !selectedFile;
        uploadZone.style.pointerEvents = on ? "none" : "auto";
        uploadZone.style.opacity = on ? "0.55" : "1";
    }

    // ---- File selection ----
    function handleFile(file) {
        if (!file) return;
        const ext = file.name.split(".").pop().toLowerCase();
        if (!["xlsx", "xls"].includes(ext)) {
            showError("Unsupported File Type", "Upload",
                "Only Excel workbooks (.xlsx or .xls) are supported.\n\nPlease choose a valid Excel file.");
            return;
        }
        selectedFile = file;
        selectedName.textContent = file.name;
        show(fileInfo);
        startBtn.disabled = false;
        resetUI();
    }

    function clearFile() {
        selectedFile = null; fileInput.value = "";
        hide(fileInfo); startBtn.disabled = true; resetUI();
    }

    uploadZone.addEventListener("click", e => { if (e.target !== browseBtn && !isProcessing) fileInput.click(); });
    browseBtn.addEventListener("click", e => { e.stopPropagation(); if (!isProcessing) fileInput.click(); });
    fileInput.addEventListener("change", () => { if (fileInput.files[0]) handleFile(fileInput.files[0]); });
    ["dragenter","dragover"].forEach(evt => uploadZone.addEventListener(evt, e => { e.preventDefault(); uploadZone.classList.add("dragover"); }));
    ["dragleave","drop"].forEach(evt => uploadZone.addEventListener(evt, e => { e.preventDefault(); uploadZone.classList.remove("dragover"); }));
    uploadZone.addEventListener("drop", e => { if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]); });
    clearBtn.addEventListener("click", e => { e.stopPropagation(); clearFile(); });
    retryBtn.addEventListener("click", () => { resetUI(); startBtn.disabled = !selectedFile; });

    // ---- Progress helpers ----
    function initProgress() {
        progressList.innerHTML = "";
        STAGES.forEach((name, i) => {
            const li = document.createElement("li");
            li.id = `stage-${i}`;
            li.innerHTML = `<span class="step-icon pending">${i + 1}</span><span>${name}</span>`;
            progressList.appendChild(li);
        });
        show(progressPanel);
    }

    function setStage(index, status) {
        // status: running | done | failed
        for (let i = 0; i < STAGES.length; i++) {
            const li = document.getElementById(`stage-${i}`);
            if (!li) continue;
            const icon = li.querySelector(".step-icon");
            li.className = "";
            if (i < index) {
                li.classList.add("done");
                icon.className = "step-icon done";
                icon.textContent = "✓";
            } else if (i === index) {
                li.classList.add(status === "failed" ? "failed" : "running");
                icon.className = `step-icon ${status === "failed" ? "failed" : "running"}`;
                icon.textContent = status === "failed" ? "✗" : (i + 1);
            } else {
                icon.className = "step-icon pending";
                icon.textContent = i + 1;
            }
        }
    }

    function completeAllStages() {
        STAGES.forEach((_, i) => {
            const li = document.getElementById(`stage-${i}`);
            if (li) {
                li.className = "done";
                const icon = li.querySelector(".step-icon");
                icon.className = "step-icon done";
                icon.textContent = "✓";
            }
        });
    }

    // ---- Error / Success ----
    function showError(title, stage, message) {
        hide(successPanel);
        show(errorPanel);
        errorTitle.textContent = title || "Error";
        errorStage.textContent = stage ? `Stage: ${stage}` : "";
        errorMessage.textContent = message || "An unexpected error occurred.";
    }

    function showSuccess(summary, warnings) {
        hide(errorPanel);
        show(successPanel);

        // Balance banner
        if (summary.balanced) {
            balanceBanner.className = "balance-banner ok";
            balanceBanner.textContent = `✅ Reconciliation Balanced Successfully  ·  Difference: ₦${Number(summary.difference).toLocaleString(undefined,{minimumFractionDigits:2})}`;
        } else {
            balanceBanner.className = "balance-banner warn";
            balanceBanner.textContent = `⚠ Reconciliation Completed With Differences  ·  Difference: ₦${Number(summary.difference).toLocaleString(undefined,{minimumFractionDigits:2})}  —  Review the Unmatched_Undecoded worksheet.`;
        }

        const items = [
            ["Statement Records", summary.statement_records],
            ["Remita Records", summary.remita_records],
            ["Matched Records", summary.matched_records],
            ["Unmatched Records", summary.unmatched_records],
            ["Duplicate Names", summary.duplicate_names],
            ["Duplicate Unique IDs", summary.duplicate_unique_ids],
            ["Success Rate", `${summary.success_rate_pct}%`],
            ["Processing Time", `${summary.processing_seconds}s`],
        ];
        summaryGrid.innerHTML = items.map(([label, val]) =>
            `<div class="summary-item"><div class="label">${label}</div><div class="value">${typeof val === "number" ? val.toLocaleString() : val}</div></div>`
        ).join("");

        if (warnings && warnings.length) {
            warningsBox.innerHTML = `<h4>Warnings</h4><ul>${warnings.map(w => `<li>${w}</li>`).join("")}</ul>`;
            show(warningsBox);
        } else {
            hide(warningsBox);
        }
    }

    // ---- Start ----
    startBtn.addEventListener("click", async () => {
        if (!selectedFile || isProcessing) return;
        setProcessing(true);
        resetUI();
        initProgress();
        setStage(0, "running");

        // Optimistic stage animation while waiting for server
        let stageIdx = 0;
        const ticker = setInterval(() => {
            if (stageIdx < 5) {
                stageIdx++;
                setStage(stageIdx, "running");
            }
        }, 600);

        const formData = new FormData();
        formData.append("workbook", selectedFile);

        try {
            const response = await fetch("/decode", {
                method: "POST",
                body: formData,
                credentials: "same-origin",
            });

            clearInterval(ticker);

            if (response.ok) {
                // Success – file download
                completeAllStages();

                // Parse summary from header if present
                let summary = null, warnings = [];
                const hdr = response.headers.get("X-Decode-Summary");
                if (hdr) {
                    try {
                        const parsed = JSON.parse(atob(hdr));
                        summary = parsed.summary;
                        warnings = parsed.warnings || [];
                    } catch (_) {}
                }

                const blob = await response.blob();
                const url = URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = "Decoded_Outflow_Report.xlsx";
                document.body.appendChild(a);
                a.click();
                a.remove();
                URL.revokeObjectURL(url);

                if (summary) {
                    showSuccess(summary, warnings);
                } else {
                    // Fallback minimal success
                    showSuccess({
                        statement_records: "—", remita_records: "—",
                        matched_records: "—", unmatched_records: "—",
                        duplicate_names: "—", duplicate_unique_ids: "—",
                        success_rate_pct: "—", processing_seconds: "—",
                        balanced: true, difference: 0,
                    }, []);
                }
            } else {
                // Error JSON
                let title = "Processing Failed", stage = "", message = "An unexpected error occurred.";
                try {
                    const data = await response.json();
                    title = data.title || title;
                    stage = data.stage || "";
                    message = data.message || message;
                } catch (_) {
                    if (!navigator.onLine) {
                        title = "Connection Lost";
                        message = "Unable to reach the server.\n\nPlease check your internet connection and retry.\nYour workbook has NOT been processed.";
                        stage = "Network";
                    }
                }
                // Mark current stage as failed
                setStage(Math.min(stageIdx, STAGES.length - 1), "failed");
                showError(title, stage, message);
            }
        } catch (err) {
            clearInterval(ticker);
            setStage(Math.min(stageIdx, STAGES.length - 1), "failed");
            if (!navigator.onLine) {
                showError("Connection Lost", "Network",
                    "Unable to reach the server.\n\nPlease check your internet connection and retry.\nYour workbook has NOT been processed.");
            } else {
                showError("Unexpected Error", "Client",
                    "A network or browser error occurred.\n\nPlease try again. If the problem continues, contact support.");
            }
        } finally {
            setProcessing(false);
        }
    });
})();
