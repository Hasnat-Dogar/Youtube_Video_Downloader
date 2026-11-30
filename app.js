function toggleResolution() {
    const format = document.getElementById("format").value;
    document.getElementById("resolutionGroup").style.display = (format === "mp3") ? "none" : "block";
}

document.getElementById("downloadForm").addEventListener("submit", async function(e) {
    e.preventDefault();

    const url = document.getElementById("url").value.trim();
    const format = document.getElementById("format").value;
    const resolution = document.getElementById("resolution").value;
    const submitBtn = document.getElementById("submitBtn");
    const statusBox = document.getElementById("statusMessage");

    statusBox.className = "message";
    statusBox.style.display = "none";
    submitBtn.className = "btn-downloading";
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="loading-spinner"></span> Preparing Download...';

    try {
        const response = await fetch("/download", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, format, resolution })
        });

        const data = await response.json();

        if (response.ok && data.success) {
            const a = document.createElement("a");
            a.href = data.download_url;
            a.download = data.filename;
            a.target = "_blank";
            document.body.appendChild(a);
            a.click();
            a.remove();

            submitBtn.className = "btn-success";
            submitBtn.innerHTML = "✓ Downloaded!";

            statusBox.className = "message success";
            statusBox.innerHTML = `
                <strong>Download Started!</strong><br>
                Saved to your device's <strong>Downloads</strong> folder:<br>
                <span class="folder-badge">Downloads / ${data.filename}</span>
            `;

            setTimeout(() => {
                submitBtn.className = "";
                submitBtn.innerHTML = "Download";
                submitBtn.disabled = false;
            }, 3000);
        } else {
            statusBox.className = "message error";
            statusBox.innerText = data.error || "Download failed.";
            submitBtn.className = "";
            submitBtn.innerText = "Download";
            submitBtn.disabled = false;
        }
    } catch (err) {
        statusBox.className = "message error";
        statusBox.innerText = "Network error: " + err.message;
        submitBtn.className = "";
        submitBtn.innerText = "Download";
        submitBtn.disabled = false;
    }
});
