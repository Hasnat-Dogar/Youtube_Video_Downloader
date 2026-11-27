let activePlatform = "youtube";
let isDownloading = false;

function switchPlatform(platform) {
    if (isDownloading) return;
    activePlatform = platform;

    // Toggle active tab styling
    document.getElementById("tab-youtube").classList.toggle("active", platform === "youtube");
    document.getElementById("tab-spotify").classList.toggle("active", platform === "spotify");

    // Toggle separate input sections
    document.getElementById("section-youtube").classList.toggle("active-section", platform === "youtube");
    document.getElementById("section-spotify").classList.toggle("active-section", platform === "spotify");

    // Match primary button theme to selected platform
    const checkBtn = document.getElementById("check-btn");
    checkBtn.classList.toggle("spotify-mode", platform === "spotify");

    // Hide old errors/previews
    hideError();
    document.getElementById("preview-card").classList.add("hidden");
}

function toggleResolution() {
    const fmt = document.getElementById("yt-format").value;
    const resGroup = document.getElementById("yt-res-group");
    resGroup.style.display = fmt === "mp3" ? "none" : "block";
}

function clearInput(inputId) {
    document.getElementById(inputId).value = "";
    hideError();
    document.getElementById("preview-card").classList.add("hidden");
}

function showError(msg) {
    const box = document.getElementById("error-box");
    box.textContent = msg;
    box.classList.remove("hidden");
}

function hideError() {
    document.getElementById("error-box").classList.add("hidden");
}

function getPayload() {
    if (activePlatform === "youtube") {
        return {
            platform: "youtube",
            url: document.getElementById("yt-url").value.trim(),
            format: document.getElementById("yt-format").value,
            resolution: document.getElementById("yt-resolution").value
        };
    } else {
        return {
            platform: "spotify",
            url: document.getElementById("sp-url").value.trim(),
            format: "mp3",
            resolution: "auto"
        };
    }
}

async function fetchMediaInfo() {
    if (isDownloading) return;
    hideError();

    const payload = getPayload();
    if (!payload.url) {
        showError(`Please paste a ${activePlatform === "youtube" ? "YouTube" : "Spotify"} link first.`);
        return;
    }

    const checkBtn = document.getElementById("check-btn");
    const spinner = document.getElementById("check-spinner");
    const previewCard = document.getElementById("preview-card");

    checkBtn.disabled = true;
    spinner.classList.remove("hidden");
    previewCard.classList.add("hidden");

    try {
        const res = await fetch("/api/info", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await res.json();

        if (!data.success) {
            showError(data.error || "Unable to fetch media info.");
            return;
        }

        document.getElementById("preview-thumb").src = data.thumbnail;
        document.getElementById("preview-title").textContent = data.title;
        document.getElementById("preview-duration").textContent = data.duration;
        document.getElementById("preview-format").textContent = data.format;
        document.getElementById("preview-size").textContent = `Est. Storage: ${data.size_mb} MB`;

        // Reset progress UI
        document.getElementById("progress-container").classList.add("hidden");
        resetDownloadButton();
        previewCard.classList.remove("hidden");
    } catch (err) {
        showError("Network error while connecting to server.");
    } finally {
        checkBtn.disabled = false;
        spinner.classList.add("hidden");
    }
}

function resetDownloadButton() {
    const dlBtn = document.getElementById("download-btn");
    dlBtn.disabled = false;
    dlBtn.classList.remove("downloading");
    document.getElementById("dl-btn-text").textContent = "Download Now";
}

async function startDownload() {
    if (isDownloading) return;
    hideError();

    const payload = getPayload();
    const dlBtn = document.getElementById("download-btn");
    const progressContainer = document.getElementById("progress-container");
    const progressFill = document.getElementById("progress-fill");
    const progressPercent = document.getElementById("progress-percent");
    const progressStatus = document.getElementById("progress-status");
    const progressSpeed = document.getElementById("progress-speed");

    isDownloading = true;
    dlBtn.disabled = true;
    dlBtn.classList.add("downloading");
    document.getElementById("dl-btn-text").textContent = "Downloading...";

    progressFill.style.width = "0%";
    progressPercent.textContent = "0%";
    progressStatus.textContent = "Initializing...";
    progressSpeed.textContent = "Connecting to stream...";
    progressContainer.classList.remove("hidden");

    try {
        const startRes = await fetch("/api/start-download", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const startData = await startRes.json();

        if (!startData.success) {
            throw new Error(startData.error || "Failed to start download.");
        }

        const jobId = startData.job_id;
        const evtSource = new EventSource(`/api/progress/${jobId}`);

        evtSource.onmessage = (event) => {
            const msg = JSON.parse(event.data);

            if (msg.status === "downloading") {
                progressFill.style.width = `${msg.percent}%`;
                progressPercent.textContent = `${Math.round(msg.percent)}%`;
                progressStatus.textContent = "Downloading stream...";
                progressSpeed.textContent = `Speed: ${msg.speed}`;
            } else if (msg.status === "processing") {
                progressFill.style.width = "99%";
                progressPercent.textContent = "99%";
                progressStatus.textContent = "Converting / Merging...";
                progressSpeed.textContent = msg.speed;
            } else if (msg.status === "done") {
                evtSource.close();
                progressFill.style.width = "100%";
                progressPercent.textContent = "100%";
                progressStatus.textContent = "Completed!";
                progressSpeed.textContent = "Saving to your device...";
                document.getElementById("dl-btn-text").textContent = "Saved!";
                isDownloading = false;

                // Trigger browser file save
                window.location.href = `/api/fetch/${jobId}`;
                setTimeout(resetDownloadButton, 3000);
            } else if (msg.status === "error") {
                evtSource.close();
                isDownloading = false;
                resetDownloadButton();
                progressContainer.classList.add("hidden");
                showError(msg.message || "Download failed.");
            }
        };

        evtSource.onerror = () => {
            evtSource.close();
            if (isDownloading) {
                isDownloading = false;
                resetDownloadButton();
                showError("Connection lost during download.");
            }
        };
    } catch (err) {
        isDownloading = false;
        resetDownloadButton();
        progressContainer.classList.add("hidden");
        showError(err.message);
    }
}
