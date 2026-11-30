function toggleResolution() {
    const format = document.getElementById("format").value;
    const resGroup = document.getElementById("resolutionGroup");
    resGroup.style.display = (format === "mp3") ? "none" : "block";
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

    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="loading-spinner"></span> Downloading...';

    try {
        const response = await fetch("/download", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, format, resolution })
        });

        if (response.ok) {
            // Extract filename sent by Flask send_file()
            const disposition = response.headers.get("Content-Disposition");
            let filename = `download.${format}`;
            if (disposition && disposition.includes("filename=")) {
                filename = disposition.split("filename=")[1].replace(/["']/g, "").trim();
            }

            const blob = await response.blob();
            const downloadUrl = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = downloadUrl;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(downloadUrl);

            statusBox.className = "message success";
            statusBox.innerText = "Saved to your Downloads folder!";
        } else {
            const text = await response.text();
            let errorMsg = "Download failed.";
            try {
                const data = JSON.parse(text);
                errorMsg = data.error || errorMsg;
            } catch {
                errorMsg = `Server error (${response.status}). Video may be too large for Vercel's timeout.`;
            }
            statusBox.className = "message error";
            statusBox.innerText = errorMsg;
        }
    } catch (err) {
        statusBox.className = "message error";
        statusBox.innerText = "Network error: " + err.message;
    } finally {
        submitBtn.disabled = false;
        submitBtn.innerText = "Download";
    }
});
