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

    // Reset UI states
    statusBox.className = "message";
    statusBox.style.display = "none";
    submitBtn.className = "btn-downloading";
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="loading-spinner"></span> Fetching & Downloading...';

    try {
        const response = await fetch("/download", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, format, resolution })
        });

        if (response.ok) {
            // Extract original title and prefix with "Downloads_"
            const disposition = response.headers.get("Content-Disposition");
            let rawFilename = `video.${format}`;
            if (disposition && disposition.includes("filename=")) {
                rawFilename = disposition.split("filename=")[1].replace(/["']/g, "").trim();
            }
            const finalFilename = `Downloads_${rawFilename}`;

            const blob = await response.blob();
            const downloadUrl = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = downloadUrl;
            a.download = finalFilename;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(downloadUrl);

            // Trigger downloaded success animation
            submitBtn.className = "btn-success";
            submitBtn.innerHTML = "✓ Downloaded!";

            // Tell user the exact folder and filename
            statusBox.className = "message success";
            statusBox.innerHTML = `
                <strong>Download Complete!</strong><br>
                Your file was saved to your device's <strong>Downloads</strong> folder:<br>
                <span class="folder-badge">Downloads / ${finalFilename}</span>
            `;

            // Restore button after 3 seconds
            setTimeout(() => {
                submitBtn.className = "";
                submitBtn.innerHTML = "Download";
                submitBtn.disabled = false;
            }, 3000);
        } else {
            const text = await response.text();
            let errorMsg = "Download failed.";
            try {
                const data = JSON.parse(text);
                errorMsg = data.error || errorMsg;
            } catch {
                errorMsg = `Server error (${response.status}). Video may exceed Vercel's timeout limit.`;
            }
            statusBox.className = "message error";
            statusBox.innerText = errorMsg;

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
