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
    submitBtn.innerHTML = '<span class="loading-spinner"></span> Processing...';

    try {
        const response = await fetch("/download", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, format, resolution })
        });

        if (response.ok) {
            // Trigger automatic browser download file stream
            const blob = await response.blob();
            const downloadUrl = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = downloadUrl;
            a.download = ""; // browser sets filename from header
            document.body.appendChild(a);
            a.click();
            a.remove();

            statusBox.className = "message success";
            statusBox.innerText = "Download started successfully!";
        } else {
            const data = await response.json();
            statusBox.className = "message error";
            statusBox.innerText = data.error || "Download failed.";
        }
    } catch (err) {
        statusBox.className = "message error";
        statusBox.innerText = "Network error: Could not connect to server.";
    } finally {
        submitBtn.disabled = false;
        submitBtn.innerText = "Download";
    }
});